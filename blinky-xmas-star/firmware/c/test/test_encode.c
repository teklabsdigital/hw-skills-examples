/*
 * test_encode.c - the frame encoder: SPI bit coding against the LED
 * timing, GRB order, gamma, brightness levels and the 25 percent cap.
 */
#include <math.h>
#include <string.h>
#include "testlib.h"
#include "led_encode.h"
#include "patterns.h"

/* ---- frame decoder shared with the other suites ---------------------- */

static int byte_to_bit(uint8_t b)
{
    if (b == WS_BYTE_ZERO) {
        return 0;
    }
    if (b == WS_BYTE_ONE) {
        return 1;
    }
    return -1;
}

int frame_check(const uint8_t *buf, uint8_t max_value, rgb_t *decoded)
{
    uint32_t i;
    uint32_t led;

    for (i = 0u; i < WS_PREFIX_BYTES; i++) {
        if (buf[i] != 0u) {
            return 1;                       /* prefix must be all low */
        }
    }
    for (led = 0u; led < NUM_LEDS; led++) {
        uint8_t ch[3];
        uint32_t c;
        for (c = 0u; c < 3u; c++) {
            uint32_t bit;
            uint32_t v = 0u;
            for (bit = 0u; bit < 8u; bit++) {
                int b = byte_to_bit(buf[WS_PREFIX_BYTES + led * 24u + c * 8u + bit]);
                if (b < 0) {
                    return 2;               /* not a valid LED code */
                }
                v = (v << 1) | (uint32_t)b;
            }
            if (v > max_value || v > LED_CAP_MAX) {
                return 3;                   /* over the cap */
            }
            ch[c] = (uint8_t)v;
        }
        if (decoded != NULL) {
            decoded[led] = rgb(ch[1], ch[0], ch[2]);   /* sent as G, R, B */
        }
    }
    return 0;
}

unsigned frame_max_value(const uint8_t *buf)
{
    rgb_t d[NUM_LEDS];
    unsigned m = 0u;
    uint32_t i;
    if (frame_check(buf, 255u, d) != 0) {
        return 256u;
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        if (d[i].r > m) { m = d[i].r; }
        if (d[i].g > m) { m = d[i].g; }
        if (d[i].b > m) { m = d[i].b; }
    }
    return m;
}

/* ---- SPI timing ------------------------------------------------------ */

/* Run length of leading ones in a byte, and check it is ones then zeros. */
static int high_bits(uint8_t b)
{
    int n = 0;
    while (n < 8 && (b & (0x80u >> n))) {
        n++;
    }
    if (n < 8 && (uint8_t)(b << n) != 0u) {
        return -1;                  /* a high after a low: not one pulse */
    }
    return n;
}

static void check_timing_at(uint64_t f_hz)
{
    /* bit time in picoseconds: SPI clock = PCLK / 8 (PCLK = HSI48). */
    uint64_t bit_ps = (uint64_t)WS_SPI_DIV * 1000000000000ull / f_hz;
    int h0 = high_bits(WS_BYTE_ZERO);
    int h1 = high_bits(WS_BYTE_ONE);
    uint64_t t0h = (uint64_t)h0 * bit_ps;
    uint64_t t1h = (uint64_t)h1 * bit_ps;
    uint64_t t0l = (uint64_t)(8 - h0) * bit_ps;
    uint64_t t1l = (uint64_t)(8 - h1) * bit_ps;
    uint64_t period = 8u * bit_ps;
    /* Frame: prefix + 1200 codes at the slow end of the band. */
    uint64_t frame_ps = (uint64_t)WS_FRAME_BYTES * period;

    CHECK(h0 == (int)WS_ZERO_HIGH_BITS);
    CHECK(h1 == (int)WS_ONE_HIGH_BITS);
    /* SK6805MICRO-J datasheet section 10 p7; instructions.md LED chain. */
    CHECK_MSG(t0h >= 250000u && t0h <= 400000u, "T0H %llu ps", (unsigned long long)t0h);
    CHECK_MSG(t1h >= 630000u && t1h <= 1000000u, "T1H %llu ps", (unsigned long long)t1h);
    CHECK_MSG(t0l >= 800000u, "T0L %llu ps", (unsigned long long)t0l);
    CHECK_MSG(t1l >= 200000u, "T1L %llu ps", (unsigned long long)t1l);
    CHECK_MSG(period >= 1200000u, "period %llu ps", (unsigned long long)period);
    /* Longest low inside a frame: a 0 code's low part (no gaps assumed). */
    CHECK(t0l < 20000000u);
    /* Reset low between frames: the frame period minus the frame time must
     * leave more than 200 us, and the hardware layer's minimum gap too. */
    CHECK((uint64_t)FRAME_PERIOD_MS * 1000000000u - frame_ps > 200000000u);
    CHECK((uint64_t)WS_MIN_RESET_US * 1000000u > 200000000u);
}

static void test_spi_timing(void)
{
    test_section("SPI bit coding meets SK6805 timing over the HSI48 band");
    /* instructions.md LED chain: HSI48 47.44 to 48.88 MHz over 0..85 C. */
    check_timing_at(47440000u);
    check_timing_at(48000000u);
    check_timing_at(48880000u);
    /* instructions.md "can": T0H 0.327-0.337 us, T1H 0.818-0.843 us. */
    {
        uint64_t slow = 8u * 1000000000000ull / 47440000u;
        uint64_t fast = 8u * 1000000000000ull / 48880000u;
        CHECK(2u * fast >= 327000u && 2u * slow <= 338000u);
        CHECK(5u * fast >= 818000u && 5u * slow <= 844000u);
    }
    CHECK(WS_PCLK_HZ / WS_SPI_DIV == 6000000u);
}

static void test_grb_order(void)
{
    rgb_t leds[NUM_LEDS];
    rgb_t back[NUM_LEDS];
    uint8_t buf[WS_FRAME_BYTES];
    uint32_t i;
    int ok = 1;

    test_section("Encoder sends G, R, B, high bit first, values round-trip");
    for (i = 0u; i < NUM_LEDS; i++) {
        leds[i] = rgb((uint8_t)(i * 5u), (uint8_t)(255u - i * 3u), (uint8_t)(i * 2u));
    }
    led_encode_frame(leds, BRIGHT_MAX, buf);
    CHECK(frame_check(buf, 63u, back) == 0);
    for (i = 0u; i < NUM_LEDS; i++) {
        if (back[i].r != led_output_value(leds[i].r, BRIGHT_MAX) ||
            back[i].g != led_output_value(leds[i].g, BRIGHT_MAX) ||
            back[i].b != led_output_value(leds[i].b, BRIGHT_MAX)) {
            ok = 0;
        }
    }
    CHECK(ok);
    /* First data byte is the MSB of green of LED 1. */
    leds[0] = rgb(0u, 255u, 0u);
    led_encode_frame(leds, BRIGHT_MAX, buf);
    CHECK(buf[WS_PREFIX_BYTES + 2u] == WS_BYTE_ONE);   /* 63 = 0b00111111 */
    CHECK(buf[WS_PREFIX_BYTES + 1u] == WS_BYTE_ZERO);
    CHECK(buf[WS_PREFIX_BYTES + 8u] == WS_BYTE_ZERO);  /* red MSB */
}

static void test_levels_and_gamma(void)
{
    uint32_t x;
    uint32_t lv;
    int ok_cap = 1;
    int ok_mono = 1;
    int ok_gamma = 1;
    static const double frac[BRIGHT_COUNT] = { 0.03, 0.06, 0.12, 0.25 };

    test_section("Brightness levels 3/6/12/25 %, gamma, hard cap 63");
    for (lv = 0u; lv < BRIGHT_COUNT; lv++) {
        uint8_t mx = led_level_max((uint8_t)lv);
        double want = 255.0 * frac[lv];
        CHECK_MSG(fabs((double)mx - want) <= 0.8, "level %u max %u", lv, mx);
        CHECK(led_output_value(255u, (uint8_t)lv) == mx);
        for (x = 0u; x < 256u; x++) {
            uint8_t v = led_output_value((uint8_t)x, (uint8_t)lv);
            double g = (double)mx * pow((double)x / 255.0, 2.2);
            if (v > LED_CAP_MAX || v > mx) {
                ok_cap = 0;
            }
            if (x > 0u && v < led_output_value((uint8_t)(x - 1u), (uint8_t)lv)) {
                ok_mono = 0;
            }
            if (fabs((double)v - g) > 0.51) {
                ok_gamma = 0;
            }
        }
    }
    CHECK(ok_cap);
    CHECK(ok_mono);
    CHECK(ok_gamma);
    /* Out-of-range level falls back to Max, still capped. */
    CHECK(led_output_value(255u, 200u) == 63u);
    /* Levels are in rising order and each roughly doubles. */
    CHECK(led_level_max(BRIGHT_LOW) < led_level_max(BRIGHT_MEDIUM));
    CHECK(led_level_max(BRIGHT_MEDIUM) < led_level_max(BRIGHT_HIGH));
    CHECK(led_level_max(BRIGHT_HIGH) < led_level_max(BRIGHT_MAX));
    CHECK(led_level_max(BRIGHT_MAX) == LED_CAP_MAX);
}

static void test_cap_every_pattern_every_level(void)
{
    static pattern_ctx_t ctx;
    rgb_t leds[NUM_LEDS];
    uint8_t buf[WS_FRAME_BYTES];
    uint32_t p;
    uint32_t lv;
    uint32_t f;
    unsigned bad = 0u;
    unsigned frames = 0u;

    test_section("Every frame byte <= 63: all 11 patterns x 4 levels x 3000 frames");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        for (lv = 0u; lv < BRIGHT_COUNT; lv++) {
            pattern_start(&ctx, (uint8_t)p);
            for (f = 0u; f < 3000u; f++) {      /* 60 s of animation */
                pattern_render(&ctx, (uint8_t)p, leds);
                led_encode_frame(leds, (uint8_t)lv, buf);
                if (frame_check(buf, led_level_max((uint8_t)lv), NULL) != 0) {
                    bad++;
                }
                frames++;
            }
        }
    }
    CHECK_MSG(bad == 0u, "%u of %u frames over the cap or badly coded", bad, frames);

    /* Worst case input: full white everywhere at every level. */
    for (lv = 0u; lv < BRIGHT_COUNT; lv++) {
        for (f = 0u; f < NUM_LEDS; f++) {
            leds[f] = rgb(255u, 255u, 255u);
        }
        led_encode_frame(leds, (uint8_t)lv, buf);
        CHECK(frame_check(buf, 63u, NULL) == 0);
        CHECK(frame_max_value(buf) == led_level_max((uint8_t)lv));
    }
}

static void test_long_run_cap(void)
{
    static pattern_ctx_t ctx;
    rgb_t leds[NUM_LEDS];
    uint8_t buf[WS_FRAME_BYTES];
    uint32_t p;
    uint32_t f;
    unsigned bad = 0u;

    test_section("Long run: each pattern 30 minutes at Max, cap never exceeded");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        pattern_start(&ctx, (uint8_t)p);
        for (f = 0u; f < 90000u; f++) {          /* 30 min at 50 fps */
            pattern_render(&ctx, (uint8_t)p, leds);
            if ((f & 15u) == 0u) {
                led_encode_frame(leds, BRIGHT_MAX, buf);
                if (frame_check(buf, 63u, NULL) != 0) {
                    bad++;
                }
            }
        }
    }
    CHECK(bad == 0u);
}

void suite_encode(void)
{
    test_spi_timing();
    test_grb_order();
    test_levels_and_gamma();
    test_cap_every_pattern_every_level();
    test_long_run_cap();
}
