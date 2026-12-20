/*
 * dump_frames.c - runs the real pattern, encoder and app code (the same C
 * files as the firmware) on the host and writes, as JSON on stdout:
 *
 *  - for each of the 23 patterns and each of the 4 brightness levels,
 *    500 frames (10 s at 50 frames per second) exactly as the encoder
 *    sends them: each frame is encoded with led_encode_frame() and the
 *    encoded SPI bytes are decoded back to the 0..63 values the LEDs
 *    receive (red, green, blue per LED, in chain order);
 *  - the reset-blink frame (white at Low) the same way;
 *  - the timing constants of the button logic;
 *  - traces of the real app.c driven like main.c (20 ms ticks, button
 *    edges stamped in milliseconds) for a set of button scenarios, so the
 *    previewer's JavaScript port of the button logic can be checked
 *    against the C (sim/check_port.py).
 */
#include <stdio.h>
#include <string.h>

#include "app.h"
#include "led_encode.h"
#include "patterns.h"

#define FRAMES 500u

static const char k_b64[] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

static void put_b64(const uint8_t *p, size_t n)
{
    size_t i;
    putchar('"');
    for (i = 0u; i + 2u < n; i += 3u) {
        uint32_t v = ((uint32_t)p[i] << 16) | ((uint32_t)p[i + 1u] << 8) | p[i + 2u];
        putchar(k_b64[(v >> 18) & 63u]);
        putchar(k_b64[(v >> 12) & 63u]);
        putchar(k_b64[(v >> 6) & 63u]);
        putchar(k_b64[v & 63u]);
    }
    if (n - i == 1u) {
        uint32_t v = (uint32_t)p[i] << 16;
        printf("%c%c==", k_b64[(v >> 18) & 63u], k_b64[(v >> 12) & 63u]);
    } else if (n - i == 2u) {
        uint32_t v = ((uint32_t)p[i] << 16) | ((uint32_t)p[i + 1u] << 8);
        printf("%c%c%c=", k_b64[(v >> 18) & 63u], k_b64[(v >> 12) & 63u], k_b64[(v >> 6) & 63u]);
    }
    putchar('"');
}

/* Decode an encoded frame (as the SPI sends it) to R, G, B values per LED. */
static void decode(const uint8_t *buf, uint8_t *rgb)
{
    unsigned i;
    unsigned c;
    unsigned b;
    for (i = 0u; i < NUM_LEDS; i++) {
        uint8_t v[3];
        for (c = 0u; c < 3u; c++) {
            v[c] = 0u;
            for (b = 0u; b < 8u; b++) {
                v[c] = (uint8_t)((v[c] << 1) |
                                 (buf[WS_PREFIX_BYTES + i * 24u + c * 8u + b] == WS_BYTE_ONE));
            }
        }
        rgb[i * 3u] = v[1];          /* wire order is G, R, B */
        rgb[i * 3u + 1u] = v[0];
        rgb[i * 3u + 2u] = v[2];
    }
}

/* ---- button scenarios through the real app.c ---------------------------- */
typedef struct {
    uint32_t t;
    bool pressed;
} edge_t;

#define MAX_EDGES 64u
#define T0 1000u

static uint32_t s_lcg = 12345u;
static uint32_t lcg(uint32_t n)
{
    s_lcg = s_lcg * 1103515245u + 12345u;
    return (s_lcg >> 8) % n;
}

static unsigned s_nscen;

static void scenario(const char *name, settings_t start, const edge_t *e, unsigned ne)
{
    app_t a;
    rgb_t leds[NUM_LEDS];
    uint32_t end = (ne > 0u ? e[ne - 1u].t : T0) + 4000u;
    uint32_t now;
    unsigned k = 0u;
    unsigned tick = 0u;
    int pp = -1;
    int pl = -1;
    int pb = -1;
    uint32_t pf = 0u;
    int plev = -1;
    int pd = -1;
    int dclass;
    bool first = true;
    unsigned i;

    printf("%s\n  {\"name\": \"%s\", \"start\": [%u, %u], \"t0\": %u, \"edges\": [",
           s_nscen++ ? "," : "", name, start.pattern, start.level, T0);
    for (i = 0u; i < ne; i++) {
        printf("%s[%u, %d]", i ? ", " : "", e[i].t, e[i].pressed ? 1 : 0);
    }
    printf("], \"trace\": [");
    app_init(&a, start, T0);
    for (now = T0; (int32_t)(end - now) >= 0; now += FRAME_PERIOD_MS, tick++) {
        uint8_t level = 0u;
        int blink;
        bool sent;
        while (k < ne && (int32_t)(e[k].t - now) <= 0) {
            app_button_edge(&a, e[k].pressed, e[k].t);
            k++;
        }
        app_update(&a, now);
        sent = app_render(&a, now, leds, &level);
        blink = a.blink_active ? (leds[0].r != 0u ? 1 : 2) : 0;
        (void)sent;
        /* Record a tick whenever the setting, the blink state, the level
         * encoded, or the way the pattern frame count moves (same, +1,
         * restarted) differs from the tick before. */
        dclass = a.ctx.frame == pf ? 0 : a.ctx.frame == pf + 1u ? 1 : 2;
        if (a.cur.pattern != pp || a.cur.level != pl || blink != pb || (int)level != plev ||
            dclass != pd) {
            printf("%s[%u, %u, %u, %d, %u, %u]", first ? "" : ", ", tick, a.cur.pattern,
                   a.cur.level, blink, a.ctx.frame, level);
            first = false;
        }
        pp = a.cur.pattern;
        pl = a.cur.level;
        pb = blink;
        pf = a.ctx.frame;
        plev = level;
        pd = dclass;
    }
    printf("], \"ticks\": %u}", tick);
}

static void scenarios(void)
{
    edge_t e[MAX_EDGES];
    char name[64];
    settings_t s;
    unsigned k;
    int d;
    unsigned n;
    unsigned i;

    s.pattern = 0u;
    s.level = BRIGHT_MAX;
    e[0].t = 2000u;
    e[0].pressed = true;
    e[1].t = 2300u;
    e[1].pressed = false;
    scenario("tap", s, e, 2u);
    for (k = 1u; k <= 5u; k++) {
        e[1].t = 2000u + k * 1000u + 300u;
        snprintf(name, sizeof name, "hold %u.3 s", k);
        scenario(name, s, e, 2u);
    }
    s.pattern = 3u;
    s.level = BRIGHT_HIGH;
    for (k = 1u; k <= 20u; k++) {
        for (d = -1; d <= 1; d++) {
            e[1].t = (uint32_t)((int32_t)(2000u + k * 1000u) + d);
            snprintf(name, sizeof name, "hold %u s %+d ms", k, d);
            scenario(name, s, e, 2u);
        }
    }
    e[1].t = 2000u + 25000u;
    scenario("hold 25 s", s, e, 2u);
    s.pattern = PATTERN_SLEEP;
    s.level = BRIGHT_MEDIUM;
    {
        static const uint32_t holds[] = { 300u, 999u, 1000u, 1001u, 2500u, 4000u, 19999u, 21000u };
        for (i = 0u; i < sizeof holds / sizeof holds[0]; i++) {
            e[1].t = 2000u + holds[i];
            snprintf(name, sizeof name, "from sleep, hold %u ms", holds[i]);
            scenario(name, s, e, 2u);
        }
    }
    for (n = 0u; n < 20u; n++) {
        uint32_t t = 1500u;
        unsigned ne = 2u * (4u + lcg(8u));
        s.pattern = (uint8_t)lcg(PATTERN_COUNT);
        s.level = (uint8_t)lcg(BRIGHT_COUNT);
        for (i = 0u; i < ne; i += 2u) {
            uint32_t r = lcg(4u);
            uint32_t held = r == 0u ? lcg(1000u) : r == 1u ? lcg(5000u) : lcg(25001u);
            e[i].t = t;
            e[i].pressed = true;
            e[i + 1u].t = t + held;
            e[i + 1u].pressed = false;
            t += held + 1u + lcg(3000u);
        }
        snprintf(name, sizeof name, "random %u", n + 1u);
        scenario(name, s, e, ne);
    }
}

int main(void)
{
    static uint8_t buf[WS_FRAME_BYTES];
    static uint8_t vals[FRAMES * NUM_LEDS * 3u];
    rgb_t leds[NUM_LEDS];
    pattern_ctx_t ctx;
    unsigned p;
    unsigned l;
    unsigned f;
    unsigned i;

    printf("{\n\"generated_by\": \"sim/dump_frames.c (c/src/portable patterns, led_encode, app)\",\n");
    printf("\"fps\": %u, \"frame_ms\": %u, \"frames\": %u, \"num_leds\": %u,\n",
           1000u / FRAME_PERIOD_MS, FRAME_PERIOD_MS, FRAMES, NUM_LEDS);
    printf("\"patterns\": [");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        printf("%s\"%s\"", p ? ", " : "", g_patterns[p].name);
    }
    printf("],\n\"levels\": [\"Low\", \"Medium\", \"High\", \"Max\"],\n\"level_max\": [");
    for (l = 0u; l < BRIGHT_COUNT; l++) {
        printf("%s%u", l ? ", " : "", led_level_max((uint8_t)l));
    }
    printf("],\n\"cap\": %u,\n", LED_CAP_MAX);
    printf("\"consts\": {\"HOLD_STEP_MS\": %u, \"HOLD_RESET_MS\": %u, \"SAVE_SETTLE_MS\": %u, "
           "\"BLINK_COUNT\": %u, \"BLINK_ON_MS\": %u, \"BLINK_PERIOD_MS\": %u, "
           "\"PATTERN_COUNT\": %u, \"PATTERN_SLEEP\": %u, \"BRIGHT_COUNT\": %u, "
           "\"BRIGHT_LOW\": %u, \"BRIGHT_MAX\": %u, \"FRAME_PERIOD_MS\": %u},\n",
           HOLD_STEP_MS, HOLD_RESET_MS, SAVE_SETTLE_MS, BLINK_COUNT, BLINK_ON_MS,
           BLINK_PERIOD_MS, PATTERN_COUNT, PATTERN_SLEEP, BRIGHT_COUNT, BRIGHT_LOW, BRIGHT_MAX,
           FRAME_PERIOD_MS);

    for (i = 0u; i < NUM_LEDS; i++) {
        leds[i] = rgb(255u, 255u, 255u);
    }
    led_encode_frame(leds, BRIGHT_LOW, buf);
    decode(buf, vals);
    printf("\"blink_on\": ");
    put_b64(vals, NUM_LEDS * 3u);
    printf(",\n\"data\": [\n");
    for (p = 0u; p < PATTERN_COUNT; p++) {
        printf(" [");
        for (l = 0u; l < BRIGHT_COUNT; l++) {
            pattern_start(&ctx, (uint8_t)p);
            for (f = 0u; f < FRAMES; f++) {
                pattern_render(&ctx, (uint8_t)p, leds);
                led_encode_frame(leds, (uint8_t)l, buf);
                decode(buf, &vals[f * NUM_LEDS * 3u]);
            }
            printf("%s", l ? ",\n  " : "");
            put_b64(vals, sizeof vals);
        }
        printf("]%s\n", p + 1u < PATTERN_COUNT ? "," : "");
    }
    printf("],\n\"scenarios\": [");
    scenarios();
    printf("\n]\n}\n");
    return 0;
}
