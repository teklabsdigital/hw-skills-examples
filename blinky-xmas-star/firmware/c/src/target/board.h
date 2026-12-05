/*
 * board.h - thin hardware layer for the star board (STM32C011F6P6).
 * Everything that touches a register lives behind these functions.
 */
#ifndef BOARD_H
#define BOARD_H

#include <stdbool.h>
#include <stdint.h>
#include "store.h"

/* One button edge, stamped in the EXTI interrupt. */
typedef struct {
    uint32_t t_ms;
    bool     pressed;    /* true: falling edge (press); false: release */
} board_edge_t;

/* Clocks (48 MHz), watchdog, debug freeze, GPIO, SPI1 + DMA, EXTI, tick. */
void board_init(void);

/* Milliseconds since start (wraps after 49 days; use differences). */
uint32_t board_millis(void);

/* Reload the independent watchdog. */
void board_watchdog_refresh(void);

/* Oldest queued button edge, without removing it. */
bool board_button_peek(board_edge_t *e);
/* Remove the oldest queued edge. */
void board_button_pop(void);

/* Send one encoded frame (blocking, about 1.6 ms). Keeps at least 1 ms of
 * low between frames; LED_DATA is held low by the GPIO outside a frame. */
void board_led_send(const uint8_t *buf, uint32_t len);

/* Sleep pattern: low-power wait (Sleep mode, slow clock, 100 ms wake-ups
 * to feed the watchdog) until a button edge arrives. */
void board_idle_until_button(void);

/* The two flash pages that hold the remembered setting. */
const store_flash_t *board_store_flash(void);

/* Tiny CPU helpers written in startup.s (no inline assembly in C). */
void cpu_wfi(void);
void cpu_irq_disable(void);
void cpu_irq_enable(void);

#endif /* BOARD_H */
