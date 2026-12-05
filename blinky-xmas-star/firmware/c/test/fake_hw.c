/*
 * fake_hw.c - host model of the STM32C011 peripherals used by the star
 * firmware. See fake_hw.h for what is and is not modeled.
 *
 * Register addresses, bits and reset values below are written from the
 * reference manual RM0490 Rev 6 independently of src/target/regs.h, so a
 * wrong value in regs.h shows up as a disagreement here. Timing figures:
 * DS13866 (64-bit program 125 us max, page erase 40 ms max, Table 42 p55;
 * LSI 29.5 to 34 kHz, Table 41 p55).
 */
#include "fake_hw.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Interrupt handlers and CPU helpers of the firmware (board.c / board.h). */
void SysTick_Handler(void);
void EXTI0_1_IRQHandler(void);
void cpu_wfi(void);
void cpu_irq_disable(void);
void cpu_irq_enable(void);

/* ---- addresses (RM0490 2.2.2 Table 7 p49-51 and the register sections) - */
#define A_FLASH_ACR   0x40022000u   /* 4.7.1 p77, reset 0x0004 0600 (EMPTY=0) */
#define A_FLASH_KEYR  0x40022008u   /* 4.7.2 p78                         */
#define A_FLASH_SR    0x40022010u   /* 4.7.4 p79                         */
#define A_FLASH_CR    0x40022014u   /* 4.7.5 p81, reset 0xC000 0000      */
#define A_RCC_CR      0x40021000u   /* 6.4.1 p133, reset 0x0000 1540     */
#define A_RCC_CFGR    0x40021008u   /* 6.4.3 p136, reset 0               */
#define A_RCC_IOPENR  0x40021034u   /* 6.4.12 p148, reset 0              */
#define A_RCC_AHBENR  0x40021038u   /* 6.4.13 p148, reset 0x0000 0100    */
#define A_RCC_APBENR1 0x4002103Cu   /* 6.4.14 p149, reset 0              */
#define A_RCC_APBENR2 0x40021040u   /* 6.4.15 p151, reset 0              */
#define A_GPIOA       0x50000000u   /* 8.5 p188-194                       */
#define A_SPI1        0x40013000u   /* 27.9 p876-882                      */
#define A_DMA1        0x40020000u   /* 11.6 p232-240                      */
#define A_DMAMUX_C0CR 0x40020800u   /* 12.6.1 p253                        */
#define A_EXTI        0x40021800u   /* 14.5 p268-275                      */
#define A_IWDG        0x40003000u   /* 22.4 p635-638                      */
#define A_DBG_APB_FZ1 0x40015808u   /* 30.10.3 p1010                      */
#define A_SYST_CSR    0xE000E010u   /* Cortex-M0+ core: from memory, not verified */
#define A_SYST_RVR    0xE000E014u
#define A_SYST_CVR    0xE000E018u
#define A_NVIC_ISER   0xE000E100u
#define A_NVIC_ICPR   0xE000E280u
#define FLASH_MEM     0x08000000u
#define STORE_PAGE0   14u           /* pages 14, 15: 4.3.1 Table 10 p57   */

#define ACCESS_CYCLES 4u            /* HCLK cycles charged per access     */
#define PROG_UNITS    (125ull * HW_UNITS_PER_US)   /* DS13866 Table 42 p55 */
#define ERASE_UNITS   (40ull * HW_UNITS_PER_MS)    /* DS13866 Table 42 p55 */
#define LSI_MAX_HZ    34000ull                     /* DS13866 Table 41 p55 */
#define IWDG_UPD_UNITS (5ull * 48000000ull / 32000ull) /* 5 LSI cycles, 22.4.4 p638 */
#define NO_EVENT      UINT64_MAX

jmp_buf hw_escape;
bool hw_escape_armed;
void (*hw_frame_cb)(const hw_frame_t *f);

#define LOG_MAX   (1u << 16)
#define ERR_MAX   64u
#define EDGE_MAX  256u

static uint8_t s_own_flash[HW_FLASH_SIZE];
static uint8_t *s_flash = s_own_flash;
static hw_wr_t s_log[LOG_MAX];
static uint32_t s_log_n;
static char s_err[ERR_MAX][160];
static unsigned s_err_n;
static hw_stats_t s_st;
static int s_last_cut_op;

static struct {
    uint64_t t;
    uint64_t limit;
    uint32_t faults;
    hw_outcome_t outcome;
    bool primask;
    bool in_isr;

    uint32_t rcc_cr, rcc_cfgr, iopenr, ahbenr, apbenr1, apbenr2;

    uint32_t acr, flash_sr, flash_cr;
    unsigned key_state;          /* 0: none, 1: KEY1 seen               */
    bool flash_hard_locked;
    uint64_t flash_busy_until;
    int flash_op;                /* 0 none, 1 program, 2 erase          */
    uint32_t op_addr, op_lo, op_hi, op_page;
    bool half_have;
    uint32_t half_addr, half_lo;
    unsigned cut_n, cut_keep;

    bool wdg_running, wdg_access;
    uint32_t iwdg_pr, iwdg_rlr, iwdg_pr_new, iwdg_rlr_new;
    uint64_t iwdg_upd_until;
    bool iwdg_upd_pending;
    uint64_t wdg_last;

    uint32_t dbg_fz1;

    uint32_t moder, otyper, ospeedr, pupdr, odr, afrl, afrh;
    bool btn_pressed;

    uint32_t rtsr, ftsr, rpr, fpr, exticr1, imr1, nvic_iser;

    uint32_t st_csr, st_rvr, st_val;
    uint64_t st_sync_t;
    bool st_pending;

    uint32_t spi_cr1, spi_cr2;
    uint32_t ccr1, cndtr1, cpar1, cmar1, dma_isr, dmamux0;

    bool xfer_on;                /* a transfer has been started           */
    bool xfer_done;
    uint64_t xfer_t0, xfer_bu;
    uint32_t xfer_len, xfer_sent;
    const uint8_t *xfer_src;
    hw_frame_t frame;
    bool frame_seen_high;
    uint64_t line_last_high_end;

    struct { uint64_t t; bool pressed; } edge[EDGE_MAX];
    unsigned edge_n;
} S;

/* The buffers the firmware hands to the DMA (CMAR) by address handle. */
#define ADDR_SLOTS 8u
static const void *s_addr_ptr[ADDR_SLOTS];
#define ADDR_HANDLE_BASE 0x20000000u
#define ADDR_HANDLE_STEP 0x00000800u

/* ------------------------------------------------------------------------ */
static void hw_err(const char *fmt, ...)
{
    va_list ap;
    if (s_err_n < ERR_MAX) {
        int n = snprintf(s_err[s_err_n], sizeof s_err[0], "t=%.3f ms: ",
                         (double)S.t / (double)HW_UNITS_PER_MS);
        va_start(ap, fmt);
        vsnprintf(s_err[s_err_n] + n, sizeof s_err[0] - (size_t)n, fmt, ap);
        va_end(ap);
    }
    s_err_n++;
}

static void escape(hw_outcome_t why)
{
    S.outcome = why;
    if (!hw_escape_armed) {
        fprintf(stderr, "fake_hw: escape %d with no HW_RUN around the call\n", (int)why);
        abort();
    }
    hw_escape_armed = false;
    longjmp(hw_escape, 1);
}

static uint32_t hclk_div_units(void)
{
    /* HSIDIV[2:0] bits 13:11 of RCC_CR: 000 = /1 ... 111 = /128 (6.4.1 p134) */
    return 1u << ((S.rcc_cr >> 11) & 7u);
}

uint32_t hw_hclk_hz(void)
{
    return 48000000u / hclk_div_units();
}

/* ---- SysTick ------------------------------------------------------------ */
static uint64_t st_unit(void)
{
    /* CLKSOURCE (bit 2): 1 = processor clock, 0 = HCLK / 8 (from memory). */
    return (uint64_t)hclk_div_units() * (((S.st_csr >> 2) & 1u) ? 1u : 8u);
}

static bool st_counting(void)
{
    return (S.st_csr & 1u) != 0u && (S.faults & HW_F_SYSTICK_DEAD) == 0u;
}

static uint64_t st_cycles_to_tick(void)
{
    return S.st_val == 0u ? (uint64_t)S.st_rvr + 1u : S.st_val;
}

static void st_sync(uint64_t t)
{
    uint64_t unit;
    uint64_t n;

    if (!st_counting()) {
        S.st_sync_t = t;
        return;
    }
    unit = st_unit();
    n = (t - S.st_sync_t) / unit;
    S.st_sync_t += n * unit;
    while (n > 0u) {
        uint64_t c = st_cycles_to_tick();
        if (S.st_rvr == 0u) {
            return;                 /* RVR 0: counter stays stopped */
        }
        if (n >= c) {
            n -= c;
            S.st_val = 0u;
            S.st_csr |= 1u << 16;   /* COUNTFLAG */
            if ((S.st_csr & 2u) != 0u) {
                S.st_pending = true;
            }
        } else {
            S.st_val = S.st_val == 0u ? (uint32_t)(S.st_rvr - (n - 1u))
                                      : (uint32_t)(S.st_val - n);
            n = 0u;
        }
    }
}

static uint64_t st_next_tick(void)
{
    if (!st_counting() || S.st_rvr == 0u) {
        return NO_EVENT;
    }
    return S.st_sync_t + st_cycles_to_tick() * st_unit();
}

/* ---- watchdog ----------------------------------------------------------- */
static uint64_t wdg_timeout_units(void)
{
    /* Prescaler PR: 000 = /4 ... (22.4.2 p636); counts RLR + 1 periods. */
    uint64_t div = 4ull << (S.iwdg_pr & 7u);
    return ((uint64_t)S.iwdg_rlr + 1u) * div * 48000000ull / LSI_MAX_HZ;
}

uint64_t hw_wdg_timeout_min(void)
{
    return wdg_timeout_units();
}

bool hw_wdg_running(void)
{
    return S.wdg_running;
}

static void wdg_refresh(void)
{
    if (S.wdg_running) {
        uint64_t gap = S.t - S.wdg_last;
        if (gap > s_st.wdg_max_gap) {
            s_st.wdg_max_gap = gap;
        }
    }
    S.wdg_last = S.t;
    s_st.wdg_refreshes++;
}

/* ---- SPI / DMA transfer onto the line ----------------------------------- */
static unsigned pa7_mode(void)
{
    return (S.moder >> 14) & 3u;
}

static void xfer_progress(uint64_t t)
{
    if (!S.xfer_on || S.xfer_done) {
        return;
    }
    while (S.xfer_sent < S.xfer_len &&
           S.xfer_t0 + (uint64_t)S.xfer_sent * S.xfer_bu <= t) {
        uint32_t k = S.xfer_sent;
        uint8_t want = S.xfer_src[k];
        uint8_t line;
        uint64_t start = S.xfer_t0 + (uint64_t)k * S.xfer_bu;

        if (pa7_mode() == 2u && ((S.afrl >> 28) & 0xFu) == 0u) {
            line = want;                         /* AF0 = SPI1_MOSI */
        } else if (pa7_mode() == 1u) {
            line = ((S.odr >> 7) & 1u) ? 0xFFu : 0x00u;
        } else {
            line = 0x00u;
            if (want != 0u) {
                hw_err("PA7 not output or AF while byte %u is sent", k);
            }
        }
        if (line != want) {
            hw_err("line byte %u is 0x%02X, SPI sent 0x%02X (PA7 mode %u)",
                   k, line, want, pa7_mode());
        }
        if (line != 0u) {
            if (!S.frame_seen_high) {
                S.frame_seen_high = true;
                S.frame.low_before = start - S.line_last_high_end;
            }
            S.line_last_high_end = start + S.xfer_bu;
        }
        if (k < HW_FRAME_MAX) {
            S.frame.bytes[k] = line;
        }
        S.xfer_sent++;
    }
    {
        uint64_t len = S.xfer_len;
        uint64_t tc = S.xfer_t0 + (len > 4u ? len - 4u : 0u) * S.xfer_bu;
        uint64_t ht = S.xfer_t0 + (len / 2u > 4u ? len / 2u - 4u : 0u) * S.xfer_bu;
        if (t >= ht) {
            S.dma_isr |= (1u << 2) | 1u;         /* HTIF1, GIF1 (11.6.1 p233) */
        }
        if (t >= tc) {
            S.dma_isr |= (1u << 1) | 1u;         /* TCIF1, GIF1 */
        }
        if (t >= S.xfer_t0 + len * S.xfer_bu && S.xfer_sent == S.xfer_len) {
            S.xfer_done = true;
            S.frame.len = S.xfer_len;
            S.frame.t_end = S.xfer_t0 + len * S.xfer_bu;
            s_st.frames++;
            if (s_st.frames > 1u &&
                (s_st.min_low_gap == 0u || S.frame.low_before < s_st.min_low_gap)) {
                s_st.min_low_gap = S.frame.low_before;
            }
            if (hw_frame_cb != NULL) {
                hw_frame_cb(&S.frame);
            }
        }
    }
}

/* Bytes the DMA has moved and bytes in the SPI TX FIFO at time t. */
static void xfer_levels(uint64_t t, uint32_t *written, uint32_t *fifo, bool *busy)
{
    uint64_t started;
    uint64_t w;

    if (!S.xfer_on) {
        *written = 0u;
        *fifo = 0u;
        *busy = false;
        return;
    }
    started = t < S.xfer_t0 ? 0u : (t - S.xfer_t0) / S.xfer_bu + 1u;
    if (started > S.xfer_len) {
        started = S.xfer_len;
    }
    w = started + 3u;
    if (w > S.xfer_len) {
        w = S.xfer_len;
    }
    *written = (uint32_t)w;
    *fifo = (uint32_t)(w - started);
    *busy = t < S.xfer_t0 + (uint64_t)S.xfer_len * S.xfer_bu;
}

static void xfer_try_start(void)
{
    uint32_t br;

    if (S.xfer_on && !S.xfer_done) {
        return;
    }
    if ((S.ccr1 & 1u) == 0u || (S.spi_cr2 & 2u) == 0u || (S.spi_cr1 & (1u << 6)) == 0u) {
        return;
    }
    /* Configuration checks against the RM (11.6.3, 12.6.1, 27.9.1-2). */
    if ((S.dmamux0 & 0x7Fu) != 17u) {
        hw_err("DMAMUX C0CR request %u, SPI1 TX is 17 (12.3.2 Table 49 p245): no transfer",
               S.dmamux0 & 0x7Fu);
        return;
    }
    if (S.cpar1 != A_SPI1 + 0x0Cu) {
        hw_err("DMA CPAR1 0x%08X is not SPI1_DR: no transfer", S.cpar1);
        return;
    }
    if ((S.faults & HW_F_DMA_NO_TC) != 0u) {
        return;
    }
    {
        uint32_t slot = (S.cmar1 - ADDR_HANDLE_BASE) / ADDR_HANDLE_STEP;
        uint32_t off = (S.cmar1 - ADDR_HANDLE_BASE) % ADDR_HANDLE_STEP;
        if (S.cmar1 < ADDR_HANDLE_BASE || slot >= ADDR_SLOTS || s_addr_ptr[slot] == NULL) {
            hw_err("DMA CMAR1 0x%08X is not a buffer handed over by ADDR_OF", S.cmar1);
            return;
        }
        S.xfer_src = (const uint8_t *)s_addr_ptr[slot] + off;
    }
    if (S.cndtr1 == 0u || S.cndtr1 > HW_FRAME_MAX) {
        hw_err("DMA CNDTR1 %u out of range", S.cndtr1);
        return;
    }
    br = (S.spi_cr1 >> 3) & 7u;                  /* fPCLK / 2^(BR+1) */
    S.xfer_on = true;
    S.xfer_done = false;
    S.xfer_t0 = S.t;
    S.xfer_bu = 8ull * (2ull << br) * hclk_div_units();     /* per byte */
    S.xfer_len = S.cndtr1;
    S.xfer_sent = 0u;
    S.dma_isr &= ~0xFu;
    memset(&S.frame, 0, sizeof S.frame);
    S.frame.t_start = S.t;
    S.frame.bit_units = S.xfer_bu / 8u;
    S.frame.hclk_hz = hw_hclk_hz();
    S.frame_seen_high = false;
}

/* ---- flash -------------------------------------------------------------- */
static void flash_finish(void)
{
    if (S.flash_op == 1) {
        uint32_t i;
        bool blank = true;
        for (i = 0u; i < 8u; i++) {
            if (s_flash[S.op_addr - FLASH_MEM + i] != 0xFFu) {
                blank = false;
            }
        }
        if (!blank || (S.faults & HW_F_FLASH_PROGERR) != 0u) {
            S.flash_sr |= 1u << 3;               /* PROGERR (4.7.4 p80) */
        } else {
            for (i = 0u; i < 4u; i++) {
                s_flash[S.op_addr - FLASH_MEM + i] &= (uint8_t)(S.op_lo >> (8u * i));
                s_flash[S.op_addr - FLASH_MEM + 4u + i] &= (uint8_t)(S.op_hi >> (8u * i));
            }
        }
        s_st.flash_programs++;
    } else if (S.flash_op == 2) {
        memset(&s_flash[S.op_page * 2048u], 0xFF, 2048u);
        s_st.flash_erases++;
        s_st.erase_pages |= 1u << S.op_page;
    }
    S.flash_op = 0;
}

static void flash_start(int op)
{
    if (S.cut_n > 0u && --S.cut_n == 0u) {
        uint32_t i;
        if (op == 1) {
            for (i = 0u; i < S.cut_keep && i < 8u; i++) {
                uint32_t w = i < 4u ? S.op_lo : S.op_hi;
                s_flash[S.op_addr - FLASH_MEM + i] &= (uint8_t)(w >> (8u * (i % 4u)));
            }
        } else {
            memset(&s_flash[S.op_page * 2048u], 0xFF, 256u * S.cut_keep);
            for (i = 256u * S.cut_keep; i < 2048u; i += 97u) {
                s_flash[S.op_page * 2048u + i] = (uint8_t)(s_flash[S.op_page * 2048u + i] | 0x5Au);
            }
        }
        s_last_cut_op = op;
        escape(HW_OUT_POWER_CUT);
    }
    S.flash_op = op;
    S.flash_busy_until = S.t + (op == 1 ? PROG_UNITS : ERASE_UNITS);
}

static void flash_mem_write(uint32_t addr, uint32_t v)
{
    uint32_t page = (addr - FLASH_MEM) / 2048u;

    if ((S.flash_cr & (1u << 31)) != 0u) {
        hw_err("flash write 0x%08X while FLASH_CR is locked", addr);
        return;
    }
    if ((S.flash_cr & 1u) == 0u) {
        hw_err("flash write 0x%08X without PG (PGSERR)", addr);
        S.flash_sr |= 1u << 7;
        return;
    }
    if (page < STORE_PAGE0) {
        hw_err("flash write to code page %u (0x%08X)", page, addr);
        return;
    }
    if (S.flash_op != 0) {
        hw_err("flash write while busy");
        return;
    }
    if (!S.half_have) {
        if ((addr & 7u) != 0u) {
            hw_err("first word of a double word at 0x%08X not 8-aligned (PGAERR)", addr);
            S.flash_sr |= 1u << 5;
            return;
        }
        S.half_have = true;
        S.half_addr = addr;
        S.half_lo = v;
        return;
    }
    if (addr != S.half_addr + 4u) {
        hw_err("second word at 0x%08X, first at 0x%08X (PGAERR)", addr, S.half_addr);
        S.half_have = false;
        S.flash_sr |= 1u << 5;
        return;
    }
    S.half_have = false;
    S.op_addr = S.half_addr;
    S.op_lo = S.half_lo;
    S.op_hi = v;
    flash_start(1);
}

/* ---- time --------------------------------------------------------------- */
static uint64_t next_edge_time(void)
{
    return S.edge_n > 0u ? S.edge[0].t : NO_EVENT;
}

static bool exti_irq_pending(void)
{
    return ((S.fpr | S.rpr) & S.imr1 & 1u) != 0u && (S.nvic_iser & (1u << 5)) != 0u;
}

static bool irq_pending(void)
{
    return S.st_pending || exti_irq_pending();
}

static void deliver_irqs(void)
{
    unsigned guard = 0u;
    if (S.primask || S.in_isr) {
        return;
    }
    while (irq_pending()) {
        if (++guard > 1000u) {
            hw_err("interrupt keeps pending: handler does not clear its flag");
            escape(HW_OUT_TIME_LIMIT);
        }
        S.in_isr = true;
        if (S.st_pending) {
            S.st_pending = false;
            s_st.systicks++;
            SysTick_Handler();
        } else {
            s_st.exti_irqs++;
            EXTI0_1_IRQHandler();
        }
        S.in_isr = false;
    }
}

static void apply_edge(void)
{
    bool pressed = S.edge[0].pressed;
    memmove(&S.edge[0], &S.edge[1], (S.edge_n - 1u) * sizeof S.edge[0]);
    S.edge_n--;
    if (pressed == S.btn_pressed) {
        return;
    }
    S.btn_pressed = pressed;
    if ((S.exticr1 & 0xFFu) == 0u) {             /* EXTI0 from PA (14.5.11) */
        if (pressed && (S.ftsr & 1u) != 0u) {
            S.fpr |= 1u;                         /* falling edge: press   */
        }
        if (!pressed && (S.rtsr & 1u) != 0u) {
            S.rpr |= 1u;
        }
    }
}

static void advance_to(uint64_t target)
{
    while (S.t < target) {
        uint64_t next = target;
        uint64_t e;

        e = st_next_tick();
        if (e < next) {
            next = e;
        }
        e = next_edge_time();
        if (e < next) {
            next = e > S.t ? e : S.t + 1u;
        }
        if (S.flash_op != 0 && S.flash_busy_until < next) {
            next = S.flash_busy_until > S.t ? S.flash_busy_until : S.t + 1u;
        }
        if (S.iwdg_upd_pending && S.iwdg_upd_until < next) {
            next = S.iwdg_upd_until > S.t ? S.iwdg_upd_until : S.t + 1u;
        }
        if (S.wdg_running) {
            e = S.wdg_last + wdg_timeout_units();
            if (e < next) {
                next = e > S.t ? e : S.t + 1u;
            }
        }
        if (S.limit != 0u && S.limit < next) {
            next = S.limit > S.t ? S.limit : S.t + 1u;
        }

        xfer_progress(next);
        st_sync(next);
        if (hclk_div_units() == 64u) {
            s_st.slow_clock_units += next - S.t;
        }
        S.t = next;

        while (S.edge_n > 0u && S.edge[0].t <= S.t) {
            apply_edge();
        }
        if (S.flash_op != 0 && S.flash_busy_until <= S.t &&
            (S.faults & HW_F_FLASH_BSY_STUCK) == 0u) {
            flash_finish();
        }
        if (S.iwdg_upd_pending && S.iwdg_upd_until <= S.t &&
            (S.faults & HW_F_IWDG_SR_STUCK) == 0u) {
            S.iwdg_pr = S.iwdg_pr_new;
            S.iwdg_rlr = S.iwdg_rlr_new;
            S.iwdg_upd_pending = false;
        }
        if (S.wdg_running && S.t >= S.wdg_last + wdg_timeout_units()) {
            escape(HW_OUT_WDG_RESET);
        }
        if (S.limit != 0u && S.t >= S.limit) {
            escape(HW_OUT_TIME_LIMIT);
        }
        deliver_irqs();
    }
}

static void access_cost(void)
{
    advance_to(S.t + (uint64_t)ACCESS_CYCLES * hclk_div_units());
}

/* ---- register read / write ---------------------------------------------- */
static bool clocked(uint32_t addr)
{
    if (addr >= A_GPIOA && addr < A_GPIOA + 0x400u) {
        return (S.iopenr & 1u) != 0u;            /* GPIOAEN, 6.4.12 p148 */
    }
    if (addr >= A_SPI1 && addr < A_SPI1 + 0x400u) {
        return (S.apbenr2 & (1u << 12)) != 0u;   /* SPI1EN, 6.4.15 p152 */
    }
    if (addr >= A_DMA1 && addr < A_DMA1 + 0xC00u) {
        return (S.ahbenr & 1u) != 0u;            /* DMA1EN, 6.4.13 p149 */
    }
    if (addr == A_DBG_APB_FZ1) {
        return (S.apbenr1 & (1u << 27)) != 0u;   /* DBGEN, 6.4.14 p150 */
    }
    return true;
}

static uint32_t reg_read(uint32_t addr, bool peek)
{
    if (!peek) {
        st_sync(S.t);
        xfer_progress(S.t);
    }
    switch (addr) {
    case A_FLASH_ACR:
        return (S.faults & HW_F_ACR_READBACK) != 0u ? (S.acr & ~7u) : S.acr;
    case A_FLASH_KEYR:
        return 0u;
    case A_FLASH_SR: {
        uint32_t v = S.flash_sr;
        if (S.flash_op != 0 || (S.faults & HW_F_FLASH_BSY_STUCK) != 0u) {
            v |= (1u << 16) | (1u << 18);        /* BSY1, CFGBSY */
        }
        return v;
    }
    case A_FLASH_CR:
        return S.flash_cr;
    case A_RCC_CR:
        return (S.faults & HW_F_HSIRDY_NEVER) != 0u ? (S.rcc_cr & ~(1u << 10)) : S.rcc_cr;
    case A_RCC_CFGR:
        return S.rcc_cfgr;
    case A_RCC_IOPENR:
        return S.iopenr;
    case A_RCC_AHBENR:
        return S.ahbenr;
    case A_RCC_APBENR1:
        return S.apbenr1;
    case A_RCC_APBENR2:
        return S.apbenr2;
    case A_GPIOA + 0x00u:
        return S.moder;
    case A_GPIOA + 0x04u:
        return S.otyper;
    case A_GPIOA + 0x08u:
        return S.ospeedr;
    case A_GPIOA + 0x0Cu:
        return S.pupdr;
    case A_GPIOA + 0x10u:                        /* IDR: PA0 pulled up by R601 */
        return (S.btn_pressed ? 0u : 1u) | (S.odr & (1u << 7));
    case A_GPIOA + 0x14u:
        return S.odr;
    case A_GPIOA + 0x20u:
        return S.afrl;
    case A_GPIOA + 0x24u:
        return S.afrh;
    case A_SPI1 + 0x00u:
        return S.spi_cr1;
    case A_SPI1 + 0x04u:
        return S.spi_cr2;
    case A_SPI1 + 0x08u: {
        uint32_t w;
        uint32_t fifo;
        bool busy;
        uint32_t v;
        xfer_levels(S.t, &w, &fifo, &busy);
        v = 0u;
        if (fifo <= 2u) {
            v |= 1u << 1;                        /* TXE: FIFO <= half (27.9.3) */
        }
        if (busy) {
            v |= 1u << 7;                        /* BSY */
        }
        v |= (fifo > 3u ? 3u : fifo) << 11;      /* FTLVL */
        if (S.xfer_on) {
            if ((S.faults & HW_F_SPI_BSY_STUCK) != 0u) {
                v |= 1u << 7;
            }
            if ((S.faults & HW_F_SPI_TXE_NEVER) != 0u) {
                v &= ~(1u << 1);
            }
            if ((S.faults & HW_F_SPI_FTLVL_STUCK) != 0u) {
                v |= 3u << 11;
            }
        }
        return v;
    }
    case A_DMA1 + 0x00u:
        return S.dma_isr;
    case A_DMA1 + 0x08u:
        return S.ccr1;
    case A_DMA1 + 0x0Cu: {
        uint32_t w;
        uint32_t fifo;
        bool busy;
        xfer_levels(S.t, &w, &fifo, &busy);
        return S.xfer_on ? S.xfer_len - w : S.cndtr1;
    }
    case A_DMA1 + 0x10u:
        return S.cpar1;
    case A_DMA1 + 0x14u:
        return S.cmar1;
    case A_DMAMUX_C0CR:
        return S.dmamux0;
    case A_EXTI + 0x00u:
        return S.rtsr;
    case A_EXTI + 0x04u:
        return S.ftsr;
    case A_EXTI + 0x0Cu:
        return S.rpr;
    case A_EXTI + 0x10u:
        return S.fpr;
    case A_EXTI + 0x60u:
        return S.exticr1;
    case A_EXTI + 0x80u:
        return S.imr1;
    case A_IWDG + 0x0Cu:
        if ((S.faults & HW_F_IWDG_SR_STUCK) != 0u) {
            return 3u;
        }
        return S.iwdg_upd_pending ? 3u : 0u;     /* PVU | RVU */
    case A_IWDG + 0x04u:
        return S.iwdg_pr;
    case A_IWDG + 0x08u:
        return S.iwdg_rlr;
    case A_DBG_APB_FZ1:
        return S.dbg_fz1;
    case A_SYST_CSR: {
        uint32_t v = S.st_csr;
        if (!peek) {
            S.st_csr &= ~(1u << 16);             /* COUNTFLAG clears on read */
        }
        return v;
    }
    case A_SYST_RVR:
        return S.st_rvr;
    case A_SYST_CVR:
        return S.st_val;
    case A_NVIC_ISER:
        return S.nvic_iser;
    default:
        if (!peek) {
            hw_err("read of unmodeled address 0x%08X", addr);
        }
        return 0u;
    }
}

static void gpio_moder_write(uint32_t v)
{
    unsigned pin;
    for (pin = 0u; pin < 16u; pin++) {
        uint32_t o = (S.moder >> (2u * pin)) & 3u;
        uint32_t n = (v >> (2u * pin)) & 3u;
        if (o != n && pin != 0u && pin != 7u) {
            hw_err("MODER changes PA%u from %u to %u (only PA0 and PA7 are used)", pin, o, n);
        }
    }
    if (((S.moder >> 14) & 3u) == 2u && ((v >> 14) & 3u) != 2u && S.xfer_on &&
        !S.xfer_done && S.xfer_sent < S.xfer_len) {
        hw_err("PA7 taken from SPI after %u of %u bytes", S.xfer_sent, S.xfer_len);
    }
    S.moder = v;
    if (((v >> 14) & 3u) == 1u && ((S.odr >> 7) & 1u) != 0u) {
        hw_err("PA7 made an output with its latch high");
    }
}

static void odr_write(uint32_t v)
{
    if (((S.odr ^ v) & ~(1u << 7)) != 0u) {
        hw_err("output latch changed on a pin other than PA7 (0x%04X)", v);
    }
    S.odr = v;
    if (((S.moder >> 14) & 3u) == 1u && ((S.odr >> 7) & 1u) != 0u) {
        hw_err("PA7 driven high by the GPIO");
    }
}

static void reg_write(uint32_t addr, uint32_t v)
{
    st_sync(S.t);
    xfer_progress(S.t);
    if (addr >= FLASH_MEM && addr < FLASH_MEM + HW_FLASH_SIZE) {
        flash_mem_write(addr, v);
        return;
    }
    switch (addr) {
    case A_FLASH_ACR:
        S.acr = v;
        return;
    case A_FLASH_KEYR:
        if ((S.flash_cr & (1u << 31)) == 0u) {
            hw_err("FLASH_KEYR written while already unlocked");
            S.flash_hard_locked = true;
            return;
        }
        if (S.flash_hard_locked) {
            hw_err("FLASH_KEYR written after a bad key sequence");
            return;
        }
        if (S.key_state == 0u && v == 0x45670123u) {    /* KEY1, 4.3.4 p60 */
            S.key_state = 1u;
        } else if (S.key_state == 1u && v == 0xCDEF89ABu) {   /* KEY2 */
            S.key_state = 0u;
            S.flash_cr &= ~(1u << 31);
        } else {
            hw_err("bad flash key 0x%08X (state %u): locked until reset, bus error", v,
                   S.key_state);
            S.flash_hard_locked = true;
        }
        return;
    case A_FLASH_SR:
        S.flash_sr &= ~(v & 0xC3FBu);                   /* rc_w1 error flags, EOP */
        return;
    case A_FLASH_CR: {
        uint32_t old = S.flash_cr;
        if ((old & (1u << 31)) != 0u) {
            if ((v & (1u << 31)) == 0u || (v & ~0xC0000000u) != (old & ~0xC0000000u)) {
                hw_err("FLASH_CR written while locked (0x%08X)", v);
            }
            return;
        }
        if (S.flash_op != 0) {
            hw_err("FLASH_CR written while busy");
        }
        if ((v & (1u << 2)) != 0u) {
            hw_err("mass erase requested");
            v &= ~(1u << 2);
        }
        S.flash_cr = v & ~(1u << 16);                   /* STRT self-clears */
        if ((v & (1u << 31)) != 0u) {
            S.key_state = 0u;
        }
        if ((v & (1u << 16)) != 0u) {
            uint32_t page = (v >> 3) & 0x7Fu;
            if ((v & 2u) == 0u) {
                hw_err("STRT without PER");
            } else if (page < STORE_PAGE0 || page > STORE_PAGE0 + 1u) {
                hw_err("erase of page %u: only pages 14 and 15 hold data", page);
            } else {
                S.op_page = page;
                flash_start(2);
            }
        }
        return;
    }
    case A_RCC_CR: {
        uint32_t newdiv = 1u << ((v >> 11) & 7u);
        if (48000000u / newdiv > 24000000u && (S.acr & 7u) == 0u) {
            hw_err("HCLK raised to %u Hz with 0 flash wait states (4.3.2 p59)",
                   48000000u / newdiv);
        }
        S.rcc_cr = (v & ~(1u << 10)) | (S.rcc_cr & (1u << 10));
        S.st_sync_t = S.t;                              /* new clock from now */
        return;
    }
    case A_RCC_CFGR:
        S.rcc_cfgr = v;
        return;
    case A_RCC_IOPENR:
        S.iopenr = v;
        return;
    case A_RCC_AHBENR:
        S.ahbenr = v;
        return;
    case A_RCC_APBENR1:
        S.apbenr1 = v;
        return;
    case A_RCC_APBENR2:
        S.apbenr2 = v;
        return;
    case A_GPIOA + 0x00u:
        gpio_moder_write(v);
        return;
    case A_GPIOA + 0x04u:
        S.otyper = v;
        return;
    case A_GPIOA + 0x08u:
        S.ospeedr = v;
        return;
    case A_GPIOA + 0x0Cu:
        S.pupdr = v;
        return;
    case A_GPIOA + 0x14u:
        odr_write(v);
        return;
    case A_GPIOA + 0x18u:                                /* BSRR */
        odr_write((S.odr | (v & 0xFFFFu)) & ~(v >> 16));
        return;
    case A_GPIOA + 0x28u:                                /* BRR */
        odr_write(S.odr & ~(v & 0xFFFFu));
        return;
    case A_GPIOA + 0x20u:
        S.afrl = v;
        return;
    case A_GPIOA + 0x24u:
        S.afrh = v;
        return;
    case A_SPI1 + 0x00u:
        if ((S.spi_cr1 & (1u << 6)) != 0u && (v & (1u << 6)) == 0u) {
            uint32_t w;
            uint32_t fifo;
            bool busy;
            xfer_levels(S.t, &w, &fifo, &busy);
            if (busy || fifo != 0u) {
                hw_err("SPE cleared with BSY=%d, FIFO %u bytes (27.5.9 p843, ES0569 2.10.1)",
                       busy ? 1 : 0, fifo);
            }
            if (S.xfer_on && !S.xfer_done) {
                S.xfer_done = true;
            }
        }
        if ((S.spi_cr1 & (1u << 6)) != 0u && ((S.spi_cr1 ^ v) & ~(1u << 6)) != 0u) {
            hw_err("SPI1_CR1 configuration changed while SPE = 1");
        }
        S.spi_cr1 = v;
        xfer_try_start();
        return;
    case A_SPI1 + 0x04u:
        S.spi_cr2 = v;
        xfer_try_start();
        return;
    case A_SPI1 + 0x0Cu:
        hw_err("CPU write to SPI1_DR (the DMA should feed it)");
        return;
    case A_DMA1 + 0x04u:
        if ((v & 1u) != 0u && (S.ccr1 & 1u) != 0u) {
            hw_err("CGIF1 used while channel 1 is enabled (ES0569 2.3.1)");
        }
        S.dma_isr &= ~(v & 0xFu);
        if ((S.dma_isr & 0xEu) == 0u) {
            S.dma_isr &= ~1u;
        }
        return;
    case A_DMA1 + 0x08u:
        if ((S.ccr1 & 1u) != 0u && (v & 1u) == 0u && S.xfer_on && !S.xfer_done &&
            (S.dma_isr & 2u) == 0u) {
            hw_err("DMA channel disabled before TCIF");
        }
        if ((S.ccr1 & 1u) != 0u && (v & 1u) != 0u && v != S.ccr1) {
            hw_err("DMA_CCR1 changed while enabled");
        }
        if ((S.ccr1 & 1u) == 0u && (v & 1u) != 0u) {
            S.xfer_on = false;                   /* a new transfer may start */
            S.xfer_done = false;
        }
        S.ccr1 = v;
        xfer_try_start();
        return;
    case A_DMA1 + 0x0Cu:
        if ((S.ccr1 & 1u) != 0u) {
            hw_err("CNDTR1 written while the channel is enabled");
        }
        S.cndtr1 = v & 0xFFFFu;
        return;
    case A_DMA1 + 0x10u:
        S.cpar1 = v;
        return;
    case A_DMA1 + 0x14u:
        S.cmar1 = v;
        return;
    case A_DMAMUX_C0CR:
        S.dmamux0 = v;
        return;
    case A_EXTI + 0x00u:
        S.rtsr = v;
        return;
    case A_EXTI + 0x04u:
        S.ftsr = v;
        return;
    case A_EXTI + 0x0Cu:
        S.rpr &= ~v;
        return;
    case A_EXTI + 0x10u:
        S.fpr &= ~v;
        return;
    case A_EXTI + 0x60u:
        S.exticr1 = v;
        return;
    case A_EXTI + 0x80u:
        S.imr1 = v;
        return;
    case A_IWDG + 0x00u:
        v &= 0xFFFFu;
        if (v == 0xCCCCu) {                             /* 22.3.1 p633 */
            if (!S.wdg_running) {
                S.wdg_last = S.t;
            }
            S.wdg_running = true;
        } else if (v == 0x5555u) {                      /* 22.3.4 p634 */
            S.wdg_access = true;
        } else if (v == 0xAAAAu) {
            S.wdg_access = false;
            wdg_refresh();
        } else {
            S.wdg_access = false;
        }
        return;
    case A_IWDG + 0x04u:
    case A_IWDG + 0x08u:
        if (!S.wdg_access) {
            hw_err("IWDG_%s written without the 0x5555 key", addr == A_IWDG + 4u ? "PR" : "RLR");
            return;
        }
        if (!S.iwdg_upd_pending) {
            S.iwdg_pr_new = S.iwdg_pr;
            S.iwdg_rlr_new = S.iwdg_rlr;
        }
        if (addr == A_IWDG + 0x04u) {
            S.iwdg_pr_new = v & 7u;
        } else {
            S.iwdg_rlr_new = v & 0xFFFu;
        }
        S.iwdg_upd_pending = true;
        S.iwdg_upd_until = S.t + IWDG_UPD_UNITS;
        return;
    case A_DBG_APB_FZ1:
        S.dbg_fz1 = v;
        return;
    case A_SYST_CSR:
        if ((S.st_csr & 1u) == 0u && (v & 1u) != 0u) {
            S.st_sync_t = S.t;
        }
        S.st_csr = (v & 7u) | (S.st_csr & (1u << 16));
        return;
    case A_SYST_RVR:
        S.st_rvr = v & 0xFFFFFFu;
        return;
    case A_SYST_CVR:
        S.st_val = 0u;
        S.st_csr &= ~(1u << 16);
        S.st_sync_t = S.t;
        return;
    case A_NVIC_ISER:
        S.nvic_iser |= v;
        return;
    case A_NVIC_ICPR:
        return;
    default:
        hw_err("write of unmodeled address 0x%08X = 0x%08X", addr, v);
        return;
    }
}

/* ---- the seam used by src/target with -DHOST_REGTEST -------------------- */
uint32_t hw_read32(uint32_t addr)
{
    access_cost();
    s_st.reads++;
    if (!clocked(addr)) {
        hw_err("read 0x%08X with its peripheral clock off", addr);
    }
    if (addr >= FLASH_MEM && addr < FLASH_MEM + HW_FLASH_SIZE) {
        uint32_t o = addr - FLASH_MEM;
        return (uint32_t)s_flash[o] | ((uint32_t)s_flash[o + 1u] << 8) |
               ((uint32_t)s_flash[o + 2u] << 16) | ((uint32_t)s_flash[o + 3u] << 24);
    }
    return reg_read(addr, false);
}

void hw_write32(uint32_t addr, uint32_t value)
{
    access_cost();
    s_st.writes++;
    if (s_log_n < LOG_MAX) {
        s_log[s_log_n].t = S.t;
        s_log[s_log_n].addr = addr;
        s_log[s_log_n].value = value;
        s_log_n++;
    }
    if (!clocked(addr)) {
        hw_err("write 0x%08X with its peripheral clock off", addr);
    }
    reg_write(addr, value);
}

const volatile uint8_t *hw_mem_ptr(uint32_t addr)
{
    if (addr < FLASH_MEM || addr >= FLASH_MEM + HW_FLASH_SIZE) {
        hw_err("MEM_PTR of 0x%08X outside flash", addr);
        return s_flash;
    }
    return &s_flash[addr - FLASH_MEM];
}

uint32_t hw_addr_of(const void *p)
{
    uint32_t i;
    for (i = 0u; i < ADDR_SLOTS; i++) {
        if (s_addr_ptr[i] == p || s_addr_ptr[i] == NULL) {
            s_addr_ptr[i] = p;
            return ADDR_HANDLE_BASE + i * ADDR_HANDLE_STEP;
        }
    }
    hw_err("too many DMA buffers");
    return 0u;
}

/* ---- CPU ---------------------------------------------------------------- */
void cpu_irq_disable(void)
{
    S.primask = true;
}

void cpu_irq_enable(void)
{
    S.primask = false;
    deliver_irqs();
}

void cpu_wfi(void)
{
    uint64_t isr_before = s_st.systicks + s_st.exti_irqs;
    s_st.wfi_calls++;
    for (;;) {
        uint64_t next = NO_EVENT;
        uint64_t e;
        st_sync(S.t);
        if (irq_pending() || s_st.systicks + s_st.exti_irqs != isr_before) {
            return;                 /* a pending interrupt ends WFI */
        }
        e = st_next_tick();
        if (e < next) {
            next = e;
        }
        e = next_edge_time();
        if (e < next) {
            next = e;
        }
        if (S.flash_op != 0 && S.flash_busy_until < next) {
            next = S.flash_busy_until;
        }
        if (S.wdg_running && S.wdg_last + wdg_timeout_units() < next) {
            next = S.wdg_last + wdg_timeout_units();
        }
        if (S.limit != 0u && S.limit < next) {
            next = S.limit;
        }
        if (next == NO_EVENT) {
            hw_err("WFI with no wake-up source and no watchdog");
            escape(HW_OUT_WFI_DEAD);
        }
        if (next <= S.t) {
            next = S.t + 1u;
        }
        advance_to(next);
    }
}

/* ---- harness API -------------------------------------------------------- */
void hw_use_flash_memory(uint8_t *mem)
{
    s_flash = mem;
}

uint8_t *hw_flash(void)
{
    return s_flash;
}

void hw_power_on(bool keep_flash)
{
    memset(&S, 0, sizeof S);
    memset(s_addr_ptr, 0, sizeof s_addr_ptr);
    if (!keep_flash) {
        memset(s_flash, 0xFF, HW_FLASH_SIZE);
    }
    S.acr = 0x00040600u;           /* 4.7.1 p77 */
    S.flash_cr = 0xC0000000u;      /* 4.7.5 p81: LOCK, OPTLOCK */
    S.rcc_cr = 0x00001540u;        /* 6.4.1 p133: HSIDIV /4, HSIRDY, HSION */
    S.ahbenr = 0x00000100u;        /* 6.4.13 p148 */
    S.moder = 0xEBFFFFFFu;         /* 8.5.1 p188 (port A) */
    S.ospeedr = 0x0C000000u;       /* 8.5.3 p189 (port A) */
    S.pupdr = 0x24000000u;         /* 8.5.4 p190 (port A) */
    S.spi_cr2 = 0x0700u;           /* 27.9.2 p878 */
    S.imr1 = 0xFFF80000u;          /* 14.5.12 p275 */
    S.iwdg_rlr = 0xFFFu;           /* 22.4.3 p637 */
    S.st_val = 0x00FFFFFFu;        /* unknown at reset: worst case */
    /* Option bytes as the README sets them: IWDG_SW = 0, hardware watchdog
     * running from power-on with the reset prescaler and reload. */
    S.wdg_running = true;
    S.wdg_last = 0u;
}

void hw_set_faults(uint32_t faults)
{
    S.faults = faults;
}

void hw_set_time_limit_ms(uint64_t ms)
{
    S.limit = ms == 0u ? 0u : S.t + ms * HW_UNITS_PER_MS;
}

uint64_t hw_now(void)
{
    return S.t;
}

uint64_t hw_now_ms(void)
{
    return S.t / HW_UNITS_PER_MS;
}

void hw_run_for_ms(uint64_t ms)
{
    advance_to(S.t + ms * HW_UNITS_PER_MS);
}

void hw_button_at(uint64_t t, bool pressed)
{
    unsigned i;
    if (S.edge_n >= EDGE_MAX) {
        hw_err("too many scheduled edges");
        return;
    }
    i = S.edge_n;
    while (i > 0u && S.edge[i - 1u].t > t) {
        S.edge[i] = S.edge[i - 1u];
        i--;
    }
    S.edge[i].t = t;
    S.edge[i].pressed = pressed;
    S.edge_n++;
}

bool hw_button_queue_empty(void)
{
    return S.edge_n == 0u;
}

void hw_cut_power_at_flash_op(unsigned n, unsigned keep)
{
    S.cut_n = n;
    S.cut_keep = keep;
}

int hw_last_cut_op(void)
{
    return s_last_cut_op;
}

hw_outcome_t hw_outcome(void)
{
    return S.outcome;
}

void hw_log_clear(void)
{
    s_log_n = 0u;
}

uint32_t hw_log_count(void)
{
    return s_log_n;
}

const hw_wr_t *hw_log_at(uint32_t i)
{
    return &s_log[i];
}

int hw_log_find(uint32_t from, uint32_t addr, uint32_t mask, uint32_t want)
{
    uint32_t i;
    for (i = from; i < s_log_n; i++) {
        if (s_log[i].addr == addr && (s_log[i].value & mask) == want) {
            return (int)i;
        }
    }
    return -1;
}

unsigned hw_error_count(void)
{
    return s_err_n;
}

const char *hw_error_text(unsigned i)
{
    return i < ERR_MAX ? s_err[i] : "(more)";
}

void hw_errors_print(void)
{
    unsigned i;
    for (i = 0u; i < s_err_n && i < ERR_MAX; i++) {
        printf("      model: %s\n", s_err[i]);
    }
}

void hw_errors_clear(void)
{
    s_err_n = 0u;
}

const hw_stats_t *hw_stats(void)
{
    return &s_st;
}

void hw_stats_clear(void)
{
    memset(&s_st, 0, sizeof s_st);
}

uint32_t hw_peek(uint32_t addr)
{
    return reg_read(addr, true);
}
