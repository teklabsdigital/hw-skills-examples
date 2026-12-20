/*
 * patterns.h - the 23 light patterns (22 Christmas patterns + sleep).
 * Plain C11, integer maths, no hardware access.
 *
 * To replace a pattern: write a new function with the pattern_fn_t
 * signature in patterns.c and put it in the table g_patterns[] in place of
 * the old one. A pattern writes PERCEPTUAL colours (0..255) for all 50
 * LEDs every frame; it never needs to worry about brightness or the cap,
 * which the frame encoder applies.
 */
#ifndef PATTERNS_H
#define PATTERNS_H

#include <stdint.h>
#include "color.h"
#include "config.h"

/* Per-pattern working state. Zeroed and re-seeded each time a pattern
 * starts, so every run of a pattern is identical (deterministic). */
typedef struct {
    uint32_t frame;          /* frames since this pattern started         */
    uint32_t rng;            /* xorshift32 state, fixed seed per pattern  */
    uint16_t a[NUM_LEDS];    /* free per-LED state for the pattern        */
    uint16_t b[NUM_LEDS];
    uint8_t  c[NUM_LEDS];
    uint8_t  d[NUM_LEDS];
    uint16_t v[8];           /* free whole-pattern state                  */
} pattern_ctx_t;

typedef void (*pattern_fn_t)(pattern_ctx_t *ctx, rgb_t out[NUM_LEDS]);

typedef struct {
    const char  *name;
    pattern_fn_t render;
} pattern_def_t;

extern const pattern_def_t g_patterns[PATTERN_COUNT];

/* Reset the context for pattern `index` (fixed seed). */
void pattern_start(pattern_ctx_t *ctx, uint8_t index);

/* Render the next frame of pattern `index`, then advance the frame count. */
void pattern_render(pattern_ctx_t *ctx, uint8_t index, rgb_t out[NUM_LEDS]);

#endif /* PATTERNS_H */
