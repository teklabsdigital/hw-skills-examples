/*
 * patterns.c - the light patterns. One function per pattern, each with a
 * one-line description. At 50 frames per second (config.h).
 *
 * Outline helpers: ring position p = 0..24 runs round the outline from the
 * neck. set_ring() sends p to front LED p and back LED 25+p, which turns
 * the same way for a viewer of either face (instructions.md, LED chain).
 * Tips are at p = 2, 7, 12, 17, 22.
 *
 * Colours are perceptual (0..255); the encoder's gamma makes anything
 * below about 40 look dark, so a pattern that should "go dark" reaches
 * down there, not just to half brightness.
 */
#include "patterns.h"

/* ------------------------------------------------------------------------ */
/* Helpers                                                                   */
/* ------------------------------------------------------------------------ */

#define COMET_CIRCLE (RING_LEDS * 256u)   /* outline length, 1/256 LED */

/* Height of ring position p on the star, 0 at the two bottom tips to 255 at
 * the top tip, from the front LED positions in hardware/blinky.kicad_pcb
 * (y of D813 43.99 mm to D803 and D823 145.31 mm). The star is mirror
 * symmetric and back ring p sits behind front ring 24 - p, so the same
 * table holds for the back face. */
static const uint8_t k_height[RING_LEDS] = {
     48u,  24u,   0u,  39u,  78u, 109u, 134u, 158u, 158u, 158u, 177u, 216u, 255u,
    216u, 177u, 158u, 158u, 158u, 134u, 109u,  78u,  39u,   0u,  24u,  48u,
};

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

/* Distance between two ring positions the short way round: 0..12. */
static uint32_t ring_dist(uint32_t a, uint32_t b)
{
    uint32_t d = (a > b) ? (a - b) : (b - a);
    return (d > RING_LEDS / 2u) ? (RING_LEDS - d) : d;
}

static uint8_t max8(uint8_t a, uint8_t b)
{
    return (a > b) ? a : b;
}

/* v * v / 255: keeps the peaks and pushes the middle down towards dark. */
static uint8_t sq8(uint8_t v)
{
    return scale8(v, v);
}

/* v - step, stopping at 0. */
static uint8_t fade8(uint8_t v, uint8_t step)
{
    return (v > step) ? (uint8_t)(v - step) : 0u;
}

static rgb_t tab_rgb(const uint8_t t[3])
{
    return rgb(t[0], t[1], t[2]);
}

/* Ease an 8.8 fixed-point value 1/2^shift of the way towards target
 * (truncating towards the current value; unsigned maths only). */
static uint16_t ease16(uint16_t cur, uint8_t target, uint32_t shift)
{
    uint32_t t = (uint32_t)target << 8;
    if (t >= cur) {
        return (uint16_t)(cur + ((t - cur) >> shift));
    }
    return (uint16_t)(cur - ((cur - t) >> shift));
}

/* Brightness at ring position p of a comet whose head is at h (1/256 LED)
 * moving towards higher positions, with a tail `tail` long behind it. */
static uint8_t comet_level(uint32_t h, uint32_t p, uint32_t tail)
{
    uint32_t pp = p * 256u;
    uint32_t behind = (h + COMET_CIRCLE - pp) % COMET_CIRCLE;
    uint32_t ahead = (pp + COMET_CIRCLE - h) % COMET_CIRCLE;
    uint8_t level = 0u;

    if (behind < tail) {
        uint32_t lin = 255u - behind * 255u / tail;
        level = (uint8_t)(lin * lin / 255u);
    }
    if (ahead > 0u && ahead < 256u) {
        level = max8(level, (uint8_t)(256u - ahead - 1u));   /* leading edge */
    }
    return level;
}

/* ------------------------------------------------------------------------ */
/* 1. Candlelight: warm white, each LED flickering on its own, with sudden   */
/*    draughts that nearly blow it out.                                      */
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
        if (rng_below(&x->rng, 10u) == 0u) {
            x->c[i] = (uint8_t)(110u + rng_below(&x->rng, 146u));
        }
        if (rng_below(&x->rng, 300u) == 0u) {
            x->c[i] = (uint8_t)(25u + rng_below(&x->rng, 26u));   /* a draught */
            x->a[i] = (uint16_t)(x->c[i] << 8);                 /* at once   */
        }
        x->a[i] = ease16(x->a[i], x->c[i], 3u);
        out[i] = rgb_scale(warm, (uint8_t)(x->a[i] >> 8));
    }
}

/* ------------------------------------------------------------------------ */
/* 2. Candy cane: red and white stripes rotating slowly round the outline,   */
/*    with a dark seam between them so the twist shows.                      */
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
        uint32_t edge;
        if (w < 0) {
            w = 0;
        } else if (w > 255) {
            w = 255;
        }
        edge = 3u * (((uint32_t)w < 128u) ? (uint32_t)w : 255u - (uint32_t)w);
        if (edge > 255u) {
            edge = 255u;
        }
        /* edge is 0 inside a stripe and 255 at the seam between two. */
        set_ring(out, p, rgb_scale(rgb_blend(red, white, (uint8_t)w),
                                   (uint8_t)(255u - scale8((uint8_t)edge, 240u))));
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
/* 4. Holly and berries: green leaves rustling from shade to bright, with    */
/*    red berries popping on at random and fading out.                       */
/* ------------------------------------------------------------------------ */
static void pat_holly(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t green = rgb(0u, 255u, 40u);
    const rgb_t red = rgb(255u, 0u, 8u);
    uint32_t i;

    if (rng_below(&x->rng, 8u) == 0u) {
        i = rng_below(&x->rng, NUM_LEDS);
        if (x->c[i] == 0u) {
            x->c[i] = 255u;                 /* pop on            */
            x->a[i] = 25u;                  /* hold for 0.5 s    */
        }
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        if (x->frame == 0u) {
            x->d[i] = (uint8_t)(90u + rng_below(&x->rng, 140u));
            x->b[i] = (uint16_t)(x->d[i] << 8);
        }
        if (rng_below(&x->rng, 24u) == 0u) {
            x->d[i] = (rng_below(&x->rng, 4u) == 0u)
                    ? (uint8_t)(10u + rng_below(&x->rng, 30u))     /* deep shade */
                    : (uint8_t)(90u + rng_below(&x->rng, 166u));
        }
        x->b[i] = ease16(x->b[i], x->d[i], 3u);
        if (x->a[i] > 0u) {
            x->a[i]--;
        } else if (x->c[i] > 0u) {
            x->c[i] = fade8(x->c[i], 4u);
        }
        out[i] = rgb_blend(rgb_scale(green, (uint8_t)(x->b[i] >> 8)), red, x->c[i]);
    }
}

/* ------------------------------------------------------------------------ */
/* 5. Snowfall: blue drifting between deep night and bright ice, with white  */
/*    flakes that flash on and melt back through blue.                       */
/* ------------------------------------------------------------------------ */
static void pat_snowfall(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t blue = rgb(0u, 55u, 255u);
    const rgb_t white = rgb(215u, 230u, 255u);
    uint32_t i;

    if (rng_below(&x->rng, 5u) == 0u) {
        i = rng_below(&x->rng, NUM_LEDS);
        if (x->c[i] == 0u) {
            x->b[i] = 1u;                   /* start rising */
        }
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        if (x->frame == 0u) {
            x->d[i] = (uint8_t)(40u + rng_below(&x->rng, 200u));
            x->a[i] = (uint16_t)(x->d[i] << 8);
        }
        if (rng_below(&x->rng, 60u) == 0u) {
            x->d[i] = (rng_below(&x->rng, 3u) == 0u)
                    ? (uint8_t)(8u + rng_below(&x->rng, 30u))      /* deep night */
                    : (uint8_t)(70u + rng_below(&x->rng, 186u));
        }
        x->a[i] = ease16(x->a[i], x->d[i], 4u);
        if (x->b[i] != 0u) {
            uint32_t v = (uint32_t)x->c[i] + 48u;
            if (v >= 255u) {
                v = 255u;
                x->b[i] = 0u;               /* now melt */
            }
            x->c[i] = (uint8_t)v;
        } else if (x->c[i] > 0u) {
            x->c[i] = fade8(x->c[i], 3u);
        }
        out[i] = rgb_blend(rgb_scale(blue, (uint8_t)(x->a[i] >> 8)), white, x->c[i]);
    }
}

/* ------------------------------------------------------------------------ */
/* 6. Five-point carousel: each point its own colour (red, green, gold,      */
/*    blue, white), the colours stepping round the points, dipping to dark   */
/*    at each step.                                                          */
/* ------------------------------------------------------------------------ */
#define CAROUSEL_STEP 50u       /* frames per step (1 s)        */
#define CAROUSEL_FADE 16u       /* out to dark and back in      */
static void pat_carousel(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t shape[3] = { 255u, 215u, 110u };  /* tip..valley */
    static const uint8_t colours[NUM_POINTS][3] = {
        { 255u,   0u,   0u },     /* red   */
        {   0u, 200u,  10u },     /* green */
        { 255u, 150u,   0u },     /* gold  */
        {   0u,  30u, 255u },     /* blue  */
        { 210u, 210u, 210u },     /* white */
    };
    const uint32_t half = CAROUSEL_FADE / 2u;
    uint32_t m = (x->frame / CAROUSEL_STEP) % NUM_POINTS;
    uint32_t f = x->frame % CAROUSEL_STEP;
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint32_t q = p / LEDS_PER_POINT;
        rgb_t c = tab_rgb(colours[(q + NUM_POINTS - m) % NUM_POINTS]);
        if (x->frame >= CAROUSEL_STEP && f < CAROUSEL_FADE) {
            if (f < half) {
                c = rgb_scale(tab_rgb(colours[(q + NUM_POINTS + 1u - m) % NUM_POINTS]),
                              (uint8_t)(255u - f * 255u / half));
            } else {
                c = rgb_scale(c, (uint8_t)((f - half) * 255u / half));
            }
        }
        set_ring(out, p, rgb_scale(c, shape[tip_distance(p)]));
    }
}

/* ------------------------------------------------------------------------ */
/* 7. Aurora: curtains of green, teal, deep blue and violet sweeping round   */
/*    the star, with dark sky between them.                                  */
/* ------------------------------------------------------------------------ */
static rgb_t aurora_palette(uint8_t u)
{
    static const uint8_t pal[4][3] = {
        {   0u, 255u,  60u },     /* green     */
        {   0u, 200u, 190u },     /* teal      */
        {  20u,  40u, 255u },     /* deep blue */
        { 160u,   0u, 255u },     /* violet    */
    };
    uint32_t v = (uint32_t)u * 4u;
    uint32_t seg = v >> 8;
    return rgb_blend(tab_rgb(pal[seg]), tab_rgb(pal[(seg + 1u) & 3u]), (uint8_t)(v & 255u));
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
        uint8_t swell = sin8((uint8_t)(p * 9u + 128u - (t >> 1)));
        uint8_t level = scale8(sq8(wave), (uint8_t)(110u + scale8(swell, 145u)));
        set_ring(out, p, rgb_scale(aurora_palette(hue), level));
    }
}

/* ------------------------------------------------------------------------ */
/* 8. Comet: a gold comet with a fading tail circling the outline; front     */
/*    and back move together for both viewers.                               */
/* ------------------------------------------------------------------------ */
#define COMET_SPEED  51u                  /* 1/256 LED per frame: 2.5 s lap */
#define COMET_TAIL   (9u * 256u)          /* tail length              */
static void pat_comet(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t head = rgb(255u, 210u, 90u);
    const rgb_t tail = rgb(255u, 60u, 0u);
    uint32_t h = (x->frame * COMET_SPEED) % COMET_CIRCLE;
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint8_t level = comet_level(h, p, COMET_TAIL);
        set_ring(out, p, rgb_scale(rgb_blend(tail, head, level), level));
    }
}

/* ------------------------------------------------------------------------ */
/* 9. Classic bulbs: red, green, blue, orange, white in a repeating order,   */
/*    each bulb fading right down and up again at its own pace.              */
/* ------------------------------------------------------------------------ */
static void pat_classic_bulbs(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t colours[5][3] = {
        { 255u,   0u,   0u },     /* red    */
        {   0u, 220u,   0u },     /* green  */
        {   0u,  40u, 255u },     /* blue   */
        { 255u,  90u,   0u },     /* orange */
        { 220u, 200u, 160u },     /* warm white, like an old bulb */
    };
    uint32_t i;

    for (i = 0u; i < NUM_LEDS; i++) {
        uint8_t level;
        if (x->frame == 0u) {
            x->a[i] = (uint16_t)rng_below(&x->rng, 65536u);      /* phase */
            x->b[i] = (uint16_t)(120u + rng_below(&x->rng, 280u)); /* pace */
        }
        x->a[i] = (uint16_t)(x->a[i] + x->b[i]);  /* 3.3 s to 11 s a cycle */
        level = (uint8_t)(8u + scale8(sq8(sin8((uint8_t)(x->a[i] >> 8))), 247u));
        /* Ring position i % 25, colour (i % 25) % 5 = i % 5. */
        out[i] = rgb_scale(tab_rgb(colours[i % 5u]), level);
    }
}

/* ------------------------------------------------------------------------ */
/* 10. Gold shimmer: gold flickering deep, from nearly dark to bright, with  */
/*     pale glints travelling round.                                         */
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
        if (x->frame == 0u) {
            x->d[i] = (uint8_t)rng_below(&x->rng, 256u);
            x->a[i] = (uint16_t)(x->d[i] << 8);
        }
        if (rng_below(&x->rng, 6u) == 0u) {
            x->d[i] = (rng_below(&x->rng, 4u) == 0u)
                    ? (uint8_t)rng_below(&x->rng, 30u)              /* nearly out */
                    : (uint8_t)(60u + rng_below(&x->rng, 196u));
        }
        x->a[i] = ease16(x->a[i], x->d[i], 2u);
        out[i] = rgb_blend(rgb_scale(gold, (uint8_t)(x->a[i] >> 8)), pale,
                           glint[i % RING_LEDS]);
    }
}

/* ------------------------------------------------------------------------ */
/* 11. Fireworks: rockets climb the outline from the neck to a tip and burst */
/*     in colour, crackling as they fade.                                    */
/* ------------------------------------------------------------------------ */
#define FW_COLOURS 7u           /* burst colours; entry 7 is the trail */
static const uint8_t k_fw_pal[FW_COLOURS + 1u][3] = {
    { 255u,  20u,   0u },       /* red    */
    {   0u, 255u,  50u },       /* green  */
    { 255u, 170u,   0u },       /* gold   */
    {  30u,  70u, 255u },       /* blue   */
    { 190u,   0u, 255u },       /* violet */
    { 255u,  50u, 150u },       /* pink   */
    { 255u, 255u, 255u },       /* white  */
    { 255u, 140u,  40u },       /* rocket trail */
};

static void pat_fireworks(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    /* v[0] frames to the next launch; v[1] rocket frames + 1 (0 = none);
     * v[2] target tip; v[3] colour; v[4] 1 = climbing from the neck's
     * LED 25 side, 0 = from the LED 1 side; v[5] burst age + 1 (0 = none).
     * Per ring position: a energy (8.8), b white flash, c palette entry. */
    const rgb_t white = rgb(255u, 255u, 255u);
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        x->a[p] = (uint16_t)(x->a[p] - x->a[p] / 14u);
        x->b[p] = (x->b[p] > 35u) ? (uint16_t)(x->b[p] - 35u) : 0u;
    }
    if (x->v[1] == 0u) {
        if (x->v[0] > 0u) {
            x->v[0]--;
        } else {
            uint32_t tip = rng_below(&x->rng, NUM_POINTS) * LEDS_PER_POINT + TIP_OFFSET;
            x->v[2] = (uint16_t)tip;
            x->v[3] = (uint16_t)rng_below(&x->rng, FW_COLOURS);
            x->v[4] = (tip > 12u || (tip == 12u && rng_below(&x->rng, 2u) == 0u)) ? 1u : 0u;
            x->v[1] = 1u;
        }
    }
    if (x->v[1] != 0u) {
        uint32_t tip = x->v[2];
        uint32_t dist = (x->v[4] != 0u) ? (RING_LEDS - 1u - tip) : tip;
        uint32_t n = (x->v[1] - 1u) / 2u;          /* one LED every 2 frames */
        if (n < dist) {
            uint32_t pos = (x->v[4] != 0u) ? (RING_LEDS - 1u - n) : n;
            if (x->a[pos] < 0xB400u) {
                x->a[pos] = 0xB400u;
                x->b[pos] = 120u;
                x->c[pos] = FW_COLOURS;
            }
            x->v[1]++;
        } else {
            x->v[1] = 0u;
            x->v[5] = 1u;                           /* burst */
            x->v[0] = (uint16_t)(25u + rng_below(&x->rng, 45u));
        }
    }
    if (x->v[5] != 0u) {
        uint32_t age = x->v[5] - 1u;
        if ((age & 1u) == 0u) {
            uint32_t r = age / 2u;                  /* spreads 0..5 LEDs */
            uint16_t e = (uint16_t)((255u - 34u * r) << 8);
            uint32_t side[2];
            uint32_t k;
            side[0] = (x->v[2] + r) % RING_LEDS;
            side[1] = (x->v[2] + RING_LEDS - r) % RING_LEDS;
            for (k = 0u; k < 2u; k++) {
                if (x->a[side[k]] <= e) {
                    x->a[side[k]] = e;
                    x->b[side[k]] = (uint16_t)(255u - 30u * r);
                    x->c[side[k]] = (uint8_t)x->v[3];
                }
            }
        }
        x->v[5] = (age >= 10u) ? 0u : (uint16_t)(x->v[5] + 1u);
    }
    for (p = 0u; p < RING_LEDS; p++) {
        uint8_t level = (uint8_t)(x->a[p] >> 8);
        if (level > 0u && level < 170u && rng_below(&x->rng, 3u) == 0u) {
            level = (uint8_t)(level / 4u);          /* crackle */
        }
        set_ring(out, p, rgb_scale(rgb_blend(tab_rgb(k_fw_pal[x->c[p]]), white,
                                             (uint8_t)x->b[p]), level));
    }
}

/* ------------------------------------------------------------------------ */
/* 12. Starry night: a deep night sky with stars slowly twinkling up and     */
/*     away, and a shooting star across the top every 9 s.                   */
/* ------------------------------------------------------------------------ */
static void pat_starry_night(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t stars[3][3] = {
        { 255u, 255u, 255u },     /* white     */
        { 170u, 205u, 255u },     /* ice blue  */
        { 255u, 205u, 130u },     /* pale gold */
    };
    const rgb_t sky = rgb(0u, 10u, 45u);
    uint32_t shoot = x->frame % 450u;
    uint32_t i;

    /* Per LED: b 0 idle, 1 rising, 2 fading; c twinkle; a speed; d colour. */
    if (rng_below(&x->rng, 7u) == 0u) {
        i = rng_below(&x->rng, NUM_LEDS);
        if (x->b[i] == 0u) {
            uint32_t r = rng_below(&x->rng, 6u);
            x->b[i] = 1u;
            x->a[i] = (uint16_t)(3u + rng_below(&x->rng, 9u));
            x->d[i] = (uint8_t)((r < 3u) ? 0u : (r < 5u) ? 1u : 2u);
        }
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        if (x->b[i] == 1u) {
            uint32_t v = (uint32_t)x->c[i] + x->a[i];
            if (v >= 255u) {
                v = 255u;
                x->b[i] = 2u;
            }
            x->c[i] = (uint8_t)v;
        } else if (x->b[i] == 2u) {
            x->c[i] = fade8(x->c[i], (uint8_t)((x->a[i] + 1u) / 2u));
            if (x->c[i] == 0u) {
                x->b[i] = 0u;
            }
        }
        out[i] = rgb_blend(sky, tab_rgb(stars[x->d[i]]), sq8(x->c[i]));
    }
    if (shoot < 48u) {
        /* Head in quarter-LED steps from the left tip (7) to the right (17). */
        uint32_t head = 28u + shoot;
        uint32_t p;
        for (p = 7u; p <= 17u; p++) {
            uint32_t pq = p * 4u;
            if (head >= pq && head - pq < 12u) {
                uint8_t lv = (uint8_t)(255u - (head - pq) * 21u);
                rgb_t s = rgb(lv, lv, lv);
                out[p] = rgb_add(out[p], s);
                out[RING_LEDS + p] = rgb_add(out[RING_LEDS + p], s);
            }
        }
    }
}

/* ------------------------------------------------------------------------ */
/* 13. Marquee lights: red, green and gold theatre bulbs chasing round, one  */
/*     in three lit, changing direction every 8 s.                           */
/* ------------------------------------------------------------------------ */
#define MARQUEE_STEP 8u         /* frames per step (160 ms) */
static void pat_marquee(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t bulbs[3][3] = {
        { 255u,   0u,   0u },     /* red   */
        {   0u, 255u,  40u },     /* green */
        { 255u, 170u,   0u },     /* gold  */
    };
    uint32_t s = x->frame / MARQUEE_STEP;
    uint32_t k = (((x->frame / 400u) & 1u) != 0u) ? (s % 3u) : (2u - s % 3u);
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint32_t m = p + k;
        if (m % 3u == 0u) {
            x->c[p] = 255u;
            x->d[p] = (uint8_t)((m / 3u) % 3u);    /* the colour moves with the bulb */
        } else {
            x->c[p] = (uint8_t)(x->c[p] / 3u);     /* quick afterglow */
        }
        set_ring(out, p, rgb_scale(tab_rgb(bulbs[x->d[p]]), x->c[p]));
    }
}

/* ------------------------------------------------------------------------ */
/* 14. Yule log: firelight, glowing embers at the bottom of the star and     */
/*     flames licking up, with flare-ups.                                    */
/* ------------------------------------------------------------------------ */
static rgb_t heat_colour(uint8_t t)
{
    if (t < 96u) {
        return rgb((uint8_t)((uint32_t)t * 255u / 96u), 0u, 0u);            /* embers */
    }
    if (t < 192u) {
        return rgb(255u, (uint8_t)(((uint32_t)t - 96u) * 150u / 96u), 0u);  /* flame  */
    }
    return rgb(255u, (uint8_t)(150u + ((uint32_t)t - 192u) * 90u / 64u),
               (uint8_t)(((uint32_t)t - 192u) * 120u / 64u));             /* white heat */
}

static void pat_yule_log(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    uint32_t i;

    for (i = 0u; i < NUM_LEDS; i++) {
        /* Hotter low down: up to 255 at the bottom tips, 64 at the top. */
        uint32_t top = 255u - ((uint32_t)k_height[i % RING_LEDS] * 3u) / 4u;
        if (x->frame == 0u) {
            x->d[i] = (uint8_t)rng_below(&x->rng, top + 1u);
            x->a[i] = (uint16_t)(x->d[i] << 8);
        }
        if (rng_below(&x->rng, 5u) == 0u) {
            x->d[i] = (uint8_t)rng_below(&x->rng, top + 1u);
            if (rng_below(&x->rng, 40u) == 0u) {
                x->d[i] = 255u;                     /* a flare-up */
            }
        }
        x->a[i] = ease16(x->a[i], x->d[i], 2u);
        out[i] = heat_colour((uint8_t)(x->a[i] >> 8));
    }
}

/* ------------------------------------------------------------------------ */
/* 15. Rainbow ribbon: a rainbow turning round the outline, with bands of    */
/*     light and shade running the other way.                                */
/* ------------------------------------------------------------------------ */
static rgb_t wheel(uint8_t h)
{
    uint32_t v = (uint32_t)h * 3u;
    uint8_t f = (uint8_t)(v & 255u);
    switch (v >> 8) {
    case 0u:
        return rgb((uint8_t)(255u - f), f, 0u);
    case 1u:
        return rgb(0u, (uint8_t)(255u - f), f);
    default:
        return rgb(f, 0u, (uint8_t)(255u - f));
    }
}

static void pat_rainbow(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint8_t hue = (uint8_t)((p * 2621u + x->frame * 512u) >> 8);   /* 1 turn in 2.6 s */
        uint8_t band = sin8((uint8_t)(p * 20u + x->frame * 3u));
        set_ring(out, p, rgb_scale(wheel(hue), (uint8_t)(30u + scale8(sq8(band), 225u))));
    }
}

/* ------------------------------------------------------------------------ */
/* 16. Tinsel: a low warm glow full of sharp silver, gold and ice glints.    */
/* ------------------------------------------------------------------------ */
static void pat_tinsel(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t glints[3][3] = {
        { 255u, 255u, 255u },     /* silver */
        { 255u, 190u,  80u },     /* gold   */
        { 190u, 220u, 255u },     /* ice    */
    };
    const rgb_t base = rgb(255u, 200u, 120u);
    uint32_t n;
    uint32_t i;

    for (n = 0u; n < 2u; n++) {
        if (rng_below(&x->rng, 2u) == 0u) {
            i = rng_below(&x->rng, NUM_LEDS);
            x->c[i] = 255u;
            x->d[i] = (uint8_t)rng_below(&x->rng, 3u);
        }
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        uint8_t wave = sin8((uint8_t)((i % RING_LEDS) * 10u + x->frame * 3u));
        uint8_t glow = (uint8_t)(15u + scale8(sq8(wave), 70u));
        out[i] = rgb_blend(rgb_scale(base, glow), tab_rgb(glints[x->d[i]]), x->c[i]);
        if (x->c[i] > 0u) {
            x->c[i] = (uint8_t)(x->c[i] - x->c[i] / 5u - 1u);     /* sharp decay */
        }
    }
}

/* ------------------------------------------------------------------------ */
/* 17. Breathing star: the whole star breathes in from dark to bright and    */
/*     out again, tips first, a new colour each breath.                      */
/* ------------------------------------------------------------------------ */
#define BREATH 200u             /* frames per breath (4 s) */
static void pat_breathing(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t colours[5][3] = {
        { 255u,   0u,   0u },     /* red      */
        {   0u, 255u,  40u },     /* green    */
        { 255u, 160u,   0u },     /* gold     */
        {  80u, 160u, 255u },     /* ice blue */
        { 255u, 230u, 200u },     /* white    */
    };
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint32_t t = x->frame + 5u * BREATH - tip_distance(p) * 10u;
        uint32_t f = t % BREATH;
        uint8_t s = sin8((uint8_t)(f * 256u / BREATH + 192u));   /* 0 at the start */
        set_ring(out, p, rgb_scale(tab_rgb(colours[(t / BREATH) % 5u]), sq8(s)));
    }
}

/* ------------------------------------------------------------------------ */
/* 18. Snow globe: a dark winter night with a band of snowflakes drifting    */
/*     down the star, again and again.                                       */
/* ------------------------------------------------------------------------ */
static void pat_snow_globe(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t night = rgb(5u, 12u, 45u);
    const rgb_t snow = rgb(235u, 240u, 255u);
    /* Band height from 300 (above the top) down to -37 (below the bottom),
     * once every 6.8 s. */
    int32_t band = 300 - (int32_t)((x->frame * 3u) % 340u);
    uint32_t i;

    for (i = 0u; i < NUM_LEDS; i++) {
        int32_t d = (int32_t)k_height[i % RING_LEDS] - band;
        if (d > -30 && d < 30 && x->c[i] == 0u && rng_below(&x->rng, 6u) == 0u) {
            x->c[i] = 255u;                         /* a flake lands */
        }
        out[i] = rgb_blend(night, snow, x->c[i]);
        x->c[i] = fade8(x->c[i], 5u);
    }
}

/* ------------------------------------------------------------------------ */
/* 19. Sugar plum: plum, pink and violet waves with deep troughs, sprinkled  */
/*     with fairy dust.                                                      */
/* ------------------------------------------------------------------------ */
static rgb_t plum_palette(uint8_t u)
{
    static const uint8_t pal[4][3] = {
        {  90u,   0u, 160u },     /* plum        */
        { 255u,  40u, 160u },     /* pink        */
        { 200u,   0u, 255u },     /* violet      */
        { 255u, 140u, 220u },     /* candy pink  */
    };
    uint32_t v = (uint32_t)u * 4u;
    uint32_t seg = v >> 8;
    return rgb_blend(tab_rgb(pal[seg]), tab_rgb(pal[(seg + 1u) & 3u]), (uint8_t)(v & 255u));
}

static void pat_sugar_plum(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t dust = rgb(255u, 220u, 255u);
    uint32_t t = x->frame;
    uint32_t i;

    if (rng_below(&x->rng, 3u) == 0u) {
        x->c[rng_below(&x->rng, NUM_LEDS)] = 255u;  /* fairy dust */
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        uint32_t p = i % RING_LEDS;
        uint8_t hue = (uint8_t)(sin8((uint8_t)(p * 13u + t)) + (t >> 2));
        uint8_t w = sin8((uint8_t)(p * 23u + 2000u - ((t * 3u) >> 1)));
        uint8_t level = (uint8_t)(12u + scale8(sq8(w), 243u));
        out[i] = rgb_blend(rgb_scale(plum_palette(hue), level), dust, x->c[i]);
        x->c[i] = fade8(x->c[i], 12u);
    }
}

/* ------------------------------------------------------------------------ */
/* 20. Jingle bells: the star flashes the tune's rhythm, a point per note in */
/*     the note's colour, the whole star on the long notes.                  */
/* ------------------------------------------------------------------------ */
#define JINGLE_UNIT  10u        /* frames per half beat (150 beats a minute) */
#define JINGLE_NOTES 12u
/* "Jingle bells, jingle bells, jingle all the way": note (0 rest, 1 C,
 * 2 D, 3 E, 4 G) and length in half beats; 40 half beats in all (8 s). */
static const uint8_t k_jingle[JINGLE_NOTES][2] = {
    { 3u, 2u }, { 3u, 2u }, { 3u, 4u },
    { 3u, 2u }, { 3u, 2u }, { 3u, 4u },
    { 3u, 2u }, { 4u, 2u }, { 1u, 3u }, { 2u, 1u }, { 3u, 8u },
    { 0u, 8u },
};
static const uint8_t k_jingle_col[5][3] = {
    {   0u,   0u,   0u },     /* rest      */
    { 255u, 160u,   0u },     /* C: gold   */
    {   0u, 255u,  40u },     /* D: green  */
    { 255u,   0u,   0u },     /* E: red    */
    { 120u, 170u, 255u },     /* G: ice    */
};

static void pat_jingle_bells(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    static const uint8_t shape[3] = { 255u, 200u, 140u };   /* tip..valley */
    uint32_t t = x->frame % (40u * JINGLE_UNIT);
    uint32_t n = 0u;
    uint32_t start = 0u;
    uint32_t len;
    uint32_t lin;
    uint32_t p;
    rgb_t col;

    while (n + 1u < JINGLE_NOTES && t >= start + k_jingle[n][1] * JINGLE_UNIT) {
        start += k_jingle[n][1] * JINGLE_UNIT;
        n++;
    }
    len = k_jingle[n][1] * JINGLE_UNIT;
    lin = 255u - (t - start) * 255u / len;            /* each note rings and dies */
    col = rgb_scale(tab_rgb(k_jingle_col[k_jingle[n][0]]), sq8((uint8_t)lin));
    for (p = 0u; p < RING_LEDS; p++) {
        uint32_t lit = (len >= 4u * JINGLE_UNIT) || (p / LEDS_PER_POINT == n % NUM_POINTS);
        set_ring(out, p, lit ? rgb_scale(col, shape[tip_distance(p)]) : rgb(0u, 0u, 0u));
    }
}

/* ------------------------------------------------------------------------ */
/* 21. Star of Bethlehem: the top tip blazes white-gold and waves of light   */
/*     roll down from it to the neck.                                        */
/* ------------------------------------------------------------------------ */
static void pat_bethlehem(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t pale = rgb(255u, 240u, 200u);
    const rgb_t gold = rgb(255u, 140u, 10u);
    const uint32_t top = 2u * LEDS_PER_POINT + TIP_OFFSET;
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint32_t d = ring_dist(p, top);                    /* 0..12 */
        uint8_t w = sin8((uint8_t)(d * 24u + 4000u - x->frame * 4u));
        uint8_t level = scale8(sq8(w), (uint8_t)(255u - d * 6u));
        if (d == 0u) {
            level = (uint8_t)(205u + rng_below(&x->rng, 51u));   /* the star */
        }
        set_ring(out, p, rgb_scale(rgb_blend(pale, gold, (uint8_t)(d * 21u)), level));
    }
}

/* ------------------------------------------------------------------------ */
/* 22. Twin comets: a red comet and a green one circling opposite ways,      */
/*     flaring gold where they pass.                                         */
/* ------------------------------------------------------------------------ */
#define TWIN_TAIL (6u * 256u)
static void pat_twin_comets(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    const rgb_t red = rgb(255u, 0u, 0u);
    const rgb_t green = rgb(0u, 255u, 0u);
    uint32_t hr = (x->frame * 85u) % COMET_CIRCLE;                 /* 1 LED / 3 frames */
    uint32_t hg = (x->frame * 64u + 12u * 256u) % COMET_CIRCLE;    /* the other way    */
    uint32_t p;

    for (p = 0u; p < RING_LEDS; p++) {
        uint8_t lr = comet_level(hr, p, TWIN_TAIL);
        uint8_t lg = comet_level(hg, RING_LEDS - 1u - p, TWIN_TAIL);
        set_ring(out, p, rgb_add(rgb_scale(red, lr), rgb_scale(green, lg)));
    }
}

/* ------------------------------------------------------------------------ */
/* 23. Sleep: all LEDs off.                                                  */
/* ------------------------------------------------------------------------ */
static void pat_sleep(pattern_ctx_t *x, rgb_t out[NUM_LEDS])
{
    (void)x;
    fill_all(out, rgb(0u, 0u, 0u));
}

/* ------------------------------------------------------------------------ */
/* Table: the button steps through these in order and wraps. The first ten   */
/* keep their numbers from the first firmware, so a remembered setting still  */
/* means the same pattern; sleep stays last.                                  */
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
    { "Fireworks",           pat_fireworks     },
    { "Starry night",        pat_starry_night  },
    { "Marquee lights",      pat_marquee       },
    { "Yule log",            pat_yule_log      },
    { "Rainbow ribbon",      pat_rainbow       },
    { "Tinsel",              pat_tinsel        },
    { "Breathing star",      pat_breathing     },
    { "Snow globe",          pat_snow_globe    },
    { "Sugar plum",          pat_sugar_plum    },
    { "Jingle bells",        pat_jingle_bells  },
    { "Star of Bethlehem",   pat_bethlehem     },
    { "Twin comets",         pat_twin_comets   },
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
        ctx->d[i] = 0u;
    }
    for (i = 0u; i < sizeof ctx->v / sizeof ctx->v[0]; i++) {
        ctx->v[i] = 0u;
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
