/*
 * patterns.c - the light patterns. One function per pattern, each with a
 * one-line description. At 50 frames per second (config.h).
 *
 * Outline helpers: ring position p = 0..24 runs round the outline from the
 * neck. set_ring() sends p to front LED p and back LED 25+p, which turns
 * the same way for a viewer of either face (instructions.md, LED chain).
 * Tips are at p = 2, 7, 12, 17, 22.
 */
#include "patterns.h"

/* ------------------------------------------------------------------------ */
/* Helpers                                                                   */
/* ------------------------------------------------------------------------ */

static void set_ring(rgb_t out[NUM_LEDS], uint32_t p, rgb_t c)
{
    out[p] = c;
    out[RING_LEDS + p] = c;
}

static void fill_all(rgb_t out[NUM_LEDS], rgb_t c)
{
    uint32_t i;
    for (i = 0u; i < NUM_LEDS; i++) {
        out[i] = c;
    }
}

/* Distance from the tip within a point: 0 at the tip, 2 at the valleys. */
static uint32_t tip_distance(uint32_t p)
{
    uint32_t o = p % LEDS_PER_POINT;
    return (o > TIP_OFFSET) ? (o - TIP_OFFSET) : (TIP_OFFSET - o);
}

static uint8_t max8(uint8_t a, uint8_t b)
{
    return (a > b) ? a : b;
}

/* Ease an 8.8 fixed-point value 1/2^shift of the way towards target. */
static uint16_t ease16(uint16_t cur, uint8_t target, uint32_t shift)
{
    int32_t c = (int32_t)cur;
    int32_t t = (int32_t)target << 8;
    c += (t - c) / (int32_t)(1u << shift);
    if (c < 0) {
        c = 0;
    }
    return (uint16_t)c;
}

/* ------------------------------------------------------------------------ */
/* 1. Candlelight: warm white, each LED flickering gently on its own.        */
/* ------------------------------------------------------------------------ */
static void pat_candlelight(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t warm = rgb(255u, 120u, 22u);
    uint32_t i;

    for (i = 0u; i < NUM_LEDS; i++) {
        if (x->frame == 0u) {
            x->c[i] = (uint8_t)(170u + rng_below(&x->rng, 60u));
            x->a[i] = (uint16_t)(x->c[i] << 8);
        }
        if (rng_below(&x->rng, 12u) == 0u) {
            x->c[i] = (uint8_t)(150u + rng_below(&x->rng, 106u));
        }
        if (rng_below(&x->rng, 600u) == 0u) {
            x->c[i] = 80u;                      /* a rare draught dip */
        }
        x->a[i] = ease16(x->a[i], x->c[i], 3u);
        out[i] = rgb_scale(warm, (uint8_t)(x->a[i] >> 8));
    }
}

/* ------------------------------------------------------------------------ */
/* 2. Candy cane: red and white stripes rotating slowly round the outline.   */
/* ------------------------------------------------------------------------ */
static void pat_candy_cane(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t red = rgb(255u, 0u, 0u);
    const rgb_t white = rgb(255u, 200u, 170u);
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        /* Five red-white pairs round the outline; one pair passes a point
         * every 2.5 s. Units: 1/256 of a stripe-pair cycle, times 256. */
        uint32_t u = p * 13107u + x->frame * 524u;
        int32_t s = (int32_t)sin8((uint8_t)(u >> 8)) - 127;
        int32_t w = s * 3 + 127;               /* sharpen the stripe edge */
        if (w < 0) {
            w = 0;
        } else if (w > 255) {
            w = 255;
        }
        set_ring(out, p, rgb_blend(red, white, (uint8_t)w));
    }
}

/* ------------------------------------------------------------------------ */
/* 3. Starburst: each tip in turn flashes bright gold and the light runs     */
/*    down both arms and fades.                                              */
/* ------------------------------------------------------------------------ */
#define STARBURST_CYCLE 45u     /* frames per tip (0.9 s) */
static void pat_starburst(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t gold = rgb(255u, 150u, 10u);
    const rgb_t hot = rgb(255u, 235u, 160u);
    const rgb_t glow = rgb_scale(gold, 22u);
    uint32_t point = (x->frame / STARBURST_CYCLE) % NUM_POINTS;
    uint32_t f = x->frame % STARBURST_CYCLE;
    uint32_t tip = point * LEDS_PER_POINT + TIP_OFFSET;
    uint32_t p;

    /* Energy per ring position in x->a (8.8), decaying each frame. */
    for (p = 0u; p < RING_LEDS; p++) {
        x->a[p] = (uint16_t)(x->a[p] - x->a[p] / 9u);
    }
    if (f == 0u) {
        x->a[tip] = 0xFFFFu;
    } else if (f % 4u == 0u && f / 4u <= 3u) {
        uint32_t k = f / 4u;                           /* 1, 2, 3 */
        uint16_t e = (uint16_t)((255u - 60u * k) << 8);
        uint32_t left = (tip + RING_LEDS - k) % RING_LEDS;
        uint32_t right = (tip + k) % RING_LEDS;
        if (x->a[left] < e) {
            x->a[left] = e;
        }
        if (x->a[right] < e) {
            x->a[right] = e;
        }
    }
    for (p = 0u; p < RING_LEDS; p++) {
        uint8_t level = (uint8_t)(x->a[p] >> 8);
        rgb_t c = rgb_scale(gold, level);
        if (level > 180u) {
            c = rgb_blend(c, hot, (uint8_t)((level - 180u) * 3u));
        }
        set_ring(out, p, rgb_add(glow, c));
    }
}

/* ------------------------------------------------------------------------ */
/* 4. Holly and berries: deep green with red berries popping on at random    */
/*    and fading out.                                                        */
/* ------------------------------------------------------------------------ */
static void pat_holly(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t green = rgb(0u, 110u, 18u);
    const rgb_t red = rgb(255u, 0u, 8u);
    uint32_t i;

    if (rng_below(&x->rng, 10u) == 0u) {
        i = rng_below(&x->rng, NUM_LEDS);
        if (x->c[i] == 0u) {
            x->c[i] = 255u;                 /* pop on            */
            x->a[i] = 25u;                  /* hold for 0.5 s    */
        }
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        if (x->a[i] > 0u) {
            x->a[i]--;
        } else if (x->c[i] > 0u) {
            x->c[i] = (uint8_t)((x->c[i] > 4u) ? (x->c[i] - 4u) : 0u);
        }
        out[i] = rgb_blend(green, red, x->c[i]);
    }
}

/* ------------------------------------------------------------------------ */
/* 5. Snowfall: cool blue with white sparkles that appear and melt away.     */
/* ------------------------------------------------------------------------ */
static void pat_snowfall(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t blue = rgb(0u, 40u, 150u);
    const rgb_t white = rgb(200u, 220u, 255u);
    uint32_t i;

    if (rng_below(&x->rng, 6u) == 0u) {
        i = rng_below(&x->rng, NUM_LEDS);
        if (x->c[i] == 0u) {
            x->b[i] = 1u;                   /* start rising */
        }
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        if (x->b[i] != 0u) {
            uint32_t v = (uint32_t)x->c[i] + 64u;
            if (v >= 255u) {
                v = 255u;
                x->b[i] = 0u;               /* now melt */
            }
            x->c[i] = (uint8_t)v;
        } else if (x->c[i] > 0u) {
            x->c[i] = (uint8_t)((x->c[i] > 3u) ? (x->c[i] - 3u) : 0u);
        }
        out[i] = rgb_blend(blue, white, x->c[i]);
    }
}

/* ------------------------------------------------------------------------ */
/* 6. Five-point carousel: each point its own colour (red, green, gold,      */
/*    blue, white), the colours stepping round the points.                   */
/* ------------------------------------------------------------------------ */
#define CAROUSEL_STEP 50u       /* frames per step (1 s)   */
#define CAROUSEL_FADE 12u       /* crossfade frames         */
static void pat_carousel(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t shape[3] = { 255u, 200u, 140u };  /* tip..valley */
    const rgb_t colours[NUM_POINTS] = {
        rgb(255u, 0u, 0u),        /* red   */
        rgb(0u, 200u, 10u),       /* green */
        rgb(255u, 150u, 0u),      /* gold  */
        rgb(0u, 30u, 255u),       /* blue  */
        rgb(210u, 210u, 210u),    /* white */
    };
    uint32_t m = (x->frame / CAROUSEL_STEP) % NUM_POINTS;
    uint32_t f = x->frame % CAROUSEL_STEP;
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint32_t q = p / LEDS_PER_POINT;
        rgb_t cur = colours[(q + NUM_POINTS - m) % NUM_POINTS];
        rgb_t c = cur;
        if (x->frame >= CAROUSEL_STEP && f < CAROUSEL_FADE) {
            rgb_t prev = colours[(q + NUM_POINTS + 1u - m) % NUM_POINTS];
            c = rgb_blend(prev, cur, (uint8_t)(f * 255u / CAROUSEL_FADE));
        }
        set_ring(out, p, rgb_scale(c, shape[tip_distance(p)]));
    }
}

/* ------------------------------------------------------------------------ */
/* 7. Aurora: slow green, teal and violet waves sweeping round the star.     */
/* ------------------------------------------------------------------------ */
static rgb_t aurora_palette(uint8_t u)
{
    const rgb_t pal[3] = {
        rgb(0u, 255u, 70u),       /* green  */
        rgb(0u, 190u, 170u),      /* teal   */
        rgb(140u, 0u, 255u),      /* violet */
    };
    uint32_t v = (uint32_t)u * 3u;
    uint32_t seg = v >> 8;
    return rgb_blend(pal[seg], pal[(seg + 1u) % 3u], (uint8_t)(v & 255u));
}

static void pat_aurora(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    uint32_t t = x->frame;
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint8_t w1 = sin8((uint8_t)(p * 18u + (t >> 1)));
        uint8_t w2 = sin8((uint8_t)(p * 7u + 1000u - ((t * 3u) >> 3)));
        uint8_t hue = (uint8_t)(w1 + (w2 >> 1) + (t >> 3));
        uint8_t wave = sin8((uint8_t)(p * 31u + ((t * 5u) >> 2)));
        uint8_t level = (uint8_t)(90u + scale8(wave, 165u));
        set_ring(out, p, rgb_scale(aurora_palette(hue), level));
    }
}

/* ------------------------------------------------------------------------ */
/* 8. Comet: a gold comet with a fading tail circling the outline; front     */
/*    and back move together for both viewers.                               */
/* ------------------------------------------------------------------------ */
#define COMET_CIRCLE (RING_LEDS * 256u)   /* outline length, 1/256 LED */
#define COMET_SPEED  51u                  /* 1/256 LED per frame: 2.5 s lap */
#define COMET_TAIL   (9u * 256u)          /* tail length              */
static void pat_comet(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t head = rgb(255u, 210u, 90u);
    const rgb_t tail = rgb(255u, 60u, 0u);
    uint32_t h = (x->frame * COMET_SPEED) % COMET_CIRCLE;
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint32_t pp = p * 256u;
        uint32_t behind = (h + COMET_CIRCLE - pp) % COMET_CIRCLE;
        uint32_t ahead = (pp + COMET_CIRCLE - h) % COMET_CIRCLE;
        uint8_t level = 0u;

        if (behind < COMET_TAIL) {
            uint32_t lin = 255u - behind * 255u / COMET_TAIL;
            level = (uint8_t)(lin * lin / 255u);
        }
        if (ahead > 0u && ahead < 256u) {
            level = max8(level, (uint8_t)(256u - ahead - 1u)); /* leading edge */
        }
        set_ring(out, p, rgb_scale(rgb_blend(tail, head, level), level));
    }
}

/* ------------------------------------------------------------------------ */
/* 9. Classic bulbs: red, green, blue, orange, white in a repeating order,   */
/*    each bulb slowly fading in and out at its own pace.                    */
/* ------------------------------------------------------------------------ */
static void pat_classic_bulbs(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t colours[5] = {
        rgb(255u, 0u, 0u),        /* red    */
        rgb(0u, 220u, 0u),        /* green  */
        rgb(0u, 40u, 255u),       /* blue   */
        rgb(255u, 90u, 0u),       /* orange */
        rgb(220u, 200u, 160u),    /* warm white, like an old bulb */
    };
    uint32_t i;

    for (i = 0u; i < NUM_LEDS; i++) {
        uint8_t level;
        if (x->frame == 0u) {
            x->a[i] = (uint16_t)rng_below(&x->rng, 65536u);      /* phase */
            x->b[i] = (uint16_t)(120u + rng_below(&x->rng, 280u)); /* pace */
        }
        x->a[i] = (uint16_t)(x->a[i] + x->b[i]);  /* 3.3 s to 11 s a cycle */
        level = (uint8_t)(50u + scale8(sin8((uint8_t)(x->a[i] >> 8)), 205u));
        /* Ring position i % 25, colour (i % 25) % 5 = i % 5. */
        out[i] = rgb_scale(colours[i % 5u], level);
    }
}

/* ------------------------------------------------------------------------ */
/* 10. Gold shimmer: a soft gold glow with brighter glints travelling round. */
/* ------------------------------------------------------------------------ */
static void pat_gold_shimmer(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint16_t speed[3] = { 40u, 27u, 17u };     /* 1/256 LED */
    static const uint16_t start[3] = { 0u, 2100u, 4300u };
    const rgb_t gold = rgb(255u, 140u, 20u);
    const rgb_t pale = rgb(255u, 225u, 150u);
    uint8_t glint[RING_LEDS];
    uint32_t p;
    uint32_t i;
    uint32_t k;

    for (p = 0u; p < RING_LEDS; p++) {
        glint[p] = 0u;
        for (k = 0u; k < 3u; k++) {
            uint32_t g = (start[k] + x->frame * speed[k]) % COMET_CIRCLE;
            uint32_t pp = p * 256u;
            uint32_t d1 = (pp + COMET_CIRCLE - g) % COMET_CIRCLE;
            uint32_t d2 = COMET_CIRCLE - d1;
            uint32_t d = (d1 < d2) ? d1 : d2;
            if (d < 512u) {
                glint[p] = max8(glint[p], (uint8_t)((512u - d) >> 1));
            }
        }
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        uint8_t base;
        uint8_t g = glint[i % RING_LEDS];
        if (rng_below(&x->rng, 8u) == 0u) {
            x->c[i] = (uint8_t)rng_below(&x->rng, 40u);       /* twinkle */
        }
        x->a[i] = ease16(x->a[i], x->c[i], 3u);
        base = (uint8_t)(95u + (x->a[i] >> 8));
        out[i] = rgb_blend(rgb_scale(gold, base), pale, g);
    }
}

/* ------------------------------------------------------------------------ */
/* 11. Sleep: all LEDs off.                                                  */
/* ------------------------------------------------------------------------ */
static void pat_sleep(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    (void)x;
    fill_all(out, rgb(0u, 0u, 0u));
}

/* ------------------------------------------------------------------------ */
/* Table: the button steps through these in order and wraps.                 */
/* ------------------------------------------------------------------------ */
const pattern_def_t g_patterns[PATTERN_COUNT] = {
    { "Candlelight",         pat_candlelight   },
    { "Candy cane",          pat_candy_cane    },
    { "Starburst",           pat_starburst     },
    { "Holly and berries",   pat_holly         },
    { "Snowfall",            pat_snowfall      },
    { "Five-point carousel", pat_carousel      },
    { "Aurora",              pat_aurora        },
    { "Comet",               pat_comet         },
    { "Classic bulbs",       pat_classic_bulbs },
    { "Gold shimmer",        pat_gold_shimmer  },
    { "Sleep",               pat_sleep         },
};

void pattern_start(pattern_ctx_t *ctx, uint8_t index)
{
    uint32_t i;

    ctx->frame = 0u;
    ctx->rng = 0x9E3779B9u ^ ((uint32_t)(index + 1u) * 0x85EBCA6Bu);
    if (ctx->rng == 0u) {
        ctx->rng = 1u;
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        ctx->a[i] = 0u;
        ctx->b[i] = 0u;
        ctx->c[i] = 0u;
    }
}

void pattern_render(pattern_ctx_t *ctx, uint8_t index, rgb_t out[NUM_LEDS])
{
    if (index >= PATTERN_COUNT) {
        index = PATTERN_SLEEP;
    }
    g_patterns[index].render(ctx, out);
    ctx->frame++;
}
