/*
 * config.h - board-wide constants shared by the portable logic and the
 * hardware layer. Plain C11, no hardware access.
 *
 * LED map (firmware/instructions.md, "LED chain"): chain LEDs 1..25 run
 * round the front outline from the neck back to the neck; LEDs 26..50 do
 * the same round the back. Sending outline index k to LED k and LED 25+k
 * turns the same way for a viewer of either face. Five LEDs per star
 * point; the 3rd of each five is at the tip.
 */
#ifndef CONFIG_H
#define CONFIG_H

#define NUM_LEDS          50u   /* instructions.md, LED chain: 50 LEDs     */
#define RING_LEDS         25u   /* LEDs per face                           */
#define LEDS_PER_POINT     5u   /* instructions.md, LED chain              */
#define NUM_POINTS         5u
#define TIP_OFFSET         2u   /* 3rd of each five, 0-based               */

#define FRAME_PERIOD_MS   20u   /* 50 frames per second                    */

#define PATTERN_COUNT     11u   /* 10 Christmas patterns + sleep           */
#define PATTERN_SLEEP     10u   /* index of the sleep pattern (pattern 11) */

/* Button timing (user decision, relayed by the coordinator). */
#define HOLD_STEP_MS    1000u   /* brightness step every second of a hold  */
#define HOLD_RESET_MS  20000u   /* full reset at 20 s while still held     */

/* Remembered setting is written only after it is unchanged this long. */
#define SAVE_SETTLE_MS  5000u

/* Confirmation after a full reset: three slow white blinks at Low. */
#define BLINK_COUNT        3u
#define BLINK_ON_MS      500u
#define BLINK_PERIOD_MS 1000u

#endif /* CONFIG_H */
