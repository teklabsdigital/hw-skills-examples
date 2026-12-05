/*
 * soak.c - long, seeded, repeatable randomized runs of the portable
 * firmware logic, driven like src/target/main.c drives it.
 *
 *   build/soak [seed]        (default seed 20261204)
 *
 * Part A: one simulated hour at 50 frames per second with random button
 *   actions (taps, holds of every length 0..25 s, presses during sleep, a
 *   press at every 1 s boundary -1/0/+1 ms) and random power losses, some
 *   of them in the middle of a flash program or erase. After every tick:
 *   pattern index valid, level valid, every frame byte valid and <= 63.
 *   After every action: the result matches an independent model of the
 *   button rules. After every power loss: the restored setting is the last
 *   one committed to flash, or the default if none was, never anything else.
 *   Run three times: with the real 2 KB pages; with tiny 64-byte pages so
 *   that page erases (and power losses during them) happen often; and with
 *   tiny pages and frequent cuts, so many cuts come before any save. A cut
 *   that lands after the last bit of a record was written counts that
 *   record as committed (it is complete in flash).
 * Part B: flash wear over 10 simulated years at 20 presses a day.
 *
 * What this cannot cover: SPI/DMA timing on the wire, clocks, real flash
 * program/erase timing and failure modes, the watchdog, interrupts.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "app.h"
#include "led_encode.h"
#include "store.h"

static unsigned long g_fail;
#define SOAK_CHECK(cond, ...) do {                                         \
        if (!(cond)) {                                                     \
            g_fail++;                                                      \
            if (g_fail <= 20u) {                                           \
                printf("  FAIL line %d: %s: ", __LINE__, #cond);           \
                printf(__VA_ARGS__);                                       \
                printf("\n");                                              \
            }                                                              \
        }                                                                  \
    } while (0)

/* ---- seeded generator (xorshift64*) ---------------------------------- */
static uint64_t g_rng;
static uint32_t rnd(void)
{
    g_rng ^= g_rng >> 12;
    g_rng ^= g_rng << 25;
    g_rng ^= g_rng >> 27;
    return (uint32_t)((g_rng * 2685821657736338717ull) >> 32);
}
static uint32_t rnd_below(uint32_t n)
{
    return (uint32_t)(((uint64_t)rnd() * n) >> 32);
}

/* ---- simulated flash with power loss --------------------------------- */
#define MAX_PAGE 2048u
typedef struct {
    uint8_t  mem[STORE_PAGES * MAX_PAGE];
    uint32_t page;
    bool     tear_armed;    /* the next program/erase loses power */
    bool     dead;          /* power is gone until reboot          */
    unsigned programs;
    unsigned erases[STORE_PAGES];
    unsigned program_tears;
    unsigned erase_tears;
    bool tear_complete;     /* the cut came after the last bit was written */
    unsigned complete_tears;
} simflash_t;

static simflash_t g_sf;

static bool sf_program(void *ctx, uint32_t off, uint32_t lo, uint32_t hi)
{
    uint8_t b[8];
    uint32_t i;
    (void)ctx;
    if (g_sf.dead) {
        return false;
    }
    for (i = 0u; i < 8u; i++) {
        if (g_sf.mem[off + i] != 0xFFu) {
            return false;                       /* PROGERR */
        }
    }
    for (i = 0u; i < 4u; i++) {
        b[i] = (uint8_t)(lo >> (8u * i));
        b[4u + i] = (uint8_t)(hi >> (8u * i));
    }
    if (g_sf.tear_armed) {
        uint32_t k = rnd_below(8u);
        for (i = 0u; i < k; i++) {
            g_sf.mem[off + i] &= b[i];
        }
        g_sf.mem[off + k] &= (uint8_t)(b[k] | (uint8_t)rnd());
        g_sf.tear_complete = true;
        for (i = 0u; i < 8u; i++) {
            if (g_sf.mem[off + i] != b[i]) {
                g_sf.tear_complete = false;
            }
        }
        if (g_sf.tear_complete) {
            g_sf.complete_tears++;
        }
        g_sf.tear_armed = false;
        g_sf.dead = true;
        g_sf.program_tears++;
        return false;
    }
    for (i = 0u; i < 8u; i++) {
        g_sf.mem[off + i] &= b[i];
    }
    g_sf.programs++;
    return true;
}

static bool sf_erase(void *ctx, uint32_t page)
{
    uint8_t *p = &g_sf.mem[page * g_sf.page];
    uint32_t i;
    (void)ctx;
    if (g_sf.dead) {
        return false;
    }
    g_sf.erases[page]++;
    if (g_sf.tear_armed) {
        uint32_t cut = rnd_below(g_sf.page + 1u);
        for (i = 0u; i < g_sf.page; i++) {
            if (i < cut) {
                p[i] = 0xFFu;
            } else {
                p[i] |= (uint8_t)(rnd() & rnd());
            }
        }
        g_sf.tear_armed = false;
        g_sf.dead = true;
        g_sf.erase_tears++;
        return false;
    }
    memset(p, 0xFF, g_sf.page);
    return true;
}

static void sf_blank(uint32_t page)
{
    memset(&g_sf, 0, sizeof g_sf);
    memset(g_sf.mem, 0xFF, sizeof g_sf.mem);
    g_sf.page = page;
}

static store_flash_t sf_ops(void)
{
    store_flash_t fl;
    fl.base = g_sf.mem;
    fl.page_size = g_sf.page;
    fl.program64 = sf_program;
    fl.erase_page = sf_erase;
    fl.ctx = NULL;
    fl.payload_ok = settings_payload_ok;
    return fl;
}

/* ---- the device under test, run like main.c -------------------------- */
typedef struct {
    uint32_t t;
    bool pressed;
} edge_t;

static app_t s_app;
static store_t s_store;
static uint32_t s_now;
static edge_t s_q[64];
static unsigned s_qn;

static bool s_have_committed;
static settings_t s_committed;

static void q_push(uint32_t t, bool pressed)
{
    if (s_qn < sizeof s_q / sizeof s_q[0]) {
        s_q[s_qn].t = t;
        s_q[s_qn].pressed = pressed;
        s_qn++;
    }
}

static bool settings_eq(settings_t a, settings_t b)
{
    return a.pattern == b.pattern && a.level == b.level;
}

/* Boot from simulated flash, exactly as main.c does. */
static settings_t device_boot(void)
{
    settings_t s = settings_default();
    uint8_t payload = 0u;
    store_flash_t fl = sf_ops();
    g_sf.dead = false;
    g_sf.tear_armed = false;
    g_sf.tear_complete = false;
    if (store_init(&s_store, &fl, &payload)) {
        SOAK_CHECK(settings_unpack(payload, &s), "stored payload 0x%02x", payload);
    }
    app_init(&s_app, s, s_now);
    s_qn = 0u;                          /* button state is lost with power */
    return s;
}

typedef struct {
    unsigned long ticks;
    unsigned long frames;
    unsigned long frame_bytes;
    unsigned long actions;
    unsigned long taps;
    unsigned long holds;
    unsigned long sleep_presses;
    unsigned long boundary_presses;
    unsigned long resets;
    unsigned long saves;
    unsigned long power_cuts;
    unsigned long cuts_mid_flash;
    unsigned long restored_committed;
    unsigned long restored_default;
    unsigned long max_value_seen;
} stats_t;

static stats_t s_st;

/* One main-loop tick. Returns true if the power was lost in it. */
static bool device_tick(void)
{
    rgb_t leds[NUM_LEDS];
    uint8_t buf[WS_FRAME_BYTES];
    uint8_t level = 0u;
    settings_t s;
    bool force;
    unsigned i;
    uint32_t b;

    while (s_qn > 0u && (int32_t)(s_q[0].t - s_now) <= 0) {
        app_button_edge(&s_app, s_q[0].pressed, s_q[0].t);
        for (i = 1u; i < s_qn; i++) {
            s_q[i - 1u] = s_q[i];
        }
        s_qn--;
    }
    app_update(&s_app, s_now);

    if (app_render(&s_app, s_now, leds, &level)) {
        led_encode_frame(leds, level, buf);
        s_st.frames++;
        for (b = 0u; b < WS_PREFIX_BYTES; b++) {
            SOAK_CHECK(buf[b] == 0u, "prefix byte %u", b);
        }
        for (b = WS_PREFIX_BYTES; b < WS_FRAME_BYTES; b += 8u) {
            uint32_t v = 0u;
            uint32_t k;
            for (k = 0u; k < 8u; k++) {
                uint8_t x = buf[b + k];
                SOAK_CHECK(x == WS_BYTE_ZERO || x == WS_BYTE_ONE, "byte 0x%02x", x);
                v = (v << 1) | (x == WS_BYTE_ONE ? 1u : 0u);
            }
            SOAK_CHECK(v <= LED_CAP_MAX && v <= led_level_max(level),
                       "value %u at level %u", v, level);
            if (v > s_st.max_value_seen) {
                s_st.max_value_seen = v;
            }
            s_st.frame_bytes++;
        }
    } else {
        SOAK_CHECK(s_app.cur.pattern == PATTERN_SLEEP, "no frame outside sleep");
    }
    SOAK_CHECK(level < BRIGHT_COUNT, "level %u", level);

    /* Invariants after every tick. */
    SOAK_CHECK(s_app.cur.pattern < PATTERN_COUNT, "pattern %u", s_app.cur.pattern);
    SOAK_CHECK(s_app.cur.level < BRIGHT_COUNT, "level %u", s_app.cur.level);

    if (app_save_due(&s_app, s_now, &s, &force)) {
        bool ok = store_save(&s_store, settings_pack(s), force);
        if (g_sf.dead) {
            /* Power lost inside the save. If the cut came after the whole
             * record was written, the record is in flash: it is the
             * committed one now, although the CPU never saw it finish. */
            if (g_sf.tear_complete) {
                s_have_committed = true;
                s_committed = s;
            }
            return true;
        }
        if (ok) {
            s_have_committed = true;
            s_committed = s;
            s_st.saves++;
        }
        app_saved(&s_app, s);
    }
    return false;
}

static void power_loss_and_reboot(bool mid_flash)
{
    settings_t restored;
    s_st.power_cuts++;
    if (mid_flash) {
        s_st.cuts_mid_flash++;
    }
    s_now += 300u + rnd_below(3000u);   /* off for a moment */
    restored = device_boot();
    if (s_have_committed) {
        SOAK_CHECK(settings_eq(restored, s_committed),
                   "restored %u/%u, committed %u/%u", restored.pattern,
                   restored.level, s_committed.pattern, s_committed.level);
        s_st.restored_committed++;
    } else {
        SOAK_CHECK(settings_eq(restored, settings_default()),
                   "restored %u/%u, expected default", restored.pattern,
                   restored.level);
        s_st.restored_default++;
    }
}

/* ---- reference model of the button rules ----------------------------- */
static settings_t model_after_hold(settings_t before, uint32_t held)
{
    settings_t m = before;
    uint32_t steps;

    if (held < HOLD_STEP_MS) {
        m.pattern = (uint8_t)((m.pattern + 1u) % PATTERN_COUNT);
        return m;
    }
    if (held >= HOLD_RESET_MS) {
        return settings_default();
    }
    steps = held / HOLD_STEP_MS;
    if (before.pattern == PATTERN_SLEEP) {
        m.pattern = 0u;
        steps--;
    }
    m.level = (uint8_t)((m.level + steps) % BRIGHT_COUNT);
    return m;
}

/* Run ticks until time `until`, with power-loss injection. Returns true
 * if power was lost (the current action is then abandoned). */
static bool run_until(uint32_t until, uint32_t cut_per_million)
{
    while ((int32_t)(until - s_now) > 0) {
        bool lost;
        s_now += FRAME_PERIOD_MS;
        s_st.ticks++;
        if (rnd_below(1000000u) < cut_per_million) {
            if (rnd_below(2u) == 0u) {
                power_loss_and_reboot(false);   /* plain cut at this tick */
                return true;
            }
            g_sf.tear_armed = true;              /* cut at next flash op  */
        }
        lost = device_tick();
        if (lost) {
            power_loss_and_reboot(true);
            return true;
        }
    }
    return false;
}

/* One press of `held` ms starting a little after now; checks the model. */
static void do_press(uint32_t held, uint32_t cut_ppm)
{
    settings_t before = s_app.cur;
    settings_t expect = model_after_hold(before, held);
    uint32_t t0 = s_now + 1u + rnd_below(FRAME_PERIOD_MS);

    s_st.actions++;
    if (held < HOLD_STEP_MS) {
        s_st.taps++;
    } else {
        s_st.holds++;
    }
    if (held >= HOLD_RESET_MS) {
        s_st.resets++;
    }
    if (before.pattern == PATTERN_SLEEP) {
        s_st.sleep_presses++;
    }
    q_push(t0, true);
    q_push(t0 + held, false);
    if (run_until(t0 + held + FRAME_PERIOD_MS, cut_ppm)) {
        return;                         /* power lost: action abandoned */
    }
    SOAK_CHECK(settings_eq(s_app.cur, expect),
               "press %u ms from %u/%u: got %u/%u, model %u/%u", held,
               before.pattern, before.level, s_app.cur.pattern, s_app.cur.level,
               expect.pattern, expect.level);
}

static uint32_t random_hold(void)
{
    switch (rnd_below(4u)) {
    case 0:
        return rnd_below(HOLD_STEP_MS);             /* tap, 0..999 ms */
    case 1:
        return rnd_below(5000u);                    /* short hold     */
    default:
        return rnd_below(25001u);                   /* 0..25 s        */
    }
}

static void soak_run(const char *label, uint32_t page, uint32_t sim_ms,
                     uint32_t cut_ppm)
{
    uint32_t end;
    uint32_t k;
    int d;

    memset(&s_st, 0, sizeof s_st);
    sf_blank(page);
    s_now = 1000u;
    s_have_committed = false;
    (void)device_boot();
    end = s_now + sim_ms;

    /* Every boundary, -1/0/+1 ms, once, from a random state. */
    for (k = 1u; k <= 20u; k++) {
        for (d = -1; d <= 1; d++) {
            s_st.boundary_presses++;
            do_press((uint32_t)((int32_t)(k * HOLD_STEP_MS) + d), cut_ppm);
            (void)run_until(s_now + 200u + rnd_below(6000u), cut_ppm);
        }
    }

    while ((int32_t)(end - s_now) > 0) {
        uint32_t r = rnd_below(100u);
        if (r < 12u) {
            /* Tap into sleep, then press there (tap or any hold). */
            while (s_app.cur.pattern != PATTERN_SLEEP) {
                do_press(50u + rnd_below(400u), cut_ppm);
                (void)run_until(s_now + 100u + rnd_below(300u), cut_ppm);
            }
            (void)run_until(s_now + rnd_below(7000u), cut_ppm);
            do_press(random_hold(), cut_ppm);
        } else if (r < 17u) {
            k = 1u + rnd_below(20u);
            s_st.boundary_presses++;
            do_press(k * HOLD_STEP_MS - 1u + rnd_below(3u), cut_ppm);
        } else {
            do_press(random_hold(), cut_ppm);
        }
        /* Idle gap: sometimes long enough for a 5 s save. */
        (void)run_until(s_now + rnd_below(rnd_below(2u) ? 9000u : 1500u), cut_ppm);
    }

    printf("  %s\n", label);
    printf("    simulated %.1f min, %lu ticks, %lu frames, %lu frame bytes checked, max value %lu\n",
           (double)sim_ms / 60000.0, s_st.ticks, s_st.frames, s_st.frame_bytes,
           s_st.max_value_seen);
    printf("    %lu actions: %lu taps, %lu holds, %lu 20 s resets, %lu presses in sleep, %lu at boundaries\n",
           s_st.actions, s_st.taps, s_st.holds, s_st.resets, s_st.sleep_presses,
           s_st.boundary_presses);
    printf("    %lu saves, %lu flash programs, %lu erases; %lu power cuts (%lu mid flash: %u in a program, %u in an erase)\n",
           s_st.saves, (unsigned long)g_sf.programs,
           (unsigned long)(g_sf.erases[0] + g_sf.erases[1]), s_st.power_cuts,
           s_st.cuts_mid_flash, g_sf.program_tears, g_sf.erase_tears);
    printf("    after cuts: %lu restored the last committed setting, %lu the default"
           " (%u cuts came after the record was complete)\n",
           s_st.restored_committed, s_st.restored_default, g_sf.complete_tears);
}

/* ---- Part B: flash wear over 10 years -------------------------------- */
static void wear_run(const char *label, bool every_press_saved)
{
    const uint32_t days = 3653u;            /* 10 years */
    const uint32_t presses_per_day = 20u;
    uint32_t day;
    unsigned long presses = 0u;
    unsigned long saves = 0u;
    unsigned max_page;

    sf_blank(MAX_PAGE);
    s_now = 0u;
    s_have_committed = false;
    (void)device_boot();

    for (day = 0u; day < days; day++) {
        uint32_t p;
        /* Evening use from 18:00. Time is a wrapping 32-bit ms count, as
         * on the board; only differences are used. */
        uint32_t t = day * 86400000u + 18u * 3600000u;
        for (p = 0u; p < presses_per_day; p++) {
            settings_t s;
            bool force;
            uint32_t held = (rnd_below(5u) == 0u) ? (1000u + rnd_below(4000u))
                                                  : (100u + rnd_below(600u));
            /* Time from this release to the next press: always longer
             * than the 5 s settle (B1), or often shorter (B2). The last
             * press of the day is always followed by a long pause. */
            uint32_t gap = every_press_saved ? (6000u + rnd_below(60000u))
                                             : (500u + rnd_below(20000u));
            if (p + 1u == presses_per_day) {
                gap = 3600000u;
            }
            app_button_edge(&s_app, true, t);
            app_update(&s_app, t + held);
            app_button_edge(&s_app, false, t + held);
            presses++;
            t += held;
            /* The main loop checks every 20 ms; the first check after the
             * settle time, if it comes before the next press, saves. */
            if (gap > SAVE_SETTLE_MS + FRAME_PERIOD_MS &&
                app_save_due(&s_app, t + SAVE_SETTLE_MS + FRAME_PERIOD_MS, &s, &force)) {
                SOAK_CHECK(store_save(&s_store, settings_pack(s), force), "save failed");
                app_saved(&s_app, s);
                saves++;
            }
            t += gap;
        }
    }
    max_page = g_sf.erases[0] > g_sf.erases[1] ? g_sf.erases[0] : g_sf.erases[1];
    printf("  %s\n", label);
    printf("    %lu presses over %u days, %lu saves, erases page A %u, page B %u (most-worn page %u of 10000 rated cycles, %.2f %%)\n",
           presses, days, saves, g_sf.erases[0], g_sf.erases[1], max_page,
           100.0 * (double)max_page / 10000.0);
    SOAK_CHECK(max_page < 10000u, "page worn out: %u erases", max_page);
}

int main(int argc, char **argv)
{
    unsigned long long seed = 20261204ull;

    if (argc > 1) {
        seed = strtoull(argv[1], NULL, 0);
    }
    g_rng = seed ? seed : 1u;
    printf("Soak tests (seed %llu; rerun with: soak %llu)\n", seed, seed);

    soak_run("A1: 1 hour, real 2 KB pages, power cut ~every 20 s",
             MAX_PAGE, 3600000u, 1000u);
    soak_run("A2: 1 hour, tiny 64-byte pages (erase every 8 saves), power cut ~every 20 s",
             64u, 3600000u, 1000u);
    soak_run("A3: 20 min, tiny pages, power cut ~every 7 s (many cuts before any save)",
             64u, 1200000u, 3000u);
    wear_run("B1: 10 years, 20 presses a day, every press saved (worst case)", true);
    wear_run("B2: 10 years, 20 presses a day, some presses within 5 s of the next", false);

    printf("\n%lu failures\n", g_fail);
    if (g_fail != 0u) {
        printf("SOAK FAILED\n");
        return 1;
    }
    printf("SOAK PASSED\n");
    return 0;
}
