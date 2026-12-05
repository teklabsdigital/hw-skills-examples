/*
 * fake_hw.h - a host model of the STM32C011 peripherals the firmware uses,
 * for the register-level tests. src/target/ is compiled unchanged with
 * -DHOST_REGTEST, which routes every register read and write (regs.h
 * REG_RD / REG_WR) here.
 *
 * What it models: an ordered log of every register write; register reset
 * values (RM0490, cited in fake_hw.c); peripheral clock gating; the HSI48
 * divider and hence HCLK; SysTick counting at HCLK; the independent
 * watchdog (keys, PR/RLR update flags, timeout at the fastest LSI); GPIOA
 * modes and the PA7 line level; EXTI on PA0 and the NVIC enable; SPI1 +
 * DMA1 channel 1 + DMAMUX moving the frame onto the line at the SPI bit
 * rate, with the TCIF / HTIF / BSY / TXE / FTLVL flags following time;
 * the flash interface (keys, lock, PG / PER / PNB / STRT, BSY, error
 * flags, 64-bit programming and page erase into a memory array); faults
 * that make a flag never come; power cuts in the middle of a flash
 * operation; the CPU's PRIMASK, WFI and interrupt entry.
 *
 * Time unit: one HSI48 cycle (1 / 48 MHz). Each register access costs a
 * few HCLK cycles, so busy-wait loops let time pass; plain C code between
 * accesses costs no time (a known limit of this model).
 *
 * What it does not model: real instruction timing, bus wait states, the
 * analogue line (rise times, the level shifter), clock accuracy, flash
 * cell behaviour beyond "AND on program, 0xFF on erase", and any silicon
 * erratum except where a test checks the coded workaround.
 */
#ifndef FAKE_HW_H
#define FAKE_HW_H

#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>

#define HW_UNITS_PER_US  48ull
#define HW_UNITS_PER_MS  48000ull
#define HW_FLASH_SIZE    32768u
#define HW_FRAME_MAX     2048u

typedef enum {
    HW_OUT_NONE = 0,
    HW_OUT_WDG_RESET,       /* the watchdog expired: the chip would reset    */
    HW_OUT_POWER_CUT,       /* power cut injected in a flash operation        */
    HW_OUT_TIME_LIMIT,      /* still running at the time limit (a hang with
                               the watchdog fed, or just a long scenario)     */
    HW_OUT_WFI_DEAD         /* WFI with no wake-up source and no watchdog     */
} hw_outcome_t;

/* Faults: a flag the code waits for never arrives. */
enum {
    HW_F_IWDG_SR_STUCK   = 1u << 0,   /* IWDG_SR PVU/RVU never clear          */
    HW_F_HSIRDY_NEVER    = 1u << 1,   /* RCC_CR HSIRDY reads 0                */
    HW_F_ACR_READBACK    = 1u << 2,   /* FLASH_ACR LATENCY reads back 0       */
    HW_F_DMA_NO_TC       = 1u << 3,   /* DMA never moves data (no TCIF)       */
    HW_F_SPI_BSY_STUCK   = 1u << 4,   /* SPI_SR BSY stays 1                   */
    HW_F_SPI_TXE_NEVER   = 1u << 5,   /* SPI_SR TXE stays 0                   */
    HW_F_SPI_FTLVL_STUCK = 1u << 6,   /* SPI_SR FTLVL stays 11                */
    HW_F_FLASH_BSY_STUCK = 1u << 7,   /* FLASH_SR BSY1 stays 1                */
    HW_F_SYSTICK_DEAD    = 1u << 8,   /* SysTick never counts                 */
    HW_F_FLASH_PROGERR   = 1u << 9    /* every program ends with PROGERR      */
};

typedef struct {
    uint64_t t;
    uint32_t addr;
    uint32_t value;
} hw_wr_t;

/* One frame as it appeared on the PA7 line. */
typedef struct {
    uint8_t  bytes[HW_FRAME_MAX];  /* line level per SPI byte slot         */
    uint32_t len;
    uint64_t t_start;              /* first byte slot starts               */
    uint64_t t_end;                /* last byte slot ends                  */
    uint64_t bit_units;            /* time per bit on the line             */
    uint64_t low_before;           /* line low time before the first high  */
    uint32_t hclk_hz;
} hw_frame_t;

typedef struct {
    uint64_t systicks;             /* SysTick interrupts delivered         */
    uint64_t exti_irqs;
    uint64_t wdg_refreshes;
    uint64_t wdg_max_gap;          /* longest time between refreshes       */
    uint64_t frames;
    uint64_t min_low_gap;          /* shortest low time between frames     */
    uint64_t flash_programs;
    uint64_t flash_erases;
    uint32_t erase_pages;          /* bit n set: page n was erased         */
    uint64_t wfi_calls;
    uint64_t reads;
    uint64_t writes;
    uint64_t slow_clock_units;     /* time spent with HCLK = 750 kHz       */
} hw_stats_t;

/* Power-on reset of every modeled register. The flash array is kept when
 * keep_flash is true, else filled with 0xFF. */
void hw_power_on(bool keep_flash);
/* Use caller-provided memory for the 32 KB flash (shared across fork). */
void hw_use_flash_memory(uint8_t *mem);
uint8_t *hw_flash(void);

void hw_set_faults(uint32_t faults);
void hw_set_time_limit_ms(uint64_t ms);    /* from now */
uint64_t hw_now(void);
uint64_t hw_now_ms(void);
void hw_run_for_ms(uint64_t ms);           /* let time pass (CPU idle)   */

/* Button edge at an absolute time (units). pressed = pin low. */
void hw_button_at(uint64_t t, bool pressed);
bool hw_button_queue_empty(void);

/* The n-th flash program or erase started from now (n >= 1) loses power
 * part-way: `keep` bytes of a program (0..7) or 1/8ths of an erase are
 * done, then the scenario ends with HW_OUT_POWER_CUT. */
void hw_cut_power_at_flash_op(unsigned n, unsigned keep);
/* Kind of operation the last power cut hit: 1 program, 2 erase, 0 none. */
int hw_last_cut_op(void);

/* Escape for watchdog reset, power cut, time limit and dead WFI. Wrap
 * firmware calls in HW_RUN(outcome_variable, statement); the variable gets
 * HW_OUT_NONE if the statement returned normally. Locals changed inside
 * the statement and read afterwards must be volatile (setjmp rules). */
extern jmp_buf hw_escape;
extern bool hw_escape_armed;
hw_outcome_t hw_outcome(void);
#define HW_RUN(out, stmt) do {                                               \
        hw_escape_armed = true;                                              \
        if (setjmp(hw_escape) == 0) {                                        \
            stmt;                                                            \
            hw_escape_armed = false;                                         \
            (out) = HW_OUT_NONE;                                             \
        } else {                                                             \
            hw_escape_armed = false;                                         \
            (out) = hw_outcome();                                            \
        }                                                                    \
    } while (0)

/* Write log. */
void hw_log_clear(void);
uint32_t hw_log_count(void);
const hw_wr_t *hw_log_at(uint32_t i);
/* Index of the first write to addr at or after `from` (optionally with
 * value & mask == want); -1 if none. */
int hw_log_find(uint32_t from, uint32_t addr, uint32_t mask, uint32_t want);

/* Model errors (rule violations the model detected). */
unsigned hw_error_count(void);
const char *hw_error_text(unsigned i);
void hw_errors_print(void);
void hw_errors_clear(void);

const hw_stats_t *hw_stats(void);
void hw_stats_clear(void);

/* Register value without side effects, time or logging. */
uint32_t hw_peek(uint32_t addr);
uint32_t hw_hclk_hz(void);
/* Watchdog timeout now in force at the fastest LSI (34 kHz), in units. */
uint64_t hw_wdg_timeout_min(void);
bool hw_wdg_running(void);

/* Called for every finished frame on the line (may be NULL). */
extern void (*hw_frame_cb)(const hw_frame_t *f);

#endif /* FAKE_HW_H */
