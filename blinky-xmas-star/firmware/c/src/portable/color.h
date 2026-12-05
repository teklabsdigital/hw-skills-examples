/*
 * color.h - colour type and small integer helpers for the patterns.
 * Plain C11, integer maths only (no floating point on the Cortex-M0+).
 *
 * Colour values in rgb_t are PERCEPTUAL levels 0..255 (0 = off, 255 = the
 * brightest the current brightness level allows). Gamma, the brightness
 * level and the 25 percent cap are applied later, only in the frame
 * encoder (led_encode.c), which is the single choke point.
 */
#ifndef COLOR_H
#define COLOR_H

#include <stdint.h>

typedef struct {
    uint8_t r;
    uint8_t g;
    uint8_t b;
} rgb_t;

/* Build a colour. */
rgb_t rgb(uint8_t r, uint8_t g, uint8_t b);

/* a * b / 255, rounded: scale a level by a 0..255 factor. */
uint8_t scale8(uint8_t a, uint8_t b);

/* Scale every channel of c by level (0..255). */
rgb_t rgb_scale(rgb_t c, uint8_t level);

/* Blend from a (t = 0) to b (t = 255). */
rgb_t rgb_blend(rgb_t a, rgb_t b, uint8_t t);

/* Per-channel saturating add. */
rgb_t rgb_add(rgb_t a, rgb_t b);

/* Sine on a 256-step circle, output 0..254 centred on 127 (sin8(0) = 127,
 * sin8(64) = 254, sin8(192) = 0). */
uint8_t sin8(uint8_t theta);

/* Deterministic xorshift32 generator; state must never be 0. */
uint32_t rng_next(uint32_t *state);

/* Uniform-ish value in 0..n-1 (1 <= n <= 65536). */
uint32_t rng_below(uint32_t *state, uint32_t n);

#endif /* COLOR_H */
