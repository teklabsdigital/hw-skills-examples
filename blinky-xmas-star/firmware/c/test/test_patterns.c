/*
 * test_patterns.c - determinism, pattern stepping and wrap, and basic
 * sanity of each pattern.
 */
#include <string.h>
#include "testlib.h"
#include "app.h"
#include "led_encode.h"
#include "patterns.h"

static void run_pattern(uint8_t index, uint32_t frames, uint8_t *log)
{
    static pattern_ctx_t ctx;
    rgb_t leds[NUM_LEDS];
    uint8_t buf[WS_FRAME_BYTES];
    uint32_t f;

    pattern_start(&ctx, index);
    for (f = 0u; f < frames; f++) {
        pattern_render(&ctx, index, leds);
        led_encode_frame(leds, BRIGHT_MAX, buf);
        memcpy(log + (size_t)f * WS_FRAME_BYTES, buf, WS_FRAME_BYTES);
    }
}

static void test_determinism(void)
{
    enum { FRAMES = 1500 };   /* 30 s */
    static uint8_t run1[(size_t)FRAMES * WS_FRAME_BYTES];
    static uint8_t run2[(size_t)FRAMES * WS_FRAME_BYTES];
    uint8_t p;

    test_section("Determinism: every pattern gives the same frames twice");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        run_pattern(p, FRAMES, run1);
        run_pattern(p, FRAMES, run2);
        CHECK_MSG(memcmp(run1, run2, sizeof run1) == 0, "pattern %u differs", p + 1u);
    }
}

static void test_patterns_look_alive(void)
{
    static pattern_ctx_t ctx;
    rgb_t leds[NUM_LEDS];
    rgb_t first[NUM_LEDS];
    uint8_t p;
    uint32_t f;
    uint32_t i;

    test_section("Each Christmas pattern lights and animates; sleep is dark");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        unsigned lit = 0u;
        unsigned changed = 0u;
        pattern_start(&ctx, p);
        for (f = 0u; f < 500u; f++) {
            pattern_render(&ctx, p, leds);
            if (f == 0u) {
                memcpy(first, leds, sizeof leds);
            }
            for (i = 0u; i < NUM_LEDS; i++) {
                if (leds[i].r | leds[i].g | leds[i].b) {
                    lit++;
                }
            }
            if (memcmp(first, leds, sizeof leds) != 0) {
                changed++;
            }
        }
        if (p == PATTERN_SLEEP) {
            CHECK(lit == 0u);
        } else {
            CHECK_MSG(lit > 0u && changed > 0u, "pattern %u dark or static", p + 1u);
        }
    }
}

static void test_mirror_patterns(void)
{
    static pattern_ctx_t ctx;
    rgb_t leds[NUM_LEDS];
    /* 0-based: candy cane, starburst, carousel, aurora, comet, fireworks,
     * marquee, rainbow, breathing, jingle bells, Bethlehem, twin comets. */
    static const uint8_t mirrored[] = { 1u, 2u, 5u, 6u, 7u, 10u, 12u, 14u, 16u, 19u, 20u, 21u };
    uint32_t k;
    uint32_t f;
    uint32_t p;
    int ok = 1;

    test_section("Outline patterns send index k to LED k and LED 25+k");
    for (k = 0u; k < sizeof mirrored; k++) {
        pattern_start(&ctx, mirrored[k]);
        for (f = 0u; f < 400u; f++) {
            pattern_render(&ctx, mirrored[k], leds);
            for (p = 0u; p < RING_LEDS; p++) {
                if (memcmp(&leds[p], &leds[RING_LEDS + p], sizeof(rgb_t)) != 0) {
                    ok = 0;
                }
            }
        }
    }
    CHECK(ok);
}

static uint8_t peak(rgb_t c)
{
    uint8_t m = c.r;
    if (c.g > m) {
        m = c.g;
    }
    if (c.b > m) {
        m = c.b;
    }
    return m;
}

/* The user's ask after the first star was built: every pattern should swing
 * properly from dark to bright, not shimmer round the middle. In 30 s, at
 * least half the LEDs must both drop to 50 or below (looks dark after the
 * gamma) and reach 200 or more, judged on each LED's brightest channel. */
static void test_dark_to_bright(void)
{
    static pattern_ctx_t ctx;
    rgb_t leds[NUM_LEDS];
    uint8_t lo[NUM_LEDS];
    uint8_t hi[NUM_LEDS];
    uint8_t p;
    uint32_t f;
    uint32_t i;

    test_section("Each Christmas pattern swings from dark to bright on most LEDs");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        unsigned deep = 0u;
        if (p == PATTERN_SLEEP) {
            continue;
        }
        memset(lo, 255, sizeof lo);
        memset(hi, 0, sizeof hi);
        pattern_start(&ctx, p);
        for (f = 0u; f < 1500u; f++) {
            pattern_render(&ctx, p, leds);
            for (i = 0u; i < NUM_LEDS; i++) {
                uint8_t v = peak(leds[i]);
                if (v < lo[i]) {
                    lo[i] = v;
                }
                if (v > hi[i]) {
                    hi[i] = v;
                }
            }
        }
        for (i = 0u; i < NUM_LEDS; i++) {
            if (lo[i] <= 50u && hi[i] >= 200u) {
                deep++;
            }
        }
        CHECK_MSG(deep >= NUM_LEDS / 2u, "pattern %u (%s): only %u of 50 LEDs go dark-to-bright",
                  p + 1u, g_patterns[p].name, deep);
    }
}

static void test_stepping_and_wrap(void)
{
    app_t a;
    rgb_t leds[NUM_LEDS];
    uint8_t level;
    uint32_t t = 1000u;
    uint32_t i;
    int ok = 1;

    test_section("Taps step through every pattern and wrap to 1; frame follows within one step");
    app_init(&a, settings_default(), t);
    for (i = 1u; i <= 2u * PATTERN_COUNT; i++) {
        app_button_edge(&a, true, t);
        app_button_edge(&a, false, t + 200u);
        t += 400u;
        app_update(&a, t);
        if (a.cur.pattern != i % PATTERN_COUNT) {
            ok = 0;
        }
        /* The very next frame is the new pattern, starting from frame 0. */
        if (a.cur.pattern != PATTERN_SLEEP) {
            (void)app_render(&a, t, leds, &level);
            if (a.ctx.frame != 1u) {
                ok = 0;
            }
        }
    }
    CHECK(ok);
    CHECK(a.cur.level == BRIGHT_MAX);
}

void suite_patterns(void)
{
    test_determinism();
    test_patterns_look_alive();
    test_mirror_patterns();
    test_dark_to_bright();
    test_stepping_and_wrap();
}
