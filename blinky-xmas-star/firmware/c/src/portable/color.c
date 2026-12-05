/*
 * color.c - colour helpers. Integer maths only.
 */
#include "color.h"

rgb_t rgb(uint8_t r, uint8_t g, uint8_t b)
{
    rgb_t c;
    c.r = r;
    c.g = g;
    c.b = b;
    return c;
}

uint8_t scale8(uint8_t a, uint8_t b)
{
    return (uint8_t)(((uint32_t)a * b + 127u) / 255u);
}

rgb_t rgb_scale(rgb_t c, uint8_t level)
{
    return rgb(scale8(c.r, level), scale8(c.g, level), scale8(c.b, level));
}

static uint8_t mix8(uint8_t a, uint8_t b, uint8_t t)
{
    uint32_t v = (uint32_t)a * (255u - t) + (uint32_t)b * t;
    return (uint8_t)((v + 127u) / 255u);
}

rgb_t rgb_blend(rgb_t a, rgb_t b, uint8_t t)
{
    return rgb(mix8(a.r, b.r, t), mix8(a.g, b.g, t), mix8(a.b, b.b, t));
}

static uint8_t add8(uint8_t a, uint8_t b)
{
    uint32_t v = (uint32_t)a + b;
    return (uint8_t)(v > 255u ? 255u : v);
}

rgb_t rgb_add(rgb_t a, rgb_t b)
{
    return rgb(add8(a.r, b.r), add8(a.g, b.g), add8(a.b, b.b));
}

/* Quarter sine: round(127 * sin(pi/2 * i/64)), i = 0..64. */
static const uint8_t k_quarter_sine[65] = {
      0u,   3u,   6u,   9u,  12u,  16u,  19u,  22u,  25u,  28u,  31u,  34u,  37u,
     40u,  43u,  46u,  49u,  51u,  54u,  57u,  60u,  63u,  65u,  68u,  71u,  73u,
     76u,  78u,  81u,  83u,  85u,  88u,  90u,  92u,  94u,  96u,  98u, 100u, 102u,
    104u, 106u, 107u, 109u, 111u, 112u, 113u, 115u, 116u, 117u, 118u, 120u, 121u,
    122u, 122u, 123u, 124u, 125u, 125u, 126u, 126u, 126u, 127u, 127u, 127u, 127u,
};

uint8_t sin8(uint8_t theta)
{
    uint8_t quadrant = (uint8_t)(theta >> 6);
    uint8_t idx = (uint8_t)(theta & 63u);
    uint8_t mag;

    if (quadrant & 1u) {
        idx = (uint8_t)(64u - idx);
    }
    mag = k_quarter_sine[idx];
    if (quadrant < 2u) {
        return (uint8_t)(127u + mag);
    }
    return (uint8_t)(127u - mag);
}

uint32_t rng_next(uint32_t *state)
{
    uint32_t x = *state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *state = x;
    return x;
}

uint32_t rng_below(uint32_t *state, uint32_t n)
{
    /* Multiply-shift keeps it free of a division on the M0+.
     * (65535 * 65536) still fits in 32 bits, so n may be up to 65536. */
    return ((rng_next(state) >> 16) * n) >> 16;
}
