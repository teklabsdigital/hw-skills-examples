/*
 * test_e2e.c - end-to-end host tests: the real main() from src/target/
 * main.c (compiled as firmware_main), the real board.c / flash_store.c
 * register code, and the portable code, all running on the fake
 * peripherals with a simulated clock.
 *
 * main.c is compiled with its app_* calls renamed to the e2e_app_*
 * wrappers below (-D on the command line, no change to the file). The
 * wrappers pass every call straight through and only record what main
 * asked for, so the test can compare the bytes the DMA put on the line
 * with the portable encoder's output for the very frame main rendered.
 *
 * Every scenario runs in its own process (a power-on with all RAM fresh);
 * the simulated flash is shared memory, so it survives into the next
 * scenario as it would across a power cut.
 */
#include <string.h>
#include <sys/mman.h>

#include "app.h"
#include "board.h"
#include "led_encode.h"
#include "regtest.h"
#include "store.h"

int firmware_main(void);
void e2e_app_init(app_t *a, settings_t loaded, uint32_t now);
void e2e_app_button_edge(app_t *a, bool pressed, uint32_t t);
void e2e_app_update(app_t *a, uint32_t now);
bool e2e_app_render(app_t *a, uint32_t now, rgb_t out[NUM_LEDS], uint8_t *level);

#define MS HW_UNITS_PER_MS
#define STORE_OFF 0x7000u

static uint8_t *s_shared_flash;
static uint8_t s_snapshot[4096];

/* ---- scenario description ----------------------------------------------- */
enum {
    CP_END = 0,
    CP_CUR,          /* app setting is pattern/level                     */
    CP_FLASH,        /* flash holds pattern/level                        */
    CP_ARM_CUT,      /* the next flash operation loses power (keep = a)  */
    CP_SAME,         /* flash bytes identical to the boot snapshot        */
    CP_OLD_KEPT,     /* every programmed byte of the snapshot unchanged   */
    CP_SLEPT,        /* at least a * 1000 ms spent at 750 kHz            */
    CP_BLINKS        /* at least a white blink frames at Low seen         */
};

typedef struct {
    uint32_t ms;
    int kind;
    uint8_t a;
    uint8_t b;
} cp_t;

typedef struct {
    uint32_t press_ms;
    uint32_t release_ms;
} press_t;

typedef struct {
    bool keep_flash;
    unsigned prefill;            /* saves written before power-on       */
    uint8_t prefill_payload;
    settings_t loaded;           /* what main must restore at boot       */
    const press_t *presses;
    unsigned npresses;
    const cp_t *cps;
    uint32_t limit_ms;
    hw_outcome_t expect_out;
    settings_t flash_after;      /* store content after the run          */
    int expect_cut_op;           /* 1 program, 2 erase, 0 no cut         */
} scen_t;

/* ---- recording wrappers -------------------------------------------------- */
typedef struct {
    rgb_t leds[NUM_LEDS];
    uint8_t level;
    uint32_t now;
} expect_t;

static const scen_t *s_sc;
static unsigned s_cp;
static bool s_inited;
static settings_t s_loaded;
static app_t *s_app;
static expect_t s_exp[8];
static unsigned s_exp_head;
static unsigned s_exp_tail;
static unsigned long s_frames_ok;
static unsigned long s_frames_bad;
static unsigned long s_values_over_cap;
static unsigned long s_blink_frames;
static bool s_cut_armed;

static bool flash_setting(settings_t *s)
{
    static uint8_t copy[4096];
    store_flash_t fl;
    store_t st;
    uint8_t payload = 0u;

    memcpy(copy, hw_flash() + STORE_OFF, sizeof copy);
    memset(&fl, 0, sizeof fl);
    fl.base = copy;
    fl.page_size = 2048u;
    fl.payload_ok = settings_payload_ok;
    if (!store_init(&st, &fl, &payload)) {
        return false;
    }
    return settings_unpack(payload, s);
}

static void run_checkpoints(uint32_t now)
{
    while (s_sc != NULL && s_sc->cps[s_cp].kind != CP_END && s_sc->cps[s_cp].ms <= now) {
        const cp_t *c = &s_sc->cps[s_cp];
        settings_t f = { 0xFFu, 0xFFu };
        unsigned i;
        bool same = true;

        switch (c->kind) {
        case CP_CUR:
            RT_CHECK(s_app->cur.pattern == c->a && s_app->cur.level == c->b,
                     "at %u ms: setting %u/%u, expected %u/%u", now, s_app->cur.pattern,
                     s_app->cur.level, c->a, c->b);
            break;
        case CP_FLASH:
            RT_CHECK(flash_setting(&f) && f.pattern == c->a && f.level == c->b,
                     "at %u ms: flash holds %u/%u, expected %u/%u", now, f.pattern, f.level,
                     c->a, c->b);
            break;
        case CP_ARM_CUT:
            hw_cut_power_at_flash_op(1u, c->a);
            s_cut_armed = true;
            break;
        case CP_SAME:
            RT_CHECK(memcmp(s_snapshot, hw_flash() + STORE_OFF, sizeof s_snapshot) == 0,
                     "at %u ms: stored records unchanged by the boot", now);
            break;
        case CP_OLD_KEPT:
            for (i = 0u; i < sizeof s_snapshot; i++) {
                if (s_snapshot[i] != 0xFFu && hw_flash()[STORE_OFF + i] != s_snapshot[i]) {
                    same = false;
                }
            }
            RT_CHECK(same, "at %u ms: every record written before the reboot is intact", now);
            break;
        case CP_SLEPT:
            RT_CHECK(hw_stats()->slow_clock_units >= (uint64_t)c->a * 1000u * MS,
                     "at %u ms: %.0f ms idle at 750 kHz", now,
                     (double)hw_stats()->slow_clock_units / (double)MS);
            break;
        case CP_BLINKS:
            RT_CHECK(s_blink_frames >= c->a, "at %u ms: %lu white blink frames at Low", now,
                     s_blink_frames);
            break;
        default:
            break;
        }
        s_cp++;
    }
}

void e2e_app_init(app_t *a, settings_t loaded, uint32_t now)
{
    s_app = a;
    s_inited = true;
    s_loaded = loaded;
    app_init(a, loaded, now);
}

void e2e_app_button_edge(app_t *a, bool pressed, uint32_t t)
{
    app_button_edge(a, pressed, t);
}

void e2e_app_update(app_t *a, uint32_t now)
{
    app_update(a, now);
    run_checkpoints(now);
}

bool e2e_app_render(app_t *a, uint32_t now, rgb_t out[NUM_LEDS], uint8_t *level)
{
    bool send = app_render(a, now, out, level);
    if (send) {
        expect_t *e = &s_exp[s_exp_head % 8u];
        unsigned i;
        bool white = *level == BRIGHT_LOW;
        memcpy(e->leds, out, sizeof e->leds);
        e->level = *level;
        e->now = now;
        s_exp_head++;
        for (i = 0u; i < NUM_LEDS && white; i++) {
            white = out[i].r > 0u && out[i].r == out[i].g && out[i].g == out[i].b;
        }
        if (white && a->blink_active) {
            s_blink_frames++;
        }
    }
    return send;
}

/* Every frame that reaches the line: compare it with the encoder's output
 * for what main rendered, and decode it back to LED values. */
static void on_frame(const hw_frame_t *f)
{
    static uint8_t want[WS_FRAME_BYTES];
    const expect_t *e;
    unsigned i;
    bool ok = true;

    if (s_exp_tail == s_exp_head) {
        s_frames_bad++;
        printf("    frame on the line that main did not render\n");
        return;
    }
    e = &s_exp[s_exp_tail % 8u];
    s_exp_tail++;
    led_encode_frame(e->leds, e->level, want);
    if (f->len != WS_FRAME_BYTES || memcmp(f->bytes, want, WS_FRAME_BYTES) != 0) {
        ok = false;
    }
    for (i = 0u; i < WS_PREFIX_BYTES && ok; i++) {
        ok = f->bytes[i] == 0u;
    }
    for (i = 0u; i < NUM_LEDS && ok; i++) {
        uint8_t v[3] = { 0u, 0u, 0u };     /* G, R, B on the wire */
        unsigned c;
        unsigned b;
        for (c = 0u; c < 3u; c++) {
            for (b = 0u; b < 8u; b++) {
                uint8_t x = f->bytes[WS_PREFIX_BYTES + i * 24u + c * 8u + b];
                if (x != WS_BYTE_ZERO && x != WS_BYTE_ONE) {
                    ok = false;
                }
                v[c] = (uint8_t)((v[c] << 1) | (x == WS_BYTE_ONE ? 1u : 0u));
            }
            if (v[c] > LED_CAP_MAX) {
                s_values_over_cap++;
            }
        }
        if (v[0] != led_output_value(e->leds[i].g, e->level) ||
            v[1] != led_output_value(e->leds[i].r, e->level) ||
            v[2] != led_output_value(e->leds[i].b, e->level)) {
            ok = false;
        }
    }
    if (f->bit_units != 8u) {
        ok = false;                         /* 6 Mbit/s at 48 MHz */
    }
    if (ok) {
        s_frames_ok++;
    } else {
        if (s_frames_bad < 3u) {
            printf("    line frame at %u ms differs from the encoder output\n", e->now);
        }
        s_frames_bad++;
    }
}

/* ---- running a scenario -------------------------------------------------- */
/* Prefill the store straight into the flash array (no firmware code runs,
 * so the firmware's RAM is still fresh for the power-on that follows). */
static bool pf_program(void *ctx, uint32_t off, uint32_t lo, uint32_t hi)
{
    uint8_t *m = hw_flash() + STORE_OFF + off;
    unsigned i;
    (void)ctx;
    for (i = 0u; i < 4u; i++) {
        m[i] &= (uint8_t)(lo >> (8u * i));
        m[4u + i] &= (uint8_t)(hi >> (8u * i));
    }
    return true;
}

static bool pf_erase(void *ctx, uint32_t page)
{
    (void)ctx;
    memset(hw_flash() + STORE_OFF + page * 2048u, 0xFF, 2048u);
    return true;
}

static void prefill(unsigned n, uint8_t payload)
{
    store_flash_t fl;
    store_t st;
    uint8_t p;
    unsigned i;
    unsigned ok = 0u;

    memset(hw_flash(), 0xFF, HW_FLASH_SIZE);
    fl.base = hw_flash() + STORE_OFF;
    fl.page_size = 2048u;
    fl.program64 = pf_program;
    fl.erase_page = pf_erase;
    fl.ctx = NULL;
    fl.payload_ok = settings_payload_ok;
    (void)store_init(&st, &fl, &p);
    for (i = 0u; i < n; i++) {
        ok += store_save(&st, i + 1u == n ? payload : (uint8_t)(i % 11u), true) ? 1u : 0u;
    }
    RT_CHECK(ok == n, "prefill: %u of %u saves", ok, n);
}

static void run_scenario(const scen_t *sc)
{
    hw_outcome_t out;
    unsigned i;
    settings_t f = { 0xFFu, 0xFFu };
    uint64_t tmo;

    hw_use_flash_memory(s_shared_flash);
    if (sc->prefill > 0u) {
        prefill(sc->prefill, sc->prefill_payload);
    }
    hw_power_on(sc->keep_flash || sc->prefill > 0u);
    hw_errors_clear();
    hw_stats_clear();
    memcpy(s_snapshot, hw_flash() + STORE_OFF, sizeof s_snapshot);
    s_sc = sc;
    s_cp = 0u;
    hw_frame_cb = on_frame;
    for (i = 0u; i < sc->npresses; i++) {
        hw_button_at((uint64_t)sc->presses[i].press_ms * MS + MS / 2u, true);
        hw_button_at((uint64_t)sc->presses[i].release_ms * MS + MS / 2u, false);
    }
    hw_set_time_limit_ms(sc->limit_ms);
    HW_RUN(out, (void)firmware_main());
    tmo = hw_wdg_timeout_min();

    RT_CHECK(s_inited && s_loaded.pattern == sc->loaded.pattern && s_loaded.level == sc->loaded.level,
             "main restored %u/%u at power-on, expected %u/%u", s_loaded.pattern, s_loaded.level,
             sc->loaded.pattern, sc->loaded.level);
    if (out == HW_OUT_POWER_CUT) {
        printf("      power cut during a flash %s\n", hw_last_cut_op() == 1 ? "program" : "page erase");
    }
    RT_CHECK(sc->expect_cut_op == 0 || hw_last_cut_op() == sc->expect_cut_op,
             "power cut in operation %d, expected %d", hw_last_cut_op(), sc->expect_cut_op);
    RT_CHECK(out == sc->expect_out, "run ended with outcome %d, expected %d at %.0f ms", (int)out,
             (int)sc->expect_out, (double)hw_now() / (double)MS);
    RT_CHECK(sc->cps[s_cp].kind == CP_END, "checkpoint %u (at %u ms) not reached", s_cp,
             sc->cps[s_cp].ms);
    RT_CHECK(s_frames_bad == 0u && s_frames_ok > 100u,
             "%lu line frames equal the encoder output, %lu differ", s_frames_ok, s_frames_bad);
    RT_CHECK(s_values_over_cap == 0u, "%lu decoded values above 63", s_values_over_cap);
    RT_CHECK(hw_stats()->wdg_max_gap < tmo / 2u, "longest watchdog gap %.1f ms (timeout %.0f ms)",
             (double)hw_stats()->wdg_max_gap / (double)MS, (double)tmo / (double)MS);
    RT_CHECK(hw_stats()->min_low_gap >= 1000u * HW_UNITS_PER_US, "shortest reset gap %.0f us",
             (double)hw_stats()->min_low_gap / (double)HW_UNITS_PER_US);
    RT_CHECK((hw_stats()->erase_pages & ~((1u << 14) | (1u << 15))) == 0u, "only pages 14/15 erased");
    RT_CHECK(flash_setting(&f) && f.pattern == sc->flash_after.pattern &&
             f.level == sc->flash_after.level,
             "flash after the run holds %u/%u, expected %u/%u", f.pattern, f.level,
             sc->flash_after.pattern, sc->flash_after.level);
    printf("      %.1f s simulated, %lu frames checked byte for byte, %llu flash programs, "
           "%llu erases, %.1f s idle at 750 kHz\n", (double)hw_now() / (double)(1000u * MS),
           s_frames_ok, (unsigned long long)hw_stats()->flash_programs,
           (unsigned long long)hw_stats()->flash_erases,
           (double)hw_stats()->slow_clock_units / (double)(1000u * MS));
    RT_NO_MODEL_ERRORS();
    hw_frame_cb = NULL;
}

/* ---- scenarios ----------------------------------------------------------- */
#define L_LOW BRIGHT_LOW
#define L_MED BRIGHT_MEDIUM
#define L_MAX BRIGHT_MAX

/* A: blank flash; tap; 2.5 s hold; 20 s reset; taps into sleep; hold from
 * sleep; tap; power cut in the middle of that save. */
static const press_t k_a_presses[] = {
    { 1000u, 1300u },                       /* tap: pattern 2              */
    { 8000u, 10500u },                      /* 2.5 s: Max -> Low -> Medium  */
    { 17000u, 38000u },                     /* 21 s: reset at 20 s          */
    { 42000u, 42150u }, { 42300u, 42450u }, { 42600u, 42750u }, { 42900u, 43050u },
    { 43200u, 43350u }, { 43500u, 43650u }, { 43800u, 43950u }, { 44100u, 44250u },
    { 44400u, 44550u }, { 44700u, 44850u }, { 45000u, 45150u }, { 45300u, 45450u },
    { 45600u, 45750u }, { 45900u, 46050u }, { 46200u, 46350u }, { 46500u, 46650u },
    { 46800u, 46950u }, { 47100u, 47250u }, { 47400u, 47550u }, { 47700u, 47850u },
    { 48000u, 48150u }, { 48300u, 48450u }, /* PATTERN_SLEEP (22) taps: sleep */
    { 60000u, 61500u },                     /* hold from sleep: wake at 1 s */
    { 68000u, 68300u },                     /* tap: pattern 2, save cut     */
};
static const cp_t k_a_cps[] = {
    { 1400u, CP_CUR, 1u, L_MAX },
    { 7000u, CP_FLASH, 1u, L_MAX },
    { 10600u, CP_CUR, 1u, L_MED },
    { 16000u, CP_FLASH, 1u, L_MED },
    { 36900u, CP_CUR, 1u, L_LOW },          /* 19 steps from Medium ...     */
    { 37100u, CP_CUR, 0u, L_MAX },          /* ... discarded by the reset   */
    { 37100u, CP_FLASH, 0u, L_MAX },        /* written at once              */
    { 38100u, CP_CUR, 0u, L_MAX },          /* release ignored              */
    { 40500u, CP_BLINKS, 60u, 0u },         /* three 0.5 s white blinks     */
    { 48600u, CP_CUR, PATTERN_SLEEP, L_MAX }, /* sleep                      */
    { 61600u, CP_CUR, 0u, L_MAX },          /* woke at the 1 s mark         */
    { 61600u, CP_SLEPT, 5u, 0u },           /* low-power idle while asleep  */
    { 67500u, CP_FLASH, 0u, L_MAX },
    { 69000u, CP_CUR, 1u, L_MAX },
    { 69000u, CP_ARM_CUT, 3u, 0u },         /* 3 of 8 bytes, then power off */
    { 0u, CP_END, 0u, 0u },
};
static const scen_t k_scen_a = {
    false, 0u, 0u, { 0u, L_MAX }, k_a_presses, sizeof k_a_presses / sizeof k_a_presses[0],
    k_a_cps, 80000u, HW_OUT_POWER_CUT, { 0u, L_MAX }, 1
};

/* B: reboot from A's flash. */
static const press_t k_b_presses[] = { { 2000u, 2300u } };
static const cp_t k_b_cps[] = {
    { 1500u, CP_SAME, 0u, 0u },
    { 1500u, CP_CUR, 0u, L_MAX },
    { 2400u, CP_CUR, 1u, L_MAX },
    { 8000u, CP_FLASH, 1u, L_MAX },
    { 8000u, CP_OLD_KEPT, 0u, 0u },
    { 0u, CP_END, 0u, 0u },
};
static const scen_t k_scen_b = {
    true, 0u, 0u, { 0u, L_MAX }, k_b_presses, 1u, k_b_cps, 9000u, HW_OUT_TIME_LIMIT,
    { 1u, L_MAX }, 0
};

/* C: both pages full (512 records, newest pattern 3 at High); a tap makes
 * the next save erase a page, and power is cut half-way through it. */
static const press_t k_c_presses[] = { { 1000u, 1300u } };
static const cp_t k_c_cps[] = {
    { 1400u, CP_CUR, 3u, 2u },
    { 2000u, CP_ARM_CUT, 4u, 0u },
    { 0u, CP_END, 0u, 0u },
};
static const scen_t k_scen_c = {
    false, 512u, (uint8_t)(2u | (2u << 4)), { 2u, 2u }, k_c_presses, 1u, k_c_cps, 9000u,
    HW_OUT_POWER_CUT, { 2u, 2u }, 2
};

/* D: reboot from C's half-erased page. */
static const press_t k_d_presses[] = { { 1000u, 1300u } };
static const cp_t k_d_cps[] = {
    { 1400u, CP_CUR, 3u, 2u },
    { 7000u, CP_FLASH, 3u, 2u },
    { 0u, CP_END, 0u, 0u },
};
static const scen_t k_scen_d = {
    true, 0u, 0u, { 2u, 2u }, k_d_presses, 1u, k_d_cps, 8000u, HW_OUT_TIME_LIMIT, { 3u, 2u }, 0
};

static void e2e_a(void) { run_scenario(&k_scen_a); }
static void e2e_b(void) { run_scenario(&k_scen_b); }
static void e2e_c(void) { run_scenario(&k_scen_c); }
static void e2e_d(void) { run_scenario(&k_scen_d); }

const rt_case_t rt_e2e_cases[] = {
    { "power-on blank, tap, hold, 20 s reset, sleep, wake, cut mid-program", e2e_a },
    { "reboot after the cut: last committed setting, records intact", e2e_b },
    { "both pages full, cut in the middle of a page erase", e2e_c },
    { "reboot after the torn erase: last committed setting, save works", e2e_d },
};
const unsigned rt_e2e_count = sizeof rt_e2e_cases / sizeof rt_e2e_cases[0];

void rt_e2e_setup(void)
{
    s_shared_flash = mmap(NULL, HW_FLASH_SIZE, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
    if (s_shared_flash == MAP_FAILED) {
        perror("mmap");
        s_shared_flash = NULL;
        return;
    }
    memset(s_shared_flash, 0xFF, HW_FLASH_SIZE);
}
