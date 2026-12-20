/*
 * app.c - the star's behaviour: patterns, brightness, button, reset
 * confirmation and the 5 s save rule.
 */
#include "app.h"
#include "led_encode.h"

settings_t settings_default(void)
{
    settings_t s;
    s.pattern = 0u;
    s.level = BRIGHT_MAX;
    return s;
}

/* Payload byte: bits 0-3 pattern bits 0-3, bits 4-5 level, bit 6 pattern
 * bit 4, bit 7 always 0. The first firmware stored patterns 0..10 with bit 6
 * at 0, so its records read back unchanged. */
static uint8_t payload_pattern(uint8_t payload)
{
    return (uint8_t)((payload & 0x0Fu) | ((payload >> 2) & 0x10u));
}

uint8_t settings_pack(settings_t s)
{
    return (uint8_t)((s.pattern & 0x0Fu) | ((s.pattern & 0x10u) << 2) |
                     ((s.level & 0x03u) << 4));
}

bool settings_payload_ok(uint8_t payload)
{
    return payload_pattern(payload) < PATTERN_COUNT && (payload & 0x80u) == 0u;
}

bool settings_unpack(uint8_t payload, settings_t *s)
{
    if (!settings_payload_ok(payload)) {
        return false;
    }
    s->pattern = payload_pattern(payload);
    s->level = (uint8_t)((payload >> 4) & 0x03u);
    return true;
}

static bool settings_equal(settings_t a, settings_t b)
{
    return a.pattern == b.pattern && a.level == b.level;
}

static void set_pattern(app_t *a, uint8_t pattern)
{
    a->cur.pattern = pattern;
    pattern_start(&a->ctx, pattern);
    a->sleep_frame_sent = false;
}

void app_init(app_t *a, settings_t loaded, uint32_t now)
{
    if (loaded.pattern >= PATTERN_COUNT || loaded.level >= BRIGHT_COUNT) {
        loaded = settings_default();
    }
    a->cur = loaded;
    a->saved = loaded;
    a->last_change_ms = now;
    a->force_save = false;
    a->hold_from_sleep = false;
    a->blink_active = false;
    a->blink_start_ms = 0u;
    button_init(&a->btn);
    set_pattern(a, loaded.pattern);
}

static void handle_event(app_t *a, btn_event_t e, uint32_t t)
{
    switch (e.kind) {
    case BTN_TAP:
        set_pattern(a, (uint8_t)((a->cur.pattern + 1u) % PATTERN_COUNT));
        a->last_change_ms = t;
        break;

    case BTN_STEP:
        if (a->hold_from_sleep && e.step == 1u) {
            /* From sleep the first second wakes to pattern 1 at the
             * stored level; later steps change the level as usual. */
            set_pattern(a, 0u);
        } else {
            a->cur.level = (uint8_t)((a->cur.level + 1u) % BRIGHT_COUNT);
        }
        a->last_change_ms = t;
        break;

    case BTN_RESET:
        /* Pattern 1 at Max, written at once; any steps of this hold are
         * discarded by the reset. Confirm with three slow white blinks. */
        a->cur = settings_default();
        set_pattern(a, 0u);
        a->force_save = true;
        a->last_change_ms = t;
        a->blink_active = true;
        a->blink_start_ms = t;
        break;

    case BTN_NONE:
    default:
        break;
    }
}

void app_update(app_t *a, uint32_t now)
{
    btn_event_t e;

    for (;;) {
        e = button_poll(&a->btn, now);
        if (e.kind == BTN_NONE) {
            break;
        }
        /* Stamp the event at its own mark, not at the (later) poll time. */
        if (e.kind == BTN_RESET) {
            handle_event(a, e, a->btn.t_down + HOLD_RESET_MS);
        } else {
            handle_event(a, e, a->btn.t_down + (uint32_t)e.step * HOLD_STEP_MS);
        }
    }
    if (a->blink_active &&
        (uint32_t)(now - a->blink_start_ms) >= BLINK_COUNT * BLINK_PERIOD_MS) {
        a->blink_active = false;
    }
}

void app_button_edge(app_t *a, bool pressed, uint32_t t)
{
    app_update(a, t);   /* report any hold step due before this edge */
    if (pressed) {
        a->hold_from_sleep = (a->cur.pattern == PATTERN_SLEEP);
        button_press(&a->btn, t);
    } else {
        handle_event(a, button_release(&a->btn, t), t);
    }
}

bool app_render(app_t *a, uint32_t now, rgb_t out[NUM_LEDS], uint8_t *level)
{
    uint32_t i;

    if (a->blink_active) {
        uint32_t phase = (uint32_t)(now - a->blink_start_ms) % BLINK_PERIOD_MS;
        rgb_t c = (phase < BLINK_ON_MS) ? rgb(255u, 255u, 255u) : rgb(0u, 0u, 0u);
        for (i = 0u; i < NUM_LEDS; i++) {
            out[i] = c;
        }
        *level = BRIGHT_LOW;
        return true;
    }

    *level = a->cur.level;
    if (a->cur.pattern == PATTERN_SLEEP) {
        if (a->sleep_frame_sent) {
            return false;
        }
        pattern_render(&a->ctx, PATTERN_SLEEP, out);   /* all zero */
        a->sleep_frame_sent = true;
        return true;
    }
    pattern_render(&a->ctx, a->cur.pattern, out);
    return true;
}

bool app_save_due(const app_t *a, uint32_t now, settings_t *s, bool *force)
{
    if (a->force_save) {
        *s = a->cur;
        *force = true;
        return true;
    }
    if (settings_equal(a->cur, a->saved)) {
        return false;
    }
    if ((uint32_t)(now - a->last_change_ms) < SAVE_SETTLE_MS) {
        return false;
    }
    *s = a->cur;
    *force = false;
    return true;
}

void app_saved(app_t *a, settings_t s)
{
    a->saved = s;
    a->force_save = false;
}

bool app_can_idle(const app_t *a, uint32_t now)
{
    settings_t s;
    bool force;

    return a->cur.pattern == PATTERN_SLEEP && a->sleep_frame_sent &&
           !a->blink_active && !a->btn.down &&
           !app_save_due(a, now, &s, &force) &&
           settings_equal(a->cur, a->saved);
}
