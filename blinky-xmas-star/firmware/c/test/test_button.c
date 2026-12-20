/*
 * test_button.c - tap, hold-for-brightness, 20 s reset, hold from sleep,
 * the 5 s save rule, all through the app with a simulated main loop.
 * Every frame the simulation sends is decoded and checked against the cap.
 */
#include <string.h>
#include "testlib.h"
#include "app.h"
#include "led_encode.h"

/* ---- simulated main loop --------------------------------------------- */

typedef struct {
    uint32_t t;
    bool pressed;
} edge_t;

static app_t s_app;
static uint32_t s_now;
static edge_t s_edges[8];
static unsigned s_nedges;
static unsigned s_frames_sent;
static unsigned s_frames_bad;
static unsigned s_saves;
static unsigned s_forced_saves;

static void sim_start(uint8_t pattern, uint8_t level)
{
    settings_t s;
    s.pattern = pattern;
    s.level = level;
    s_now = 100000u;                /* arbitrary start time */
    app_init(&s_app, s, s_now);
    s_nedges = 0u;
    s_frames_sent = 0u;
    s_frames_bad = 0u;
    s_saves = 0u;
    s_forced_saves = 0u;
}

static void sim_edge(uint32_t t, bool pressed)
{
    s_edges[s_nedges].t = t;
    s_edges[s_nedges].pressed = pressed;
    s_nedges++;
}

/* One frame, like main.c: edges stamped at or before `now` first, then
 * the hold timers, the frame (encoded and checked) and the save rule. */
static void sim_frame(void)
{
    rgb_t leds[NUM_LEDS];
    uint8_t buf[WS_FRAME_BYTES];
    uint8_t level;
    settings_t s;
    bool force;
    unsigned i;

    while (s_nedges > 0u && s_edges[0].t <= s_now) {
        app_button_edge(&s_app, s_edges[0].pressed, s_edges[0].t);
        for (i = 1u; i < s_nedges; i++) {
            s_edges[i - 1u] = s_edges[i];
        }
        s_nedges--;
    }
    app_update(&s_app, s_now);
    if (app_render(&s_app, s_now, leds, &level)) {
        led_encode_frame(leds, level, buf);
        s_frames_sent++;
        if (frame_check(buf, led_level_max(level), NULL) != 0 ||
            frame_max_value(buf) > 63u) {
            s_frames_bad++;
        }
    }
    if (app_save_due(&s_app, s_now, &s, &force)) {
        s_saves++;
        if (force) {
            s_forced_saves++;
        }
        app_saved(&s_app, s);
    }
}

static void sim_run_until(uint32_t t)
{
    while ((int32_t)(t - s_now) > 0) {
        s_now += FRAME_PERIOD_MS;
        sim_frame();
    }
}

/* Press at a time not aligned with frames, hold for `ms`, run a little
 * past the release. Returns the press time. */
static uint32_t sim_hold(uint32_t ms)
{
    uint32_t t0 = s_now + 7u;
    sim_edge(t0, true);
    sim_edge(t0 + ms, false);
    sim_run_until(t0 + ms + 100u);
    return t0;
}

static uint8_t level_after_steps(uint8_t start, uint32_t steps)
{
    return (uint8_t)((start + steps) % BRIGHT_COUNT);
}

/* ---- tests ----------------------------------------------------------- */

static void test_tap(void)
{
    uint32_t t0;

    test_section("Tap under 1 s: next pattern, acts on release, level kept");
    sim_start(2u, BRIGHT_HIGH);
    t0 = s_now + 7u;
    sim_edge(t0, true);
    sim_edge(t0 + 400u, false);
    sim_run_until(t0 + 200u);
    CHECK(s_app.cur.pattern == 2u);           /* nothing on the press */
    sim_run_until(t0 + 600u);
    CHECK(s_app.cur.pattern == 3u);           /* stepped on release   */
    CHECK(s_app.cur.level == BRIGHT_HIGH);
    CHECK(s_frames_bad == 0u);
}

static void test_holds_1_to_5_s(void)
{
    static const uint8_t expect[6] = {
        BRIGHT_MAX, BRIGHT_LOW, BRIGHT_MEDIUM, BRIGHT_HIGH, BRIGHT_MAX, BRIGHT_LOW
    };
    uint32_t n;

    test_section("Holds of 1, 2, 3, 4, 5 s from Max give Low, Med, High, Max, Low");
    for (n = 1u; n <= 5u; n++) {
        uint32_t t0;
        sim_start(4u, BRIGHT_MAX);
        t0 = s_now + 7u;
        sim_edge(t0, true);
        sim_edge(t0 + n * 1000u + 300u, false);
        /* The level changes while held, once per second from the 1 s mark. */
        sim_run_until(t0 + 990u);
        CHECK(s_app.cur.level == BRIGHT_MAX);
        sim_run_until(t0 + 1010u);
        CHECK(s_app.cur.level == BRIGHT_LOW);
        sim_run_until(t0 + n * 1000u + 500u);
        CHECK_MSG(s_app.cur.level == expect[n], "hold %u s: level %u", n, s_app.cur.level);
        CHECK(s_app.cur.pattern == 4u);       /* pattern keeps running */
        CHECK(s_frames_bad == 0u);
    }
}

static void test_boundaries(void)
{
    uint32_t k;

    test_section("Release 1 ms under and over each 1 s mark, 1..20 s");
    for (k = 1u; k <= 20u; k++) {
        uint32_t t0;

        /* Just under k seconds. */
        sim_start(4u, BRIGHT_MAX);
        t0 = s_now + 7u;
        sim_edge(t0, true);
        sim_edge(t0 + k * 1000u - 1u, false);
        sim_run_until(t0 + k * 1000u + 200u);
        if (k == 1u) {
            CHECK(s_app.cur.pattern == 5u && s_app.cur.level == BRIGHT_MAX);
        } else {
            CHECK_MSG(s_app.cur.pattern == 4u &&
                      s_app.cur.level == level_after_steps(BRIGHT_MAX, k - 1u),
                      "under %u s: pattern %u level %u", k,
                      s_app.cur.pattern, s_app.cur.level);
        }
        CHECK(s_forced_saves == 0u);

        /* Just over k seconds. */
        sim_start(4u, BRIGHT_MAX);
        t0 = s_now + 7u;
        sim_edge(t0, true);
        sim_edge(t0 + k * 1000u + 1u, false);
        sim_run_until(t0 + k * 1000u + 200u);
        if (k == 20u) {
            CHECK(s_app.cur.pattern == 0u && s_app.cur.level == BRIGHT_MAX);
            CHECK(s_forced_saves == 1u);
        } else {
            CHECK_MSG(s_app.cur.pattern == 4u &&
                      s_app.cur.level == level_after_steps(BRIGHT_MAX, k),
                      "over %u s: pattern %u level %u", k,
                      s_app.cur.pattern, s_app.cur.level);
            CHECK(s_forced_saves == 0u);
        }
        CHECK(s_frames_bad == 0u);
    }
}

static void test_reset(void)
{
    uint32_t t0;
    uint32_t t;
    unsigned on_frames = 0u;
    unsigned off_frames = 0u;
    unsigned bad_blink = 0u;

    test_section("20 s hold: reset to pattern 1 at Max, saved at once, 3 blinks");
    sim_start(5u, BRIGHT_MEDIUM);
    t0 = s_now + 7u;
    sim_edge(t0, true);
    sim_edge(t0 + 25000u, false);

    sim_run_until(t0 + 19990u);
    CHECK(s_app.cur.pattern == 5u);
    CHECK(s_forced_saves == 0u);

    /* Step past the 20 s mark, frame by frame, checking the blinks. */
    sim_run_until(t0 + 20000u);
    CHECK(s_app.cur.pattern == 0u);
    CHECK(s_app.cur.level == BRIGHT_MAX);           /* steps discarded */
    CHECK(s_forced_saves == 1u);                    /* written at once */
    CHECK(s_app.saved.pattern == 0u && s_app.saved.level == BRIGHT_MAX);

    for (t = s_now; (int32_t)(t0 + 23000u - t) > 0; t += FRAME_PERIOD_MS) {
        rgb_t leds[NUM_LEDS];
        rgb_t dec[NUM_LEDS];
        uint8_t buf[WS_FRAME_BYTES];
        uint8_t level;
        uint32_t i;
        s_now = t + FRAME_PERIOD_MS;
        app_update(&s_app, s_now);
        if (!app_render(&s_app, s_now, leds, &level)) {
            continue;
        }
        led_encode_frame(leds, level, buf);
        if (!s_app.blink_active) {
            break;
        }
        if (frame_check(buf, 63u, dec) != 0) {
            bad_blink++;
            continue;
        }
        if (dec[0].r == 0u) {
            off_frames++;
        } else {
            on_frames++;
        }
        for (i = 0u; i < NUM_LEDS; i++) {
            /* white at Low: every channel equal to the Low ceiling (8) or 0 */
            if (dec[i].r != dec[0].r || dec[i].g != dec[0].r || dec[i].b != dec[0].r ||
                (dec[i].r != 0u && dec[i].r != led_level_max(BRIGHT_LOW))) {
                bad_blink++;
            }
        }
    }
    CHECK(bad_blink == 0u);
    CHECK_MSG(on_frames >= 70u && on_frames <= 80u, "on frames %u", on_frames);
    CHECK_MSG(off_frames >= 70u && off_frames <= 80u, "off frames %u", off_frames);

    /* Release at 25 s is ignored; no further save. */
    sim_run_until(t0 + 26000u + SAVE_SETTLE_MS);
    CHECK(s_app.cur.pattern == 0u && s_app.cur.level == BRIGHT_MAX);
    CHECK(s_saves == 1u);
    CHECK(!s_app.blink_active);
    CHECK(s_frames_bad == 0u);
}

static void test_hold_from_sleep(void)
{
    uint32_t t0;
    rgb_t leds[NUM_LEDS];
    uint8_t level;

    test_section("Hold from sleep: 1 s wakes to pattern 1 at stored level, then steps");
    sim_start(PATTERN_SLEEP, BRIGHT_HIGH);
    sim_run_until(s_now + 200u);
    CHECK(s_frames_sent == 1u);                     /* one all-zero frame  */
    CHECK(app_can_idle(&s_app, s_now));
    CHECK(!app_render(&s_app, s_now, leds, &level));

    t0 = s_now + 7u;
    sim_edge(t0, true);
    sim_edge(t0 + 2300u, false);
    sim_run_until(t0 + 990u);
    CHECK(s_app.cur.pattern == PATTERN_SLEEP);
    sim_run_until(t0 + 1010u);
    CHECK(s_app.cur.pattern == 0u);
    CHECK(s_app.cur.level == BRIGHT_HIGH);          /* stored level kept */
    sim_run_until(t0 + 2010u);
    CHECK(s_app.cur.level == BRIGHT_MAX);           /* next step applies */
    sim_run_until(t0 + 2500u);
    CHECK(s_app.cur.pattern == 0u && s_app.cur.level == BRIGHT_MAX);

    /* A 1.5 s hold from sleep only wakes. */
    sim_start(PATTERN_SLEEP, BRIGHT_LOW);
    (void)sim_hold(1500u);
    CHECK(s_app.cur.pattern == 0u && s_app.cur.level == BRIGHT_LOW);

    /* A tap from sleep wraps to pattern 1. */
    sim_start(PATTERN_SLEEP, BRIGHT_MEDIUM);
    (void)sim_hold(300u);
    CHECK(s_app.cur.pattern == 0u && s_app.cur.level == BRIGHT_MEDIUM);
    CHECK(s_frames_bad == 0u);
}

static void test_save_rule(void)
{
    uint32_t t_rel;
    uint32_t i;

    test_section("Save only after 5 s unchanged; cycling round writes nothing");
    sim_start(0u, BRIGHT_MAX);
    t_rel = sim_hold(200u) + 200u;
    sim_run_until(t_rel + SAVE_SETTLE_MS - 30u);
    CHECK(s_saves == 0u);
    sim_run_until(t_rel + SAVE_SETTLE_MS + 30u);
    CHECK(s_saves == 1u);
    CHECK(s_app.saved.pattern == 1u);

    /* PATTERN_COUNT quick taps come back to the same pattern: nothing to save. */
    sim_start(3u, BRIGHT_MAX);
    for (i = 0u; i < PATTERN_COUNT; i++) {
        (void)sim_hold(150u);
    }
    CHECK(s_app.cur.pattern == 3u);
    sim_run_until(s_now + 2u * SAVE_SETTLE_MS);
    CHECK(s_saves == 0u);

    /* A brightness change is saved 5 s after the last step. */
    sim_start(3u, BRIGHT_MAX);
    t_rel = sim_hold(2500u);        /* press time; steps at +1 s and +2 s */
    sim_run_until(t_rel + 2000u + SAVE_SETTLE_MS - 30u);
    CHECK(s_saves == 0u);
    sim_run_until(t_rel + 2000u + SAVE_SETTLE_MS + 30u);
    CHECK(s_saves == 1u);
    CHECK(s_app.saved.level == BRIGHT_MEDIUM && s_app.saved.pattern == 3u);
}

static void test_settings_pack(void)
{
    settings_t s;
    settings_t back;
    uint32_t p;
    uint32_t l;
    uint32_t b;
    int ok = 1;
    unsigned accepted = 0u;

    test_section("Pattern and level pack into one checked payload byte");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        for (l = 0u; l < BRIGHT_COUNT; l++) {
            s.pattern = (uint8_t)p;
            s.level = (uint8_t)l;
            if (!settings_unpack(settings_pack(s), &back) ||
                back.pattern != p || back.level != l) {
                ok = 0;
            }
        }
    }
    CHECK(ok);
    for (b = 0u; b < 256u; b++) {
        if (settings_payload_ok((uint8_t)b)) {
            accepted++;
        }
    }
    CHECK(accepted == PATTERN_COUNT * BRIGHT_COUNT);
    /* Records written by the first firmware (pattern in bits 0-3, level in
     * bits 4-5) read back as the same pattern and level. */
    ok = 1;
    for (p = 0u; p < 11u; p++) {
        for (l = 0u; l < BRIGHT_COUNT; l++) {
            if (!settings_unpack((uint8_t)(p | (l << 4)), &back) ||
                back.pattern != p || back.level != l) {
                ok = 0;
            }
        }
    }
    CHECK(ok);
    CHECK(!settings_payload_ok(0x80u));
    s = settings_default();
    CHECK(s.pattern == 0u && s.level == BRIGHT_MAX);
}

void suite_button(void)
{
    test_tap();
    test_holds_1_to_5_s();
    test_boundaries();
    test_reset();
    test_hold_from_sleep();
    test_save_rule();
    test_settings_pack();
}
