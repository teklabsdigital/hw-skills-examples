/*
 * button.c - press/hold timing. Times are uint32_t milliseconds; the
 * subtraction (now - t_down) is wrap-safe.
 */
#include "button.h"
#include "config.h"

/* Time held so far; a stamp a tick before the press counts as 0, not as
 * a huge unsigned value. */
static uint32_t held_ms(const button_t *b, uint32_t t)
{
    uint32_t held = t - b->t_down;
    return ((int32_t)held < 0) ? 0u : held;
}

static btn_event_t make_event(btn_kind_t kind, uint8_t step)
{
    btn_event_t e;
    e.kind = kind;
    e.step = step;
    return e;
}

void button_init(button_t *b)
{
    b->down = false;
    b->reset_fired = false;
    b->steps = 0u;
    b->t_down = 0u;
}

void button_press(button_t *b, uint32_t t)
{
    b->down = true;
    b->reset_fired = false;
    b->steps = 0u;
    b->t_down = t;
}

btn_event_t button_release(button_t *b, uint32_t t)
{
    uint32_t held;

    if (!b->down) {
        return make_event(BTN_NONE, 0u);
    }
    b->down = false;
    held = held_ms(b, t);
    if (!b->reset_fired && b->steps == 0u && held < HOLD_STEP_MS) {
        return make_event(BTN_TAP, 0u);
    }
    return make_event(BTN_NONE, 0u);
}

btn_event_t button_poll(button_t *b, uint32_t now)
{
    uint32_t held;
    uint32_t next;

    if (!b->down || b->reset_fired) {
        return make_event(BTN_NONE, 0u);
    }
    held = held_ms(b, now);
    if (held >= HOLD_RESET_MS) {
        b->reset_fired = true;
        return make_event(BTN_RESET, 0u);
    }
    next = (uint32_t)b->steps + 1u;
    if (held >= next * HOLD_STEP_MS) {
        b->steps = (uint8_t)next;
        return make_event(BTN_STEP, (uint8_t)next);
    }
    return make_event(BTN_NONE, 0u);
}
