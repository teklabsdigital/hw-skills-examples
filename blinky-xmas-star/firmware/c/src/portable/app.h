/*
 * app.h - the star's behaviour, independent of the hardware. The main
 * loop feeds it button edges and the millisecond time, asks it for frames
 * and asks it when to save the setting. Host-tested.
 */
#ifndef APP_H
#define APP_H

#include <stdbool.h>
#include <stdint.h>
#include "button.h"
#include "color.h"
#include "config.h"
#include "patterns.h"

/* The remembered setting: pattern index (0..10) and brightness level
 * (BRIGHT_LOW..BRIGHT_MAX). */
typedef struct {
    uint8_t pattern;
    uint8_t level;
} settings_t;

/* Pattern 1 at Max: the first-ever start, a blank or invalid store, and
 * the full reset. */
settings_t settings_default(void);

/* One-byte form stored in flash: bits 3..0 pattern, bits 5..4 level,
 * bits 7..6 zero. */
uint8_t settings_pack(settings_t s);
bool settings_unpack(uint8_t payload, settings_t *s);
bool settings_payload_ok(uint8_t payload);

typedef struct {
    settings_t    cur;
    settings_t    saved;            /* what the store holds              */
    uint32_t      last_change_ms;
    bool          force_save;       /* full reset: write at once         */
    bool          hold_from_sleep;  /* this hold started in sleep        */
    bool          sleep_frame_sent;
    bool          blink_active;
    uint32_t      blink_start_ms;
    button_t      btn;
    pattern_ctx_t ctx;
} app_t;

void app_init(app_t *a, settings_t loaded, uint32_t now);

/* A button edge at time t (pressed = true for the falling edge). */
void app_button_edge(app_t *a, bool pressed, uint32_t t);

/* Run hold timers up to `now`. Call before each frame. */
void app_update(app_t *a, uint32_t now);

/* Build the next frame. Returns false when nothing needs sending (sleep,
 * after its one all-zero frame). *level is the brightness to encode with. */
bool app_render(app_t *a, uint32_t now, rgb_t out[NUM_LEDS], uint8_t *level);

/* Is a save due? If so *s is what to store and *force says to write even
 * if equal (full reset). */
bool app_save_due(const app_t *a, uint32_t now, settings_t *s, bool *force);

/* Tell the app that `s` is now what the store holds (or that the attempt
 * is over, so it does not retry every frame). */
void app_saved(app_t *a, settings_t s);

/* True when the hardware may drop into its low-power idle until the next
 * button edge: sleep pattern shown, nothing to save, button up. */
bool app_can_idle(const app_t *a, uint32_t now);

#endif /* APP_H */
