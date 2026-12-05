/*
 * main.c - the main loop: 50 frames per second, button edges, flash save,
 * low-power idle in the sleep pattern.
 *
 * Built and host-tested (test/test_e2e.c runs this main loop), not yet run
 * on hardware: see board.c.
 */
#include "app.h"
#include "board.h"
#include "config.h"
#include "led_encode.h"
#include "store.h"

static app_t   s_app;
static store_t s_store;
static rgb_t   s_leds[NUM_LEDS];
static uint8_t s_frame[WS_FRAME_BYTES];

int main(void);

int main(void)
{
    settings_t settings = settings_default();
    uint8_t payload = 0u;
    uint32_t now;
    uint32_t last_now;
    uint32_t last_edge;
    uint32_t next;

    board_init();

    /* Remembered setting; a blank or invalid store gives pattern 1 at Max.
     * (The user chose this over instructions.md's "start the first pattern
     * at every power-up".) */
    if (store_init(&s_store, board_store_flash(), &payload)) {
        (void)settings_unpack(payload, &settings);
    }

    now = board_millis();
    app_init(&s_app, settings, now);
    last_now = now;
    last_edge = now;
    next = now;

    for (;;) {
        board_edge_t e;
        uint8_t level;
        settings_t s;
        bool force;

        while ((int32_t)(board_millis() - next) < 0) {
            cpu_wfi();                  /* SysTick wakes us every 1 ms */
        }
        now = board_millis();
        if ((int32_t)(now - last_now) < 0) {
            now = last_now;             /* time never goes backwards */
        }
        next += FRAME_PERIOD_MS;
        if ((int32_t)(now - next) >= (int32_t)FRAME_PERIOD_MS) {
            next = now + FRAME_PERIOD_MS;   /* fell behind (flash erase) */
        }

        /* The main loop is the only place the watchdog is fed (and the
         * flash erase and sleep idle, which are called from here). */
        board_watchdog_refresh();

        /* Button edges stamped up to `now`, oldest first. */
        while (board_button_peek(&e) && (int32_t)(e.t_ms - now) <= 0) {
            uint32_t t = e.t_ms;
            if ((int32_t)(t - last_edge) < 0) {
                t = last_edge;
            }
            app_button_edge(&s_app, e.pressed, t);
            last_edge = t;
            board_button_pop();
        }
        app_update(&s_app, now);

        if (app_render(&s_app, now, s_leds, &level)) {
            /* The only way to the LEDs: the encoder applies the cap. */
            led_encode_frame(s_leds, level, s_frame);
            board_led_send(s_frame, WS_FRAME_BYTES);
        }

        if (app_save_due(&s_app, now, &s, &force)) {
            (void)store_save(&s_store, settings_pack(s), force);
            app_saved(&s_app, s);       /* do not retry every frame */
        }

        if (app_can_idle(&s_app, now)) {
            board_idle_until_button();
            next = board_millis();
        }
        last_now = now;
    }
}
