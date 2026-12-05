/*
 * led_encode.h - the final frame encoder and the ONLY place where gamma,
 * the brightness level and the 25 percent cap are applied. Every frame
 * sent to the LEDs is built by led_encode_frame(), so no pattern can
 * bypass the cap.
 *
 * Bit coding (instructions.md, LED chain, "can" line): SPI1 at PCLK/8 =
 * 6 MHz, one SPI byte per LED bit, MSB first:
 *   0 code = 2 bits high, 6 low  (byte 0xC0)
 *   1 code = 5 bits high, 3 low  (byte 0xF8)
 * 24 bits per LED, green, red, blue, high bit first
 * (SK6805MICRO-J datasheet section 13, p8; instructions.md, LED chain).
 *
 * Timing limits checked by the host tests (SK6805MICRO-J datasheet
 * section 10, p7, and instructions.md, LED chain):
 *   T0H 0.25..0.40 us, T1H 0.63..1.00 us, T0L >= 0.80 us, T1L >= 0.20 us,
 *   code period >= 1.20 us, no low of 20 us or more inside a frame,
 *   reset low > 200 us between frames.
 * HSI48 band 47.44..48.88 MHz over 0..85 C (instructions.md, LED chain).
 */
#ifndef LED_ENCODE_H
#define LED_ENCODE_H

#include <stdint.h>
#include "color.h"
#include "config.h"

/* --- SPI bit coding ----------------------------------------------------- */
#define WS_PCLK_HZ          48000000u  /* HSI48 / 1 (RM0490 6.4.1 HSIDIV p134) */
#define WS_SPI_DIV                 8u  /* SPI1 BR = 010, fPCLK/8 (RM0490 27.9.1 p877) */
#define WS_BITS_PER_SYMBOL         8u  /* one SPI byte per LED bit */
#define WS_ZERO_HIGH_BITS          2u
#define WS_ONE_HIGH_BITS           5u
#define WS_BYTE_ZERO            0xC0u  /* 2 high bits then 6 low */
#define WS_BYTE_ONE             0xF8u  /* 5 high bits then 3 low */

/* Zero bytes sent before the first LED bit. They are part of the reset
 * low time, and give the hardware layer a window to hand PA7 from GPIO
 * (held low) to the SPI without a glitch. */
#define WS_PREFIX_BYTES            8u
#define WS_BYTES_PER_LED          24u
#define WS_FRAME_BYTES (WS_PREFIX_BYTES + NUM_LEDS * WS_BYTES_PER_LED)

/* Minimum low time between frames, as sent by the hardware layer. The
 * SK6805 needs > 200 us; instructions.md plans 280 us; we keep >= 1 ms. */
#define WS_MIN_RESET_US         1000u

/* --- Brightness ----------------------------------------------------------
 * Four user levels, each a scale factor applied after gamma and before
 * the hard cap. Levels are fractions of full LED drive:
 *   Max 25 %, High 12 %, Medium 6 %, Low 3 %.
 * Each step roughly halves the light, so the steps look even to the eye.
 */
enum {
    BRIGHT_LOW = 0,
    BRIGHT_MEDIUM = 1,
    BRIGHT_HIGH = 2,
    BRIGHT_MAX = 3,
    BRIGHT_COUNT = 4
};

/* The hard ceiling: 25 percent of 255 is 63.75, so no colour byte sent to
 * the LEDs may exceed 63 (instructions.md, LED chain: "cap the brightness
 * at 25 percent of full on every colour ... in every frame sent"). */
#define LED_CAP_MAX               63u

/* Largest output value (of 255) for a brightness level. */
uint8_t led_level_max(uint8_t level);

/* One colour channel: perceptual 0..255 -> value sent to the LED,
 * through gamma, the level scale and finally the hard cap. */
uint8_t led_output_value(uint8_t perceptual, uint8_t level);

/* Encode a whole frame into the DMA buffer (WS_FRAME_BYTES long). */
void led_encode_frame(const rgb_t leds[NUM_LEDS], uint8_t level,
                      uint8_t out[WS_FRAME_BYTES]);

#endif /* LED_ENCODE_H */
