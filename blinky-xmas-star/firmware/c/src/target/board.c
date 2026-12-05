/*
 * board.c - clocks, watchdog, GPIO, SPI1 + DMA, EXTI, SysTick and the
 * low-power idle. Bare-metal register code; see regs.h for the RM0490
 * references of every register and bit used.
 *
 * Built with Arm GNU Toolchain 15.3.rel2 and tested on the host against a
 * model of the peripherals (test/test_regs.c, test/test_e2e.c); not yet run
 * on hardware.
 */
#include "board.h"
#include "config.h"
#include "regs.h"

#define HCLK_HZ           48000000u   /* HSI48 / 1                         */
#define IDLE_HCLK_HZ        750000u   /* HSI48 / 64 while idling in sleep  */
#define IDLE_TICK_MS           100u   /* wake-up period while idling       */

/* Watchdog: LSI / 16, reload 0x3FF -> 1024 counts.
 * At 32 kHz that is 512 ms (DS13866 Table 59 p71: /16 gives 0.5 ms per
 * count). LSI is 29.5 to 34 kHz over voltage and temperature (DS13866
 * Table 41 p55), so the timeout is 482 ms to 555 ms. The longest thing
 * the firmware waits for is a 2 KB page erase, 40 ms max (DS13866 Table 42
 * p55); the watchdog is also refreshed just before and after each erase. */
#define IWDG_RELOAD          0x3FFu

/* Guard for busy-waits: far longer than a frame (about 77 000 cycles). */
#define SPIN_GUARD        2000000u

/* ------------------------------------------------------------------------ */
/* Millisecond tick (SysTick)                                                */
/* ------------------------------------------------------------------------ */
static volatile uint32_t s_ms;
static volatile uint32_t s_tick_step = 1u;        /* ms per SysTick       */
static volatile uint32_t s_tick_reload = HCLK_HZ / 1000u - 1u;

void SysTick_Handler(void);
void EXTI0_1_IRQHandler(void);

void SysTick_Handler(void)
{
    s_ms += s_tick_step;
}

/* Call with interrupts disabled (or before they are enabled). */
static void tick_configure(uint32_t reload, uint32_t step_ms)
{
    /* Keep the part of the current tick already elapsed, so time never
     * steps backwards when the tick period changes. */
    s_ms = board_millis();
    REG_WR(SYST_CSR, 0u);
    REG_WR(SYST_RVR, reload);
    REG_WR(SYST_CVR, 0u);
    s_tick_reload = reload;
    s_tick_step = step_ms;
    REG_WR(SYST_CSR, SYST_CSR_CLKSOURCE | SYST_CSR_TICKINT | SYST_CSR_ENABLE);
}

uint32_t board_millis(void)
{
    uint32_t ms1;
    uint32_t ms2;
    uint32_t cvr;

    do {
        ms1 = s_ms;
        cvr = REG_RD(SYST_CVR);
        ms2 = s_ms;
    } while (ms1 != ms2);
    if (cvr > s_tick_reload) {
        return ms1;                     /* SysTick not yet configured */
    }
    /* Part of the current tick (0 in 1 ms mode, 0..99 ms while idling). */
    return ms1 + ((s_tick_reload - cvr) * s_tick_step) / (s_tick_reload + 1u);
}

/* ------------------------------------------------------------------------ */
/* Button edge queue, filled by the EXTI interrupt                           */
/* ------------------------------------------------------------------------ */
#define EDGE_QUEUE 8u
static board_edge_t s_edges[EDGE_QUEUE];
static volatile uint32_t s_edge_head;   /* written by the ISR  */
static volatile uint32_t s_edge_tail;   /* written by main     */

static void edge_push(uint32_t t, bool pressed)
{
    uint32_t head = s_edge_head;
    if (head - s_edge_tail >= EDGE_QUEUE) {
        return;                         /* full: drop (cannot happen at human speed) */
    }
    s_edges[head % EDGE_QUEUE].t_ms = t;
    s_edges[head % EDGE_QUEUE].pressed = pressed;
    s_edge_head = head + 1u;
}

void EXTI0_1_IRQHandler(void)
{
    uint32_t t = board_millis();
    uint32_t fell = REG_RD(EXTI_FPR1) & EXTI_LINE0;
    uint32_t rose = REG_RD(EXTI_RPR1) & EXTI_LINE0;

    REG_WR(EXTI_FPR1, fell);            /* write 1 to clear, 14.5.5 p271 */
    REG_WR(EXTI_RPR1, rose);            /* 14.5.4 p270 */

    if (fell != 0u && rose != 0u) {
        /* Both edges while the interrupt was held off (for example
         * during a flash erase): the pin level tells the order. */
        if ((REG_RD(GPIOA_IDR) & (1u << PIN_BTN)) != 0u) {
            edge_push(t, true);         /* pressed, then released */
            edge_push(t, false);
        } else {
            edge_push(t, false);        /* released, then pressed again */
            edge_push(t, true);
        }
    } else if (fell != 0u) {
        edge_push(t, true);
    } else if (rose != 0u) {
        edge_push(t, false);
    }
}

bool board_button_peek(board_edge_t *e)
{
    bool have;

    cpu_irq_disable();
    have = (s_edge_head != s_edge_tail);
    if (have) {
        *e = s_edges[s_edge_tail % EDGE_QUEUE];
    }
    cpu_irq_enable();
    return have;
}

void board_button_pop(void)
{
    cpu_irq_disable();
    if (s_edge_head != s_edge_tail) {
        s_edge_tail = s_edge_tail + 1u;
    }
    cpu_irq_enable();
}

/* ------------------------------------------------------------------------ */
/* Initialisation                                                            */
/* ------------------------------------------------------------------------ */
static void debug_freeze_watchdog(void)
{
    /* instructions.md, Microcontroller: freeze the IWDG while the debugger
     * halts the core: DBGEN clock on (RM0490 6.4.14 p150), then
     * DBG_IWDG_STOP (30.10.3 p1011). No effect when no debugger halts. */
    REG_SET(RCC_APBENR1, RCC_APBENR1_DBGEN);
    (void)REG_RD(RCC_APBENR1);
    REG_SET(DBG_APB_FZ1, DBG_APB_FZ1_IWDG_STOP);
}

static void watchdog_init(void)
{
    /* With IWDG_SW = 0 in the option bytes the watchdog already runs from
     * power-on (RM0490 22.3.3 p634); 0xCCCC also starts it on a part whose
     * option bytes are not yet set. Then set the timeout (22.3.1 p633). */
    REG_WR(IWDG_KR, IWDG_KEY_START);
    REG_WR(IWDG_KR, IWDG_KEY_ACCESS);
    REG_WR(IWDG_PR, IWDG_PR_DIV16);
    REG_WR(IWDG_RLR, IWDG_RELOAD);
    while (REG_RD(IWDG_SR) != 0u) {
        /* PVU/RVU clear within five LSI cycles (22.4.4 p638) */
    }
    REG_WR(IWDG_KR, IWDG_KEY_RELOAD);
}

void board_watchdog_refresh(void)
{
    REG_WR(IWDG_KR, IWDG_KEY_RELOAD);
}

static void clock_init(void)
{
    /* RM0490 4.3.2 p59: raise the flash latency to 1 wait state before
     * raising HCLK above 24 MHz, and read it back. */
    REG_WR(FLASH_ACR, (REG_RD(FLASH_ACR) & ~FLASH_ACR_LATENCY_MASK) |
                      FLASH_ACR_LATENCY_1WS | FLASH_ACR_PRFTEN);
    while ((REG_RD(FLASH_ACR) & FLASH_ACR_LATENCY_MASK) != FLASH_ACR_LATENCY_1WS) {
    }
    /* HSISYS = HSI48 / 1 = 48 MHz (6.4.1 p134). SW stays at HSISYS (000,
     * 6.4.3 p139); AHB and APB prescalers stay /1, so PCLK = 48 MHz. */
    REG_WR(RCC_CR, (REG_RD(RCC_CR) & ~RCC_CR_HSIDIV_MASK) | RCC_CR_HSIDIV_1);
    while ((REG_RD(RCC_CR) & RCC_CR_HSIRDY) == 0u) {
    }
}

static void gpio_init(void)
{
    uint32_t v;

    REG_SET(RCC_IOPENR, RCC_IOPENR_GPIOAEN);
    (void)REG_RD(RCC_IOPENR);

    /* PA7 LED_DATA: set the output latch low and the output type, speed,
     * pull and AF BEFORE the pin leaves analog mode, so the first time it
     * is driven it is driven low (instructions.md, LED data buffer). */
    REG_WR(GPIOA_BRR, 1u << PIN_LED_DATA);
    REG_CLR(GPIOA_OTYPER, 1u << PIN_LED_DATA);                    /* push-pull */
    v = REG_RD(GPIOA_OSPEEDR) & ~(3u << (2u * PIN_LED_DATA));
    REG_WR(GPIOA_OSPEEDR, v | (GPIO_SPEED_01 << (2u * PIN_LED_DATA)));
    REG_CLR(GPIOA_PUPDR, 3u << (2u * PIN_LED_DATA));
    REG_WR(GPIOA_AFRL, (REG_RD(GPIOA_AFRL) & ~(0xFu << (4u * PIN_LED_DATA))) |
                       (AF0_SPI1_MOSI << (4u * PIN_LED_DATA)));
    v = REG_RD(GPIOA_MODER) & ~(3u << (2u * PIN_LED_DATA));
    REG_WR(GPIOA_MODER, v | (GPIO_MODE_OUTPUT << (2u * PIN_LED_DATA))); /* low */

    /* PA0 BTN: digital input, no internal pull (R601 pulls it up). */
    REG_CLR(GPIOA_PUPDR, 3u << (2u * PIN_BTN));
    REG_CLR(GPIOA_MODER, 3u << (2u * PIN_BTN));                   /* input */

    /* Every other pin is left exactly as reset leaves it: analog, and
     * PA13/PA14 in their SWD alternate function with their pulls
     * (MODER reset 0xEBFF FFFF, PUPDR reset 0x2400 0000, 8.5.1/8.5.4).
     * PA12 is never driven; PA9/PA10/PA11 are never touched. */
}

static void led_spi_init(void)
{
    REG_SET(RCC_APBENR2, RCC_APBENR2_SPI1EN);
    REG_SET(RCC_AHBENR, RCC_AHBENR_DMA1EN);
    (void)REG_RD(RCC_AHBENR);

    /* Master, transmit only (BIDIMODE + BIDIOE, MOSI pin), software NSS
     * held high, fPCLK/8 = 6 MHz, CPOL 0, CPHA 0, MSB first, 8-bit frames
     * (RM0490 27.5.7 p840, 27.9.1-27.9.2). SPE stays 0 between frames. */
    REG_WR(SPI1_CR1, 0u);
    REG_WR(SPI1_CR1, SPI_CR1_BIDIMODE | SPI_CR1_BIDIOE | SPI_CR1_SSM | SPI_CR1_SSI |
                     SPI_CR1_BR_DIV8 | SPI_CR1_MSTR);
    REG_WR(SPI1_CR2, SPI_CR2_DS_8BIT | SPI_CR2_FRXTH);

    /* DMA1 channel 1 <- DMAMUX channel 0 <- spi2s1_tx_dma (request 17).
     * No synchronisation: SE = 0 and SPOL = 00 (errata ES0569 2.4.4, and
     * instructions.md: avoid DMAMUX synchronization mode). */
    REG_WR(DMA1_CCR1, 0u);
    REG_WR(DMA1_CPAR1, SPI1_DR);        /* 8-bit writes: no data packing */
    REG_WR(DMA1_CCR1, DMA_CCR_PL_HIGH | DMA_CCR_MSIZE_8 | DMA_CCR_PSIZE_8 |
                      DMA_CCR_MINC | DMA_CCR_DIR_M2P);
    REG_WR(DMAMUX_C0CR, DMAMUX_REQ_SPI1_TX);
}

static void button_irq_init(void)
{
    /* EXTI line 0 from PA0 (EXTICR1 EXTI0 = 0x00, 14.5.11 p274), both
     * edges, interrupt unmasked (14.5.12 p275), NVIC line 5 (Table 56 p260). */
    REG_CLR(EXTI_EXTICR1, 0xFFu);
    REG_SET(EXTI_RTSR1, EXTI_LINE0);
    REG_SET(EXTI_FTSR1, EXTI_LINE0);
    REG_WR(EXTI_RPR1, EXTI_LINE0);
    REG_WR(EXTI_FPR1, EXTI_LINE0);
    REG_SET(EXTI_IMR1, EXTI_LINE0);
    REG_WR(NVIC_ICPR, 1u << IRQN_EXTI0_1);
    REG_WR(NVIC_ISER, 1u << IRQN_EXTI0_1);
}

void board_init(void)
{
    debug_freeze_watchdog();
    watchdog_init();
    gpio_init();            /* LED_DATA low as early as possible */
    clock_init();
    led_spi_init();
    cpu_irq_disable();
    tick_configure(HCLK_HZ / 1000u - 1u, 1u);
    button_irq_init();
    cpu_irq_enable();
}

/* ------------------------------------------------------------------------ */
/* LED frame                                                                 */
/* ------------------------------------------------------------------------ */
static uint32_t s_last_frame_end;

static void pa7_mode(uint32_t mode)
{
    REG_WR(GPIOA_MODER, (REG_RD(GPIOA_MODER) & ~(3u << (2u * PIN_LED_DATA))) |
                        (mode << (2u * PIN_LED_DATA)));
}

void board_led_send(const uint8_t *buf, uint32_t len)
{
    uint32_t guard;

    /* Reset low between frames: >= 1 full ms (two tick edges), well over
     * the SK6805's 200 us (datasheet section 10 p7). */
    while ((uint32_t)(board_millis() - s_last_frame_end) < 2u) {
    }

    REG_WR(DMA1_IFCR, DMA_IFCR_CTCIF1 | DMA_IFCR_CHTIF1 | DMA_IFCR_CTEIF1);
    REG_CLR(DMA1_CCR1, DMA_CCR_EN);
    REG_WR(DMA1_CMAR1, ADDR_OF(buf));
    REG_WR(DMA1_CNDTR1, len);

    /* RM0490 27.5.9 p845: enable the DMA channel, then TXDMAEN, then SPE. */
    REG_SET(DMA1_CCR1, DMA_CCR_EN);
    REG_SET(SPI1_CR2, SPI_CR2_TXDMAEN);
    cpu_irq_disable();
    REG_SET(SPI1_CR1, SPI_CR1_SPE);
    /* The frame starts with WS_PREFIX_BYTES zero bytes (about 10 us of
     * low); hand PA7 from GPIO-low to SPI1_MOSI inside that window, so the
     * line never glitches high. */
    pa7_mode(GPIO_MODE_AF);
    cpu_irq_enable();

    guard = SPIN_GUARD;
    while ((REG_RD(DMA1_ISR) & (DMA_ISR_TCIF1 | DMA_ISR_TEIF1)) == 0u && --guard != 0u) {
    }
    /* SPI disable procedure (27.5.9 p843): wait FTLVL = 00 then BSY = 0;
     * errata ES0569 2.10.1: disable only with TXE = 1 and BSY = 0. */
    guard = SPIN_GUARD;
    while ((REG_RD(SPI1_SR) & SPI_SR_FTLVL_MASK) != 0u && --guard != 0u) {
    }
    guard = SPIN_GUARD;
    while (((REG_RD(SPI1_SR) & SPI_SR_BSY) != 0u || (REG_RD(SPI1_SR) & SPI_SR_TXE) == 0u) &&
           --guard != 0u) {
    }

    /* Every frame ends low: the GPIO takes the line back, latch = 0. */
    pa7_mode(GPIO_MODE_OUTPUT);

    /* Close (27.5.9 p845): DMA channel off, SPI off, then TXDMAEN off. */
    REG_CLR(DMA1_CCR1, DMA_CCR_EN);
    REG_CLR(SPI1_CR1, SPI_CR1_SPE);
    REG_CLR(SPI1_CR2, SPI_CR2_TXDMAEN);
    REG_WR(DMA1_IFCR, DMA_IFCR_CTCIF1 | DMA_IFCR_CHTIF1 | DMA_IFCR_CTEIF1);

    s_last_frame_end = board_millis();
}

/* ------------------------------------------------------------------------ */
/* Sleep pattern idle                                                        */
/* ------------------------------------------------------------------------ */
/*
 * Low-power choice: Sleep mode (WFI with SLEEPDEEP = 0, its reset value;
 * RM0490 5.3.2 Table 28 p99), with the system clock slowed to 750 kHz and
 * SysTick waking the core every 100 ms to refresh the watchdog. Stop mode
 * was not used:
 *   - the hardware watchdog keeps counting in Stop unless the option bit
 *     IWDG_STOP is cleared (as delivered IWDG_STOP = 1, "running in Stop
 *     mode", RM0490 4.7.6 p84 and Table 18 p66), so Stop would need either
 *     an extra option-byte change or an RTC wake-up source;
 *   - this rev A silicon has three Stop-entry errata (ES0569 2.2.1, 2.2.3
 *     missed wake-up, 2.2.4 HSIDIV deadlock);
 *   - the 50 LEDs stay powered and draw about 0.5 mA each when dark
 *     (SK6805MICRO-J table 9 p6), about 25 mA, so Stop's saving (Sleep
 *     about 0.66 mA at 375 kHz vs Stop about 80 uA, DS13866 Tables 30/31
 *     p44-45) would be about 2 percent of the board's sleep current.
 */
void board_idle_until_button(void)
{
    cpu_irq_disable();
    if (s_edge_head != s_edge_tail || (REG_RD(GPIOA_IDR) & (1u << PIN_BTN)) == 0u) {
        cpu_irq_enable();
        return;
    }
    REG_WR(RCC_CR, (REG_RD(RCC_CR) & ~RCC_CR_HSIDIV_MASK) | RCC_CR_HSIDIV_64);
    tick_configure(IDLE_HCLK_HZ / 1000u * IDLE_TICK_MS - 1u, IDLE_TICK_MS);
    cpu_irq_enable();

    for (;;) {
        board_watchdog_refresh();
        cpu_irq_disable();
        if (s_edge_head != s_edge_tail) {
            break;                      /* leave with interrupts off */
        }
        /* A pending interrupt ends WFI even with PRIMASK set (ARMv6-M;
         * from memory, not verified); the ISR runs after cpu_irq_enable. */
        cpu_wfi();
        cpu_irq_enable();
    }

    REG_WR(RCC_CR, (REG_RD(RCC_CR) & ~RCC_CR_HSIDIV_MASK) | RCC_CR_HSIDIV_1);
    tick_configure(HCLK_HZ / 1000u - 1u, 1u);
    cpu_irq_enable();
}
