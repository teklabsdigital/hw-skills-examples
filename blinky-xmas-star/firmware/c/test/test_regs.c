/*
 * test_regs.c - register-level host tests of src/target (board.c,
 * flash_store.c), compiled unchanged with -DHOST_REGTEST against the fake
 * peripherals in fake_hw.c. Every expected address, bit and value here is
 * written from RM0490 Rev 6 (section and page given in each check), not
 * taken from regs.h, so a wrong definition there fails a test.
 *
 *   build/regtests            run every case (each in its own process)
 *
 * Cortex-M0+ SysTick / NVIC addresses are from memory, not verified
 * (RM0490 does not describe them).
 */
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#include "board.h"
#include "led_encode.h"
#include "regtest.h"

unsigned rt_fail;
unsigned rt_pass;

/* Addresses, from RM0490 (Table 7 p49-51 and each register section). */
#define FLASH_ACR   0x40022000u     /* 4.7.1 p77  */
#define FLASH_KEYR  0x40022008u     /* 4.7.2 p78  */
#define FLASH_SR    0x40022010u     /* 4.7.4 p79  */
#define FLASH_CR    0x40022014u     /* 4.7.5 p81  */
#define RCC_CR      0x40021000u     /* 6.4.1 p133 */
#define RCC_CFGR    0x40021008u     /* 6.4.3 p136 */
#define RCC_IOPENR  0x40021034u     /* 6.4.12 p148 */
#define RCC_AHBENR  0x40021038u     /* 6.4.13 p148 */
#define RCC_APBENR1 0x4002103Cu     /* 6.4.14 p149 */
#define RCC_APBENR2 0x40021040u     /* 6.4.15 p151 */
#define GPIOA_MODER 0x50000000u     /* 8.5.1 p188 */
#define GPIOA_OTYPER 0x50000004u    /* 8.5.2 p189 */
#define GPIOA_OSPEEDR 0x50000008u   /* 8.5.3 p189 */
#define GPIOA_PUPDR 0x5000000Cu     /* 8.5.4 p189 */
#define GPIOA_ODR   0x50000014u     /* 8.5.6 */
#define GPIOA_BSRR  0x50000018u     /* 8.5.7 */
#define GPIOA_AFRL  0x50000020u     /* 8.5.9 p192 */
#define GPIOA_BRR   0x50000028u     /* 8.5.11 p194 */
#define SPI1_CR1    0x40013000u     /* 27.9.1 p876 */
#define SPI1_CR2    0x40013004u     /* 27.9.2 p878 */
#define SPI1_DR     0x4001300Cu     /* 27.9.4 p882 */
#define DMA1_IFCR   0x40020004u     /* 11.6.2 p234 */
#define DMA1_CCR1   0x40020008u     /* 11.6.3 p236 */
#define DMA1_CNDTR1 0x4002000Cu     /* 11.6.4 p238 */
#define DMA1_CPAR1  0x40020010u     /* 11.6.5 p239 */
#define DMA1_CMAR1  0x40020014u     /* 11.6.6 p240 */
#define DMAMUX_C0CR 0x40020800u     /* 12.6.1 p253 */
#define EXTI_RTSR1  0x40021800u     /* 14.5.1 p268 */
#define EXTI_FTSR1  0x40021804u     /* 14.5.2 p269 */
#define EXTI_RPR1   0x4002180Cu     /* 14.5.4 p270 */
#define EXTI_FPR1   0x40021810u     /* 14.5.5 p270 */
#define EXTI_EXTICR1 0x40021860u    /* 14.5.11 p273 */
#define EXTI_IMR1   0x40021880u     /* 14.5.12 p275 */
#define IWDG_KR     0x40003000u     /* 22.4.1 p635 */
#define IWDG_PR     0x40003004u     /* 22.4.2 p636 */
#define IWDG_RLR    0x40003008u     /* 22.4.3 p637 */
#define DBG_APB_FZ1 0x40015808u     /* 30.10.3 p1010 */
#define SYST_CSR    0xE000E010u     /* from memory, not verified */
#define SYST_RVR    0xE000E014u     /* from memory, not verified */
#define NVIC_ISER   0xE000E100u     /* from memory, not verified */
#define STORE_ADDR  0x08007000u     /* page 14, 4.3.1 Table 10 p57 */

#define MS HW_UNITS_PER_MS

void rt_boot(bool keep_flash)
{
    hw_outcome_t out;
    hw_power_on(keep_flash);
    hw_log_clear();
    hw_errors_clear();
    hw_stats_clear();
    HW_RUN(out, board_init());
    RT_CHECK(out == HW_OUT_NONE, "board_init outcome %d", (int)out);
}

static int first_write(uint32_t addr, uint32_t mask, uint32_t want)
{
    return hw_log_find(0u, addr, mask, want);
}

/* Index of the first write after `from` that changes the PA7 MODER field
 * to `mode`. */
static int pa7_mode_write(uint32_t from, uint32_t mode)
{
    return hw_log_find(from, GPIOA_MODER, 3u << 14, mode << 14);
}

/* ------------------------------------------------------------------------ */
static void t_clock(void)
{
    int acr;
    int hsi;
    rt_boot(false);
    acr = first_write(FLASH_ACR, 7u, 1u);
    hsi = first_write(RCC_CR, 7u << 11, 0u);
    /* RM0490 4.3.2 p59 and Table 14 p59: 1 wait state for HCLK above
     * 24 MHz, set before raising the clock. */
    RT_CHECK(acr >= 0 && hsi > acr, "ACR LATENCY=1 write #%d before HSIDIV=000 write #%d", acr, hsi);
    RT_CHECK((hw_peek(FLASH_ACR) & 7u) == 1u, "FLASH_ACR LATENCY = 001 (4.7.1 p77)");
    RT_CHECK((hw_peek(FLASH_ACR) & (1u << 8)) != 0u, "FLASH_ACR PRFTEN (bit 8) set (4.7.1 p78)");
    /* RCC_CR HSIDIV bits 13:11 = 000: HSISYS = HSI48 / 1 (6.4.1 p134). */
    RT_CHECK(((hw_peek(RCC_CR) >> 11) & 7u) == 0u, "RCC_CR HSIDIV = 000, got %u",
             (hw_peek(RCC_CR) >> 11) & 7u);
    RT_CHECK((hw_peek(RCC_CR) & (1u << 8)) != 0u, "RCC_CR HSION stays 1 (6.4.1 p134)");
    /* RCC_CFGR 0: SW = HSISYS, AHB and APB prescalers /1 (6.4.3 p136-139). */
    RT_CHECK(hw_peek(RCC_CFGR) == 0u, "RCC_CFGR = 0x%08X, expected 0", hw_peek(RCC_CFGR));
    RT_CHECK(hw_hclk_hz() == 48000000u, "HCLK = %u Hz", hw_hclk_hz());
    /* The model also flags raising HCLK above 24 MHz with 0 wait states,
     * and any access to a peripheral whose RCC clock is off. */
    RT_NO_MODEL_ERRORS();
}

static void t_gpio(void)
{
    int brr;
    int out;
    uint32_t i;
    bool pa12_touched = false;

    rt_boot(false);
    /* 8.5.1 p188: port A reset 0xEBFF FFFF (all analog, PA13/PA14 AF for
     * SWD). After init only PA0 (00 input) and PA7 (01 output) differ. */
    RT_CHECK(hw_peek(GPIOA_MODER) == 0xEBFF7FFCu, "MODER = 0x%08X, expected 0xEBFF7FFC",
             hw_peek(GPIOA_MODER));
    /* 8.5.4 p190: PUPDR reset 0x2400 0000; PA0 no pull (R601 is the pull-up). */
    RT_CHECK(hw_peek(GPIOA_PUPDR) == 0x24000000u, "PUPDR = 0x%08X", hw_peek(GPIOA_PUPDR));
    /* 8.5.3 p189: OSPEEDR reset 0x0C00 0000; PA7 field (15:14) = 01. */
    RT_CHECK(hw_peek(GPIOA_OSPEEDR) == 0x0C004000u, "OSPEEDR = 0x%08X", hw_peek(GPIOA_OSPEEDR));
    /* 8.5.2 p189: PA7 push-pull. */
    RT_CHECK((hw_peek(GPIOA_OTYPER) & (1u << 7)) == 0u, "OTYPER PA7 push-pull");
    /* 8.5.9 p192: AFSEL7 (31:28) = 0000, AF0 = SPI1_MOSI (instructions.md). */
    RT_CHECK((hw_peek(GPIOA_AFRL) >> 28) == 0u, "AFRL AFSEL7 = AF0");
    /* The PA7 latch is cleared (BRR, 8.5.11 p194) before PA7 becomes an
     * output, so it is first driven low. */
    brr = first_write(GPIOA_BRR, 1u << 7, 1u << 7);
    out = pa7_mode_write(0u, 1u);
    RT_CHECK(brr >= 0 && out > brr, "BRR bit 7 write #%d before PA7 output #%d", brr, out);
    /* PA7 gets AF mode only inside board_led_send (t_led_send). */
    RT_CHECK(pa7_mode_write(0u, 2u) < 0, "PA7 not in AF mode after init");
    /* PA12 is never driven low: its MODER field stays analog and no
     * output-latch register write touches bit 12. */
    for (i = 0u; i < hw_log_count(); i++) {
        const hw_wr_t *w = hw_log_at(i);
        if (w->addr == GPIOA_MODER && ((w->value >> 24) & 3u) != 3u) {
            pa12_touched = true;
        }
        if ((w->addr == GPIOA_ODR || w->addr == GPIOA_BRR) && (w->value & (1u << 12)) != 0u) {
            pa12_touched = true;
        }
        if (w->addr == GPIOA_BSRR && (w->value & ((1u << 12) | (1u << 28))) != 0u) {
            pa12_touched = true;
        }
    }
    RT_CHECK(!pa12_touched, "PA12 never leaves analog mode and is never driven");
    RT_CHECK((hw_peek(RCC_IOPENR) & 1u) != 0u, "RCC_IOPENR GPIOAEN (6.4.12 p148)");
    RT_CHECK((hw_peek(RCC_IOPENR) & ~1u) == 0u, "no other GPIO port clocked");
    RT_NO_MODEL_ERRORS();
}

static void t_spi_dma_config(void)
{
    rt_boot(false);
    /* 27.9.1 p876-878: BIDIMODE b15, BIDIOE b14 (transmit only), SSM b9,
     * SSI b8, BR[2:0] b5:3 = 010 (fPCLK / 8 = 6 MHz), MSTR b2; CPOL, CPHA,
     * LSBFIRST and SPE 0. */
    RT_CHECK(hw_peek(SPI1_CR1) == 0xC314u, "SPI1_CR1 = 0x%04X, expected 0xC314", hw_peek(SPI1_CR1));
    RT_CHECK(((hw_peek(SPI1_CR1) >> 3) & 7u) == 2u, "BR = 010: fPCLK/8");
    /* 27.9.2 p878-880: DS[3:0] b11:8 = 0111 (8 bit), FRXTH b12, TXDMAEN 0. */
    RT_CHECK(hw_peek(SPI1_CR2) == 0x1700u, "SPI1_CR2 = 0x%04X, expected 0x1700", hw_peek(SPI1_CR2));
    /* 11.6.3 p236-238: DIR b4 = 1 (memory to peripheral), MINC b7 = 1,
     * PSIZE b9:8 = 00 and MSIZE b11:10 = 00 (8 bit), PL b13:12 = 10,
     * CIRC b5 = 0, MEM2MEM b14 = 0, EN = 0 until a frame is sent. */
    RT_CHECK(hw_peek(DMA1_CCR1) == 0x2090u, "DMA1_CCR1 = 0x%04X, expected 0x2090", hw_peek(DMA1_CCR1));
    RT_CHECK(((hw_peek(DMA1_CCR1) >> 8) & 0xFu) == 0u, "PSIZE = MSIZE = 8 bit");
    RT_CHECK((hw_peek(DMA1_CCR1) & (1u << 7)) != 0u, "MINC set");
    /* 11.6.5 p239: peripheral address = SPI1_DR (27.9.4 p882). */
    RT_CHECK(hw_peek(DMA1_CPAR1) == SPI1_DR, "CPAR1 = 0x%08X", hw_peek(DMA1_CPAR1));
    /* 12.6.1 p253: DMAREQ_ID = 17 = SPI1 TX (12.3.2 Table 49 p245); SE
     * (b16) = 0, no synchronisation (ES0569 2.4.4). */
    RT_CHECK(hw_peek(DMAMUX_C0CR) == 17u, "DMAMUX_C0CR = 0x%08X, expected 17", hw_peek(DMAMUX_C0CR));
    RT_CHECK((hw_peek(RCC_APBENR2) & (1u << 12)) != 0u, "RCC_APBENR2 SPI1EN (6.4.15 p152)");
    RT_CHECK((hw_peek(RCC_AHBENR) & 1u) != 0u, "RCC_AHBENR DMA1EN (6.4.13 p149)");
    RT_NO_MODEL_ERRORS();
}

static void t_exti(void)
{
    int clr;
    int imr;
    rt_boot(false);
    /* 14.5.11 p273-274: EXTI0 source 0x00 = PA0. */
    RT_CHECK((hw_peek(EXTI_EXTICR1) & 0xFFu) == 0u, "EXTICR1 EXTI0 = PA");
    /* 14.5.1 / 14.5.2 p268-269: both edges on line 0. */
    RT_CHECK((hw_peek(EXTI_RTSR1) & 1u) != 0u, "RTSR1 line 0");
    RT_CHECK((hw_peek(EXTI_FTSR1) & 1u) != 0u, "FTSR1 line 0");
    /* 14.5.12 p275: line 0 unmasked, after its pending flags are cleared. */
    RT_CHECK((hw_peek(EXTI_IMR1) & 1u) != 0u, "IMR1 line 0");
    clr = first_write(EXTI_FPR1, 1u, 1u);
    imr = first_write(EXTI_IMR1, 1u, 1u);
    RT_CHECK(clr >= 0 && imr > clr, "FPR1 cleared (#%d) before unmasking (#%d)", clr, imr);
    RT_CHECK(first_write(EXTI_RPR1, 1u, 1u) >= 0, "RPR1 cleared");
    /* 13.3 Table 56 p260: EXTI0_1 is IRQ 5. */
    RT_CHECK((hw_peek(NVIC_ISER) & (1u << 5)) != 0u, "NVIC ISER bit 5");
    RT_NO_MODEL_ERRORS();
}

static void t_iwdg(void)
{
    static const uint32_t want_addr[5] = { IWDG_KR, IWDG_KR, IWDG_PR, IWDG_RLR, IWDG_KR };
    static const uint32_t want_val[5] = { 0xCCCCu, 0x5555u, 2u, 0x3FFu, 0xAAAAu };
    uint32_t i;
    unsigned k = 0u;
    bool order_ok = true;
    uint64_t tmo;
    int dbgen;
    int fz;

    rt_boot(false);
    /* 22.3.1 p633: 0xCCCC starts, 0xAAAA refreshes; 22.3.4 p634: 0x5555
     * opens PR and RLR; 22.4.2 p636: PR = 010 is /16; 22.4.3 p637: RLR. */
    for (i = 0u; i < hw_log_count() && k < 5u; i++) {
        const hw_wr_t *w = hw_log_at(i);
        if (w->addr >= IWDG_KR && w->addr <= IWDG_KR + 0x0Cu) {
            if (w->addr != want_addr[k] || w->value != want_val[k]) {
                order_ok = false;
                printf("    IWDG write %u: 0x%08X = 0x%X, expected 0x%08X = 0x%X\n", k,
                       w->addr, w->value, want_addr[k], want_val[k]);
            }
            k++;
        }
    }
    RT_CHECK(k == 5u && order_ok, "IWDG writes in order CCCC, 5555, PR=2, RLR=3FF, AAAA");
    /* Timeout at the fastest LSI, 34 kHz (DS13866 Table 41 p55):
     * 1024 x 16 / 34 kHz = 482 ms. Longest wait in the code: a page erase,
     * 40 ms max (DS13866 Table 42 p55); idle wake-ups every 100 ms. */
    tmo = hw_wdg_timeout_min();
    RT_CHECK(tmo >= 481u * MS && tmo <= 482u * MS, "timeout %.1f ms", (double)tmo / (double)MS);
    RT_CHECK(tmo > 10u * 40u * MS, "timeout over ten page erases");
    /* 30.10.3 p1011: DBG_IWDG_STOP (bit 12), after DBGEN (6.4.14 p150). */
    dbgen = first_write(RCC_APBENR1, 1u << 27, 1u << 27);
    fz = first_write(DBG_APB_FZ1, 1u << 12, 1u << 12);
    RT_CHECK(dbgen >= 0 && fz > dbgen, "DBGEN #%d before DBG_IWDG_STOP #%d", dbgen, fz);
    RT_NO_MODEL_ERRORS();
}

static void t_systick(void)
{
    hw_outcome_t out;
    uint32_t m0;
    volatile uint32_t m1 = 0u;
    rt_boot(false);
    /* From memory, not verified: RVR = cycles - 1, CSR = CLKSOURCE |
     * TICKINT | ENABLE. 48 MHz / 48000 = 1 kHz. */
    RT_CHECK(hw_peek(SYST_RVR) == 47999u, "SYST_RVR = %u", hw_peek(SYST_RVR));
    RT_CHECK((hw_peek(SYST_CSR) & 7u) == 7u, "SYST_CSR = 0x%X", hw_peek(SYST_CSR));
    /* Measure over 400 ms (nothing refreshes the watchdog here, and it
     * would reset the chip after 482 ms). */
    hw_stats_clear();
    m0 = board_millis();
    HW_RUN(out, (hw_run_for_ms(400u), m1 = board_millis()));
    RT_CHECK(out == HW_OUT_NONE, "outcome %d", (int)out);
    RT_CHECK(hw_stats()->systicks >= 399u && hw_stats()->systicks <= 401u,
             "%llu SysTick interrupts in 400 ms", (unsigned long long)hw_stats()->systicks);
    RT_CHECK(m1 - m0 >= 399u && m1 - m0 <= 401u, "board_millis advanced %u ms in 400 ms", m1 - m0);
    RT_NO_MODEL_ERRORS();
}

/* ---- frames ------------------------------------------------------------- */
static hw_frame_t s_frames[4];
static unsigned s_nframes;

static void grab_frame(const hw_frame_t *f)
{
    if (s_nframes < 4u) {
        s_frames[s_nframes] = *f;
    }
    s_nframes++;
}

static void make_frame(uint8_t *buf, uint8_t level)
{
    rgb_t leds[NUM_LEDS];
    unsigned i;
    for (i = 0u; i < NUM_LEDS; i++) {
        leds[i] = rgb((uint8_t)(i * 5u), (uint8_t)(255u - i * 5u), (uint8_t)(i * 37u));
    }
    led_encode_frame(leds, level, buf);
}

static void t_led_send(void)
{
    static uint8_t buf[WS_FRAME_BYTES];
    hw_outcome_t out;
    int ifcr;
    int en;
    int txdmaen;
    int spe;
    int af;
    int back;
    int en_off;
    int spe_off;
    int dma_off;
    uint32_t i;
    bool cgif = false;

    rt_boot(false);
    make_frame(buf, BRIGHT_MAX);
    hw_frame_cb = grab_frame;
    s_nframes = 0u;
    hw_log_clear();
    HW_RUN(out, board_led_send(buf, WS_FRAME_BYTES));
    RT_CHECK(out == HW_OUT_NONE, "outcome %d", (int)out);
    RT_CHECK(s_nframes == 1u, "%u frames on the line", s_nframes);
    if (s_nframes >= 1u) {
        const hw_frame_t *f = &s_frames[0];
        RT_CHECK(f->len == WS_FRAME_BYTES && memcmp(f->bytes, buf, WS_FRAME_BYTES) == 0,
                 "line carries the encoded frame byte for byte (%u bytes)", f->len);
        /* fPCLK / 8 at 48 MHz: 8 HSI48 cycles per bit = 6 Mbit/s. */
        RT_CHECK(f->bit_units == 8u && f->hclk_hz == 48000000u,
                 "bit time %llu cycles of 48 MHz", (unsigned long long)f->bit_units);
    }
    /* Order of the writes (RM0490 27.5.9 p845; ES0569 2.3.1 for IFCR). */
    ifcr = hw_log_find(0u, DMA1_IFCR, 0xFu, 0xEu);
    en = hw_log_find(0u, DMA1_CCR1, 1u, 1u);
    txdmaen = hw_log_find(0u, SPI1_CR2, 2u, 2u);
    spe = hw_log_find(0u, SPI1_CR1, 1u << 6, 1u << 6);
    af = pa7_mode_write(0u, 2u);
    back = af >= 0 ? pa7_mode_write((uint32_t)af, 1u) : -1;
    dma_off = back >= 0 ? hw_log_find((uint32_t)back, DMA1_CCR1, 1u, 0u) : -1;
    spe_off = back >= 0 ? hw_log_find((uint32_t)back, SPI1_CR1, 1u << 6, 0u) : -1;
    en_off = back >= 0 ? hw_log_find((uint32_t)back, SPI1_CR2, 2u, 0u) : -1;
    RT_CHECK(ifcr >= 0 && en > ifcr, "flags cleared (#%d) before the channel is enabled (#%d)", ifcr, en);
    RT_CHECK(hw_log_find(0u, DMA1_CMAR1, 0u, 0u) < en && hw_log_find(0u, DMA1_CNDTR1, 0xFFFFu,
             WS_FRAME_BYTES) >= 0, "CMAR1 and CNDTR1 = %u set before EN", WS_FRAME_BYTES);
    RT_CHECK(en >= 0 && txdmaen > en && spe > txdmaen,
             "DMA EN #%d, then TXDMAEN #%d, then SPE #%d", en, txdmaen, spe);
    RT_CHECK(af > spe, "PA7 to AF (#%d) after SPE (#%d), inside the zero prefix", af, spe);
    RT_CHECK(back > af && dma_off > back && spe_off > dma_off && en_off > spe_off,
             "after the frame: PA7 output #%d, DMA off #%d, SPE off #%d, TXDMAEN off #%d",
             back, dma_off, spe_off, en_off);
    if (s_nframes >= 1u && spe_off >= 0 && back >= 0) {
        RT_CHECK(hw_log_at((uint32_t)back)->t >= s_frames[0].t_end,
                 "PA7 leaves AF only after the last bit");
        RT_CHECK(hw_log_at((uint32_t)spe_off)->t >= s_frames[0].t_end,
                 "SPE cleared after BSY = 0 and TXE = 1 (ES0569 2.10.1)");
    }
    for (i = 0u; i < hw_log_count(); i++) {
        if (hw_log_at(i)->addr == DMA1_IFCR && (hw_log_at(i)->value & 1u) != 0u) {
            cgif = true;
        }
    }
    RT_CHECK(!cgif, "CGIF1 never used; HTIF/TCIF/TEIF cleared one by one (ES0569 2.3.1)");
    RT_CHECK(((hw_peek(GPIOA_MODER) >> 14) & 3u) == 1u, "PA7 back to output, latch low");
    RT_CHECK((hw_peek(SPI1_CR1) & (1u << 6)) == 0u, "SPI off between frames");
    RT_NO_MODEL_ERRORS();
    hw_frame_cb = NULL;
}

static void t_led_gap(void)
{
    static uint8_t buf[WS_FRAME_BYTES];
    hw_outcome_t out;
    rt_boot(false);
    make_frame(buf, BRIGHT_LOW);
    hw_stats_clear();
    HW_RUN(out, (board_led_send(buf, WS_FRAME_BYTES), board_led_send(buf, WS_FRAME_BYTES),
                 board_led_send(buf, WS_FRAME_BYTES)));
    RT_CHECK(out == HW_OUT_NONE, "outcome %d", (int)out);
    RT_CHECK(hw_stats()->frames == 3u, "3 frames");
    /* Back-to-back sends still leave the line low for >= 1 ms between
     * frames (WS_MIN_RESET_US; SK6805 needs much less). */
    RT_CHECK(hw_stats()->min_low_gap >= 1000u * HW_UNITS_PER_US,
             "low gap %.1f us", (double)hw_stats()->min_low_gap / (double)HW_UNITS_PER_US);
    RT_NO_MODEL_ERRORS();
}

/* ---- flash -------------------------------------------------------------- */
static void t_flash_program(void)
{
    const store_flash_t *fl;
    hw_outcome_t out;
    volatile bool ok = false;
    int k1;
    int k2;
    int pg;
    int w0;
    int w1;
    int pg_off;
    int lock;
    const uint8_t *m;
    static const uint8_t want[8] = { 0x44, 0x33, 0x22, 0x11, 0x88, 0x77, 0x66, 0x55 };

    rt_boot(false);
    fl = board_store_flash();
    RT_CHECK(fl->base == hw_flash() + 0x7000u, "store base is 0x08007000 (page 14)");
    RT_CHECK(fl->page_size == 2048u, "2 KB pages (4.2 p56)");
    hw_log_clear();
    HW_RUN(out, ok = fl->program64(fl->ctx, 8u, 0x11223344u, 0x55667788u));
    RT_CHECK(out == HW_OUT_NONE && ok, "program64 returned %d, outcome %d", (int)ok, (int)out);
    /* 4.3.4 p60: KEY1 0x4567 0123 then KEY2 0xCDEF 89AB. */
    k1 = hw_log_find(0u, FLASH_KEYR, 0xFFFFFFFFu, 0x45670123u);
    k2 = hw_log_find(0u, FLASH_KEYR, 0xFFFFFFFFu, 0xCDEF89ABu);
    /* 4.3.6 p62-63: PG (bit 0), two 32-bit writes to one double word,
     * lower address first, wait BSY1, clear PG. */
    pg = hw_log_find(0u, FLASH_CR, 1u, 1u);
    w0 = hw_log_find(0u, STORE_ADDR + 8u, 0u, 0u);
    w1 = hw_log_find(0u, STORE_ADDR + 12u, 0u, 0u);
    pg_off = w1 >= 0 ? hw_log_find((uint32_t)w1, FLASH_CR, 1u, 0u) : -1;
    lock = pg_off >= 0 ? hw_log_find((uint32_t)pg_off, FLASH_CR, 1u << 31, 1u << 31) : -1;
    RT_CHECK(k1 >= 0 && k2 == k1 + 1, "keys KEY1 #%d then KEY2 #%d", k1, k2);
    RT_CHECK(pg > k2 && w0 > pg && w1 == w0 + 1, "PG #%d, word 0 #%d, word 1 #%d", pg, w0, w1);
    RT_CHECK(w0 >= 0 && hw_log_at((uint32_t)w0)->value == 0x11223344u, "low word first");
    RT_CHECK(pg_off > w1 && lock > pg_off, "PG cleared #%d, then LOCK #%d", pg_off, lock);
    m = hw_flash() + 0x7008u;
    RT_CHECK(memcmp(m, want, 8u) == 0, "double word in flash");
    /* A second program of the same double word fails (PROGERR, 4.7.4 p80). */
    HW_RUN(out, ok = fl->program64(fl->ctx, 8u, 0u, 0u));
    RT_CHECK(out == HW_OUT_NONE && !ok, "reprogram of a used double word reports failure");
    hw_errors_clear();
    /* Out of range and misaligned offsets are refused without a write. */
    hw_log_clear();
    HW_RUN(out, ok = fl->program64(fl->ctx, 4096u, 1u, 2u));
    RT_CHECK(!ok && hw_log_count() == 0u, "offset 4096 refused, %u writes", hw_log_count());
    HW_RUN(out, ok = fl->program64(fl->ctx, 3u, 1u, 2u));
    RT_CHECK(!ok && hw_log_count() == 0u, "offset 3 refused");
    hw_set_faults(HW_F_FLASH_PROGERR);
    HW_RUN(out, ok = fl->program64(fl->ctx, 16u, 1u, 2u));
    RT_CHECK(out == HW_OUT_NONE && !ok, "PROGERR reported as failure");
    RT_NO_MODEL_ERRORS();
}

static void t_flash_erase(void)
{
    const store_flash_t *fl;
    hw_outcome_t out;
    volatile bool ok = false;
    int per;
    int strt;
    int r0;
    int r1;
    uint32_t i;
    bool blank = true;
    uint64_t t0;

    rt_boot(false);
    fl = board_store_flash();
    HW_RUN(out, ok = fl->program64(fl->ctx, 2048u + 64u, 0u, 0u));
    hw_log_clear();
    t0 = hw_now();
    HW_RUN(out, ok = fl->erase_page(fl->ctx, 1u));
    RT_CHECK(out == HW_OUT_NONE && ok, "erase page 1 of the store: %d, outcome %d", (int)ok, (int)out);
    /* 4.3.5 p61: PER (bit 1) with PNB (bits 9:3) = 15, then STRT (bit 16). */
    per = hw_log_find(0u, FLASH_CR, (1u << 1) | (0x7Fu << 3), (1u << 1) | (15u << 3));
    strt = hw_log_find(0u, FLASH_CR, (1u << 16) | (0x7Fu << 3), (1u << 16) | (15u << 3));
    RT_CHECK(per >= 0 && strt > per, "PER+PNB=15 #%d then STRT #%d", per, strt);
    r0 = hw_log_find(0u, IWDG_KR, 0xFFFFu, 0xAAAAu);
    r1 = strt >= 0 ? hw_log_find((uint32_t)strt, IWDG_KR, 0xFFFFu, 0xAAAAu) : -1;
    RT_CHECK(r0 >= 0 && r0 < per && r1 > strt, "watchdog refreshed before (#%d) and after (#%d)", r0, r1);
    for (i = 0u; i < 2048u; i++) {
        if (hw_flash()[0x7800u + i] != 0xFFu) {
            blank = false;
        }
    }
    RT_CHECK(blank, "page 15 erased");
    RT_CHECK(hw_now() - t0 >= 40u * MS, "erase waited for BSY (40 ms in the model)");
    HW_RUN(out, ok = fl->erase_page(fl->ctx, 0u));
    RT_CHECK(ok && hw_log_find(0u, FLASH_CR, (1u << 16) | (0x7Fu << 3), (1u << 16) | (14u << 3)) >= 0,
             "store page 0 is flash page 14");
    hw_log_clear();
    HW_RUN(out, ok = fl->erase_page(fl->ctx, 2u));
    RT_CHECK(!ok && hw_log_count() == 0u, "store page 2 refused without any write");
    RT_CHECK((hw_stats()->erase_pages & ~((1u << 14) | (1u << 15))) == 0u, "only pages 14 and 15 erased");
    RT_NO_MODEL_ERRORS();
}

static void t_store_driver(void)
{
    const store_flash_t *fl;
    store_t st;
    store_t st2;
    uint8_t payload = 0u;
    hw_outcome_t out;
    volatile unsigned ok_count = 0u;
    unsigned i;

    rt_boot(false);
    fl = board_store_flash();
    HW_RUN(out, (void)store_init(&st, fl, &payload));
    hw_stats_clear();
    HW_RUN(out, {
        for (i = 0u; i < 700u; i++) {
            board_watchdog_refresh();           /* as the main loop does */
            if (store_save(&st, (uint8_t)((i % 11u) | ((i % 4u) << 4)), true)) {
                ok_count++;
            }
        }
    });
    RT_CHECK(out == HW_OUT_NONE, "outcome %d", (int)out);
    RT_CHECK(ok_count == 700u, "%u of 700 saves through the register driver", ok_count);
    RT_CHECK(hw_stats()->flash_erases >= 2u, "%llu erases", (unsigned long long)hw_stats()->flash_erases);
    RT_CHECK((hw_stats()->erase_pages & ~((1u << 14) | (1u << 15))) == 0u, "only pages 14 and 15 erased");
    RT_CHECK(store_init(&st2, fl, &payload) && payload == (uint8_t)((699u % 11u) | ((699u % 4u) << 4)),
             "fresh read gives the last save (0x%02X)", payload);
    RT_NO_MODEL_ERRORS();
}

/* ---- button edges ------------------------------------------------------- */
static void t_edges(void)
{
    hw_outcome_t out;
    board_edge_t e1;
    board_edge_t e2;
    uint64_t t;
    bool have1;
    bool have2;

    rt_boot(false);
    t = hw_now();
    hw_button_at(t + 10u * MS + MS / 2u, true);
    hw_button_at(t + 310u * MS + MS / 2u, false);
    HW_RUN(out, hw_run_for_ms(400u));
    RT_CHECK(out == HW_OUT_NONE, "outcome %d", (int)out);
    have1 = board_button_peek(&e1);
    board_button_pop();
    have2 = board_button_peek(&e2);
    board_button_pop();
    RT_CHECK(have1 && e1.pressed && have2 && !e2.pressed, "press then release queued");
    RT_CHECK(e2.t_ms - e1.t_ms == 300u, "stamps 300 ms apart: %u", e2.t_ms - e1.t_ms);
    RT_CHECK(!board_button_peek(&e1), "queue empty");

    /* Both edges while interrupts are held off: the ISR sees both pending
     * flags and orders them from the pin level. */
    cpu_irq_disable();
    t = hw_now();
    hw_button_at(t + 2u * MS, true);
    hw_button_at(t + 4u * MS, false);
    HW_RUN(out, hw_run_for_ms(10u));
    cpu_irq_enable();
    have1 = board_button_peek(&e1);
    board_button_pop();
    have2 = board_button_peek(&e2);
    board_button_pop();
    RT_CHECK(have1 && e1.pressed && have2 && !e2.pressed, "pin high: press then release");
    cpu_irq_disable();
    hw_button_at(hw_now() + 2u * MS, true);
    HW_RUN(out, hw_run_for_ms(3u));
    cpu_irq_enable();
    board_button_pop();                 /* the lone press */
    cpu_irq_disable();
    t = hw_now();
    hw_button_at(t + 2u * MS, false);
    hw_button_at(t + 4u * MS, true);
    HW_RUN(out, hw_run_for_ms(10u));
    cpu_irq_enable();
    have1 = board_button_peek(&e1);
    board_button_pop();
    have2 = board_button_peek(&e2);
    board_button_pop();
    RT_CHECK(have1 && !e1.pressed && have2 && e2.pressed, "pin low: release then press");
    RT_NO_MODEL_ERRORS();
}

/* ---- sleep idle --------------------------------------------------------- */
static void t_idle(void)
{
    hw_outcome_t out;
    uint32_t m0;
    uint32_t m1;
    board_edge_t e;
    int slow;
    int rvr;

    rt_boot(false);
    m0 = board_millis();
    hw_button_at(hw_now() + 3000u * MS + MS / 2u, true);
    hw_log_clear();
    hw_stats_clear();
    hw_set_time_limit_ms(10000u);
    HW_RUN(out, board_idle_until_button());
    hw_set_time_limit_ms(0u);
    m1 = board_millis();
    RT_CHECK(out == HW_OUT_NONE, "idle returned on the press (outcome %d)", (int)out);
    /* 6.4.1 p134: HSIDIV = 110 (/64): HCLK 750 kHz while idle. */
    slow = hw_log_find(0u, RCC_CR, 7u << 11, 6u << 11);
    rvr = hw_log_find(0u, SYST_RVR, 0xFFFFFFu, 74999u);
    RT_CHECK(slow >= 0 && rvr > slow, "HSIDIV /64 (#%d) then SysTick 100 ms (RVR 74999, #%d)", slow, rvr);
    RT_CHECK(hw_stats()->slow_clock_units >= 2900u * MS, "%.0f ms at 750 kHz",
             (double)hw_stats()->slow_clock_units / (double)MS);
    RT_CHECK(hw_stats()->systicks <= 40u, "%llu SysTick wake-ups in 3 s",
             (unsigned long long)hw_stats()->systicks);
    RT_CHECK(hw_stats()->wdg_max_gap <= 101u * MS, "watchdog refreshed every %.1f ms at most",
             (double)hw_stats()->wdg_max_gap / (double)MS);
    RT_CHECK(m1 - m0 >= 2999u && m1 - m0 <= 3001u, "millis moved %u ms (no step back or lost time)",
             m1 - m0);
    RT_CHECK(((hw_peek(RCC_CR) >> 11) & 7u) == 0u && hw_peek(SYST_RVR) == 47999u,
             "back to 48 MHz and a 1 ms tick");
    RT_CHECK(board_button_peek(&e) && e.pressed, "the press is queued for the main loop");
    /* Button already down: return at once, clock untouched. */
    hw_log_clear();
    HW_RUN(out, board_idle_until_button());
    RT_CHECK(out == HW_OUT_NONE && hw_log_find(0u, RCC_CR, 0u, 0u) < 0,
             "no idle while an edge is queued");
    RT_NO_MODEL_ERRORS();
}

/* ---- every wait ends ---------------------------------------------------- */
typedef struct {
    const char *what;
    uint32_t fault;
    int op;                 /* 0 init, 1 led send, 2 program, 3 erase, 4 save */
} hang_case_t;

static void t_hangs(void)
{
    static const hang_case_t cases[] = {
        { "IWDG_SR never clears, in board_init",      HW_F_IWDG_SR_STUCK,   0 },
        { "HSIRDY never set, in board_init",          HW_F_HSIRDY_NEVER,    0 },
        { "FLASH_ACR LATENCY never reads back",       HW_F_ACR_READBACK,    0 },
        { "SysTick dead, in board_led_send",          HW_F_SYSTICK_DEAD,    1 },
        { "DMA never completes (no TCIF)",            HW_F_DMA_NO_TC,       1 },
        { "SPI BSY stuck",                            HW_F_SPI_BSY_STUCK,   1 },
        { "SPI TXE never set",                        HW_F_SPI_TXE_NEVER,   1 },
        { "SPI FTLVL stuck",                          HW_F_SPI_FTLVL_STUCK, 1 },
        { "FLASH BSY1 stuck, program",                HW_F_FLASH_BSY_STUCK, 2 },
        { "FLASH BSY1 stuck, erase",                  HW_F_FLASH_BSY_STUCK, 3 },
        { "FLASH BSY1 stuck, store_save (4 tries)",   HW_F_FLASH_BSY_STUCK, 4 },
        { "PROGERR on every program, store_save",     HW_F_FLASH_PROGERR,   4 },
    };
    static const char *names[] = { "returned", "watchdog reset", "power cut",
                                   "HUNG (time limit)", "HUNG (WFI, no wake-up)" };
    static uint8_t buf[WS_FRAME_BYTES];
    unsigned i;

    make_frame(buf, BRIGHT_LOW);
    for (i = 0u; i < sizeof cases / sizeof cases[0]; i++) {
        const hang_case_t *c = &cases[i];
        hw_outcome_t out = HW_OUT_NONE;
        uint64_t t0;
        store_t st;
        uint8_t p;

        hw_power_on(false);
        hw_errors_clear();
        if (c->op != 0) {
            HW_RUN(out, board_init());
        }
        if (c->op == 4) {
            HW_RUN(out, (void)store_init(&st, board_store_flash(), &p));
        }
        hw_set_faults(c->fault);
        hw_set_time_limit_ms(5000u);
        t0 = hw_now();
        switch (c->op) {
        case 0:
            HW_RUN(out, board_init());
            break;
        case 1:
            HW_RUN(out, board_led_send(buf, WS_FRAME_BYTES));
            break;
        case 2:
            HW_RUN(out, (void)board_store_flash()->program64(0, 0u, 1u, 2u));
            break;
        case 3:
            HW_RUN(out, (void)board_store_flash()->erase_page(0, 0u));
            break;
        default:
            HW_RUN(out, (void)store_save(&st, 0x31u, true));
            break;
        }
        printf("      %-42s -> %-15s after %7.1f ms\n", c->what, names[out],
               (double)(hw_now() - t0) / (double)MS);
        RT_CHECK(out == HW_OUT_NONE || out == HW_OUT_WDG_RESET,
                 "%s: the wait neither gave up nor was caught by the watchdog", c->what);
    }
}

/* ---- startup ------------------------------------------------------------ */
static void t_startup_sram_read(void)
{
    FILE *f = fopen("src/target/startup.s", "r");
    char line[256];
    bool in_reset = false;
    int n = 0;
    char first[2][64];

    RT_CHECK(f != NULL, "open src/target/startup.s (run from firmware/c)");
    if (f == NULL) {
        return;
    }
    while (fgets(line, sizeof line, f) != NULL && n < 2) {
        char *s = line;
        char *c;
        while (*s == ' ' || *s == '\t') {
            s++;
        }
        if (strncmp(s, "Reset_Handler:", 14) == 0) {
            in_reset = true;
            continue;
        }
        if (!in_reset || *s == '/' || *s == '*' || *s == '\n') {
            continue;
        }
        c = strstr(s, "/*");
        if (c != NULL) {
            *c = '\0';
        }
        while (strlen(s) > 0u && (s[strlen(s) - 1u] == '\n' || s[strlen(s) - 1u] == ' ')) {
            s[strlen(s) - 1u] = '\0';
        }
        if (*s == '\0') {
            continue;
        }
        snprintf(first[n], sizeof first[n], "%s", s);
        n++;
    }
    fclose(f);
    /* Errata ES0569 2.2.5 p5: a dummy SRAM read before any other SRAM
     * access after reset. The first two instructions of Reset_Handler. */
    RT_CHECK(n == 2 && strcmp(first[0], "ldr  r0, =0x20000000") == 0 &&
             strcmp(first[1], "ldr  r1, [r0]") == 0,
             "Reset_Handler starts with the dummy SRAM read: '%s' / '%s'",
             n > 0 ? first[0] : "", n > 1 ? first[1] : "");
}

/* ------------------------------------------------------------------------ */
static const rt_case_t s_cases[] = {
    { "clock: wait state before 48 MHz, final RCC (RM 4.3.2, 6.4.1, 6.4.3)", t_clock },
    { "GPIO: PA0 input no pull, PA7 out speed 01 AF0, rest analog, PA12 (RM 8.5)", t_gpio },
    { "SPI1 PCLK/8 master TX-only, DMA1 ch1, DMAMUX 17 (RM 27.9, 11.6, 12.6)", t_spi_dma_config },
    { "EXTI0 from PA0, both edges, IRQ 5 (RM 14.5, 13.3)", t_exti },
    { "IWDG keys CCCC 5555 PR RLR AAAA, 482 ms, debug freeze (RM 22, 30.10)", t_iwdg },
    { "SysTick 1 kHz", t_systick },
    { "LED frame: DMA/SPI enable order, AF0 window, disable order (RM 27.5.9)", t_led_send },
    { "LED frame: >= 1 ms low between frames", t_led_gap },
    { "flash program: keys, PG, 64-bit write, lock (RM 4.3.4, 4.3.6)", t_flash_program },
    { "flash erase: PER, PNB 14/15 only, STRT, watchdog (RM 4.3.5)", t_flash_erase },
    { "store over the register driver: 700 saves, pages 14/15 only", t_store_driver },
    { "button EXTI: stamps, both-edges order", t_edges },
    { "sleep idle: 750 kHz, 100 ms SysTick, watchdog fed, wakes on press", t_idle },
    { "every wait gives up or is caught by the watchdog", t_hangs },
    { "startup: dummy SRAM read first (ES0569 2.2.5)", t_startup_sram_read },
};

static unsigned run_case(const rt_case_t *c, unsigned *pass_total)
{
    pid_t pid;
    int status = 0;
    int pipefd[2];
    unsigned counts[2] = { 0u, 1u };

    fflush(stdout);
    if (pipe(pipefd) != 0) {
        perror("pipe");
        exit(2);
    }
    pid = fork();
    if (pid == 0) {
        close(pipefd[0]);
        rt_fail = 0u;
        rt_pass = 0u;
        c->fn();
        counts[0] = rt_pass;
        counts[1] = rt_fail;
        if (write(pipefd[1], counts, sizeof counts) != (ssize_t)sizeof counts) {
            exit(3);
        }
        fflush(stdout);
        exit(rt_fail == 0u ? 0 : 1);
    }
    close(pipefd[1]);
    if (read(pipefd[0], counts, sizeof counts) != (ssize_t)sizeof counts) {
        counts[0] = 0u;
        counts[1] = 1u;
    }
    close(pipefd[0]);
    (void)waitpid(pid, &status, 0);
    if (!WIFEXITED(status) || (WEXITSTATUS(status) != 0 && counts[1] == 0u)) {
        counts[1] = counts[1] == 0u ? 1u : counts[1];
        printf("    (process ended abnormally, status 0x%X)\n", (unsigned)status);
    }
    printf("  %-78s %s (%u checks)\n", c->name, counts[1] == 0u ? "ok" : "FAILED",
           counts[0] + counts[1]);
    *pass_total += counts[0];
    return counts[1];
}

int main(void)
{
    unsigned fails = 0u;
    unsigned passes = 0u;
    unsigned i;

    setvbuf(stdout, NULL, _IOLBF, 0);
    printf("Register-level tests (src/target on the fake peripherals)\n");
    for (i = 0u; i < sizeof s_cases / sizeof s_cases[0]; i++) {
        fails += run_case(&s_cases[i], &passes);
    }
    printf("End-to-end tests (real main loop on the fake peripherals)\n");
    rt_e2e_setup();
    for (i = 0u; i < rt_e2e_count; i++) {
        fails += run_case(&rt_e2e_cases[i], &passes);
    }
    printf("\nREGISTER/E2E TESTS: %u checks passed, %u failed\n", passes, fails);
    return fails == 0u ? 0 : 1;
}
