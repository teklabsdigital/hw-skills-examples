/*
 * button.h - press/hold timing for the single pattern button. Plain C11,
 * no hardware access: the hardware layer feeds it edges with millisecond
 * time stamps, and the main loop polls it while the button is held.
 *
 * BTN (PA0) is active low and debounced in hardware: it falls 23.6 to
 * 29.4 ms after the contact closes and rises 47.2 to 58.9 ms after it
 * opens; bounce never reaches the pin (instructions.md, User controls).
 * Those delays are far shorter than the 1 s and 20 s windows used here,
 * so there is no software debounce.
 *
 * Behaviour:
 *   - release before HOLD_STEP_MS (1 s)       -> BTN_TAP (acts on release)
 *   - held: at 1 s, 2 s, ... 19 s             -> BTN_STEP (step = 1..19)
 *   - held: at HOLD_RESET_MS (20 s)           -> BTN_RESET, once
 *   - release after a step or a reset         -> nothing
 */
#ifndef BUTTON_H
#define BUTTON_H

#include <stdbool.h>
#include <stdint.h>

typedef enum {
    BTN_NONE = 0,
    BTN_TAP,
    BTN_STEP,
    BTN_RESET
} btn_kind_t;

typedef struct {
    btn_kind_t kind;
    uint8_t    step;      /* for BTN_STEP: 1 at the 1 s mark, 2 at 2 s, ... */
} btn_event_t;

typedef struct {
    bool     down;
    bool     reset_fired;
    uint8_t  steps;       /* steps already reported for this hold */
    uint32_t t_down;      /* time of the press, ms */
} button_t;

void button_init(button_t *b);

/* Falling edge (press) at time t. */
void button_press(button_t *b, uint32_t t);

/* Rising edge (release) at time t. Call button_poll() up to t first, so
 * every step due before the release has been reported. Returns BTN_TAP or
 * BTN_NONE. A release with no press seen (e.g. held across a reset) is
 * ignored. */
btn_event_t button_release(button_t *b, uint32_t t);

/* While held: return the next due BTN_STEP / BTN_RESET at time `now`, or
 * BTN_NONE. Call until it returns BTN_NONE. */
btn_event_t button_poll(button_t *b, uint32_t now);

#endif /* BUTTON_H */
