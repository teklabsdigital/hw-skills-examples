/*
 * regs.h - minimal register definitions for the STM32C011F6P6, written
 * from the reference manual RM0490 Rev 6 (datasheets/
 * STM32C011F6P6_reference-manual.txt). Each definition cites the RM
 * section and page. No vendor headers.
 *
 * Cortex-M0+ core registers (SysTick, NVIC) are not described in RM0490
 * (it points to PM0223, which is not among the provided sources); they are
 * marked "from memory, not verified" below.
 */
#ifndef REGS_H
#define REGS_H

#include <stdint.h>

/* ---- Register access ----------------------------------------------------
 * Every register below is an address; the code reads and writes them only
 * through these macros. On the chip they are plain volatile accesses. In
 * the host register-level tests (built with -DHOST_REGTEST) they call a
 * fake peripheral model instead, which logs every write in order and
 * scripts the status flags (test/fake_hw.c). Same source in both builds. */
#if defined(HOST_REGTEST)
uint32_t hw_read32(uint32_t addr);
void hw_write32(uint32_t addr, uint32_t value);
const volatile uint8_t *hw_mem_ptr(uint32_t addr);
uint32_t hw_addr_of(const void *p);
#define REG_RD(addr)        hw_read32(addr)
#define REG_WR(addr, v)     hw_write32((addr), (v))
#define MEM_PTR(addr)       hw_mem_ptr(addr)
#define ADDR_OF(p)          hw_addr_of(p)
#else
#define REG_RD(addr)        (*(volatile uint32_t *)(addr))
#define REG_WR(addr, v)     (*(volatile uint32_t *)(addr) = (v))
#define MEM_PTR(addr)       ((const volatile uint8_t *)(addr))
#define ADDR_OF(p)          ((uint32_t)(uintptr_t)(p))
#endif
#define REG_SET(addr, bits) REG_WR((addr), REG_RD(addr) | (bits))
#define REG_CLR(addr, bits) REG_WR((addr), REG_RD(addr) & ~(uint32_t)(bits))

/* ---- Memory map ---------------------------------------------------------
 * RM0490 2.2.2 Table 2 p47 (STM32C011): flash 0x0800 0000-0x0800 7FFF
 * (32 KB), SRAM from 0x2000 0000. RM0490 2.3 Table 8 p51: STM32C011 has
 * 6 KB SRAM (datasheet DS13866 p1 agrees: 6 Kbytes). */
#define FLASH_MEM_BASE    0x08000000u
#define SRAM_BASE         0x20000000u

/* ---- FLASH interface: base 0x4002 2000 (RM0490 2.2.2 Table 7 p50) ------ */
#define FLASH_BASE        0x40022000u
#define FLASH_ACR         (FLASH_BASE + 0x000u)  /* 4.7.1 p77 */
#define FLASH_KEYR        (FLASH_BASE + 0x008u)  /* 4.7.2 p78 */
#define FLASH_SR          (FLASH_BASE + 0x010u)  /* 4.7.4 p79 */
#define FLASH_CR          (FLASH_BASE + 0x014u)  /* 4.7.5 p81 */
#define FLASH_OPTR        (FLASH_BASE + 0x020u)  /* 4.7.6 p83 */

/* FLASH_ACR bits, 4.7.1 p77-78 */
#define FLASH_ACR_LATENCY_MASK  (7u << 0)    /* LATENCY[2:0]              */
#define FLASH_ACR_LATENCY_1WS   (1u << 0)    /* 001: HCLK <= 48 MHz, Table 14 p59 */
#define FLASH_ACR_PRFTEN        (1u << 8)    /* prefetch enable           */

/* FLASH_KEYR unlock keys, 4.3.4 p60 and 4.7.2 p78 */
#define FLASH_KEY1              0x45670123u
#define FLASH_KEY2              0xCDEF89ABu

/* FLASH_SR bits, 4.7.4 p79-80 */
#define FLASH_SR_EOP            (1u << 0)
#define FLASH_SR_OPERR          (1u << 1)
#define FLASH_SR_PROGERR        (1u << 3)
#define FLASH_SR_WRPERR         (1u << 4)
#define FLASH_SR_PGAERR         (1u << 5)
#define FLASH_SR_SIZERR         (1u << 6)
#define FLASH_SR_PGSERR         (1u << 7)
#define FLASH_SR_MISSERR        (1u << 8)
#define FLASH_SR_FASTERR        (1u << 9)
#define FLASH_SR_RDERR          (1u << 14)
#define FLASH_SR_BSY1           (1u << 16)
#define FLASH_SR_CFGBSY         (1u << 18)
#define FLASH_SR_ERRORS (FLASH_SR_OPERR | FLASH_SR_PROGERR | FLASH_SR_WRPERR | \
                         FLASH_SR_PGAERR | FLASH_SR_SIZERR | FLASH_SR_PGSERR | \
                         FLASH_SR_MISSERR | FLASH_SR_FASTERR | FLASH_SR_RDERR)

/* FLASH_CR bits, 4.7.5 p81-82 */
#define FLASH_CR_PG             (1u << 0)
#define FLASH_CR_PER            (1u << 1)
#define FLASH_CR_MER1           (1u << 2)
#define FLASH_CR_PNB_SHIFT      3u           /* PNB[6:0], bits 9:3        */
#define FLASH_CR_PNB_MASK       (0x7Fu << 3)
#define FLASH_CR_STRT           (1u << 16)
#define FLASH_CR_LOCK           (1u << 31)

/* Flash geometry: 2 KB pages (4.2 p56), C011 pages 0..15 (Table 10 p57). */
#define FLASH_PAGE_SIZE         2048u

/* ---- RCC: base 0x4002 1000 (RM0490 2.2.2 Table 7 p50) ------------------ */
#define RCC_BASE          0x40021000u
#define RCC_CR            (RCC_BASE + 0x00u)     /* 6.4.1 p133 */
#define RCC_CFGR          (RCC_BASE + 0x08u)     /* 6.4.3 p136 */
#define RCC_IOPENR        (RCC_BASE + 0x34u)     /* 6.4.12 p147 */
#define RCC_AHBENR        (RCC_BASE + 0x38u)     /* 6.4.13 p148 */
#define RCC_APBENR1       (RCC_BASE + 0x3Cu)     /* 6.4.14 p149 */
#define RCC_APBENR2       (RCC_BASE + 0x40u)     /* 6.4.15 p151 */

/* RCC_CR bits, 6.4.1 p133-135 (reset value 0x0000 1540: HSION, HSIRDY,
 * HSIDIV = 010 i.e. /4, so SYSCLK = 12 MHz after reset) */
#define RCC_CR_HSIRDY           (1u << 10)
#define RCC_CR_HSIDIV_SHIFT     11u          /* HSIDIV[2:0], bits 13:11   */
#define RCC_CR_HSIDIV_MASK      (7u << 11)
#define RCC_CR_HSIDIV_1         (0u << 11)   /* 000: HSISYS = 48 MHz       */
#define RCC_CR_HSIDIV_64        (6u << 11)   /* 110: HSISYS = 750 kHz      */

/* RCC_IOPENR, 6.4.12 p148 */
#define RCC_IOPENR_GPIOAEN      (1u << 0)
/* RCC_AHBENR, 6.4.13 p149 */
#define RCC_AHBENR_DMA1EN       (1u << 0)    /* DMA1 and DMAMUX clock     */
/* RCC_APBENR1, 6.4.14 p149-150 */
#define RCC_APBENR1_DBGEN       (1u << 27)
/* RCC_APBENR2, 6.4.15 p152 */
#define RCC_APBENR2_SPI1EN      (1u << 12)

/* ---- GPIOA: base 0x5000 0000 (RM0490 2.2.2 Table 7 p49) ---------------- */
#define GPIOA_BASE        0x50000000u
#define GPIOA_MODER       (GPIOA_BASE + 0x00u)   /* 8.5.1 p188, reset 0xEBFF FFFF */
#define GPIOA_OTYPER      (GPIOA_BASE + 0x04u)   /* 8.5.2 p189 */
#define GPIOA_OSPEEDR     (GPIOA_BASE + 0x08u)   /* 8.5.3 p189 */
#define GPIOA_PUPDR       (GPIOA_BASE + 0x0Cu)   /* 8.5.4 p189-190 */
#define GPIOA_IDR         (GPIOA_BASE + 0x10u)   /* 8.5.5 p190 */
#define GPIOA_AFRL        (GPIOA_BASE + 0x20u)   /* 8.5.9 p192 */
#define GPIOA_BRR         (GPIOA_BASE + 0x28u)   /* 8.5.11 p194 */

/* MODER field values, 8.5.1 p188 */
#define GPIO_MODE_INPUT   0u
#define GPIO_MODE_OUTPUT  1u
#define GPIO_MODE_AF      2u
#define GPIO_MODE_ANALOG  3u
/* OSPEEDR value 01 ("low speed"), 8.5.3 p189; instructions.md asks for
 * setting 01 on PA7, specified to 10 MHz at 50 pF in the datasheet. */
#define GPIO_SPEED_01     1u

#define PIN_BTN           0u   /* PA0, pin 7  (instructions.md, User controls)   */
#define PIN_LED_DATA      7u   /* PA7, pin 14 (instructions.md, LED data buffer) */
#define AF0_SPI1_MOSI     0u   /* PA7 AF0 = SPI1_MOSI (instructions.md)          */

/* ---- SPI1: base 0x4001 3000 (RM0490 2.2.2 Table 7 p50) ----------------- */
#define SPI1_BASE         0x40013000u
#define SPI1_CR1          (SPI1_BASE + 0x00u)    /* 27.9.1 p876 */
#define SPI1_CR2          (SPI1_BASE + 0x04u)    /* 27.9.2 p878 */
#define SPI1_SR           (SPI1_BASE + 0x08u)    /* 27.9.3 p880 */
#define SPI1_DR           (SPI1_BASE + 0x0Cu)         /* 27.9.4 p882 */

/* SPI_CR1 bits, 27.9.1 p876-878 */
#define SPI_CR1_MSTR            (1u << 2)
#define SPI_CR1_BR_DIV8         (2u << 3)    /* BR = 010: fPCLK/8          */
#define SPI_CR1_SPE             (1u << 6)
#define SPI_CR1_SSI             (1u << 8)
#define SPI_CR1_SSM             (1u << 9)
#define SPI_CR1_BIDIOE          (1u << 14)   /* transmit-only in BIDI mode */
#define SPI_CR1_BIDIMODE        (1u << 15)
/* SPI_CR2 bits, 27.9.2 p878-880 */
#define SPI_CR2_TXDMAEN         (1u << 1)
#define SPI_CR2_DS_8BIT         (7u << 8)    /* DS = 0111                  */
#define SPI_CR2_FRXTH           (1u << 12)
/* SPI_SR bits, 27.9.3 p880-881 */
#define SPI_SR_TXE              (1u << 1)
#define SPI_SR_BSY              (1u << 7)
#define SPI_SR_FTLVL_MASK       (3u << 11)

/* ---- DMA1: base 0x4002 0000 (RM0490 2.2.2 Table 7 p50); 3 channels on the
 * C011 (11.3.1 Table 43 p224) ----------------------------------------------- */
#define DMA1_BASE         0x40020000u
#define DMA1_ISR          (DMA1_BASE + 0x00u)    /* 11.6.1 p232 */
#define DMA1_IFCR         (DMA1_BASE + 0x04u)    /* 11.6.2 p234 */
#define DMA1_CCR1         (DMA1_BASE + 0x08u)    /* 11.6.3 p236: 0x08 + 0x14*(x-1) */
#define DMA1_CNDTR1       (DMA1_BASE + 0x0Cu)    /* 11.6.4 p238 */
#define DMA1_CPAR1        (DMA1_BASE + 0x10u)    /* 11.6.5 p239 */
#define DMA1_CMAR1        (DMA1_BASE + 0x14u)    /* 11.6.6 p240 */

/* DMA_ISR / DMA_IFCR channel 1 bits, 11.6.1-11.6.2 p234-235. Errata
 * ES0569 2.3.1: clear with CTCIF/CHTIF/CTEIF, never CGIF, while running. */
#define DMA_ISR_TCIF1           (1u << 1)
#define DMA_ISR_TEIF1           (1u << 3)
#define DMA_IFCR_CTCIF1         (1u << 1)
#define DMA_IFCR_CHTIF1         (1u << 2)
#define DMA_IFCR_CTEIF1         (1u << 3)
/* DMA_CCRx bits, 11.6.3 p236-238 */
#define DMA_CCR_EN              (1u << 0)
#define DMA_CCR_DIR_M2P         (1u << 4)    /* read from memory           */
#define DMA_CCR_MINC            (1u << 7)
#define DMA_CCR_PSIZE_8         (0u << 8)
#define DMA_CCR_MSIZE_8         (0u << 10)
#define DMA_CCR_PL_HIGH         (2u << 12)

/* ---- DMAMUX: base 0x4002 0800 (RM0490 2.2.2 Table 7 p50) --------------- */
#define DMAMUX_BASE       0x40020800u
#define DMAMUX_C0CR       (DMAMUX_BASE + 0x000u) /* 12.6.1 p253 */
/* Request line 17 = spi2s1_tx_dma (SPI1 TX), 12.3.2 Table 49 p245. */
#define DMAMUX_REQ_SPI1_TX      17u
/* TODO (from memory, not verified): DMAMUX channel 0 feeds DMA1 channel 1.
 * RM0490 12.4.3 p248 says each DMAMUX channel is dedicated to one DMA
 * channel but the pages read do not state the numbering. */

/* ---- EXTI: base 0x4002 1800 (RM0490 2.2.2 Table 7 p50) ----------------- */
#define EXTI_BASE         0x40021800u
#define EXTI_RTSR1        (EXTI_BASE + 0x000u)   /* 14.5.1 p268 */
#define EXTI_FTSR1        (EXTI_BASE + 0x004u)   /* 14.5.2 p269 */
#define EXTI_RPR1         (EXTI_BASE + 0x00Cu)   /* 14.5.4 p270 */
#define EXTI_FPR1         (EXTI_BASE + 0x010u)   /* 14.5.5 p270 */
#define EXTI_EXTICR1      (EXTI_BASE + 0x060u)   /* 14.5.11 p273-274: 0x00 = PA */
#define EXTI_IMR1         (EXTI_BASE + 0x080u)   /* 14.5.12 p275 */
#define EXTI_LINE0              (1u << 0)

/* ---- IWDG: base 0x4000 3000 (RM0490 2.2.2 Table 7 p51) ----------------- */
#define IWDG_BASE         0x40003000u
#define IWDG_KR           (IWDG_BASE + 0x00u)    /* 22.4.1 p635 */
#define IWDG_PR           (IWDG_BASE + 0x04u)    /* 22.4.2 p636 */
#define IWDG_RLR          (IWDG_BASE + 0x08u)    /* 22.4.3 p637 */
#define IWDG_SR           (IWDG_BASE + 0x0Cu)    /* 22.4.4 p638 */
#define IWDG_KEY_RELOAD         0xAAAAu      /* 22.3.1 p633 */
#define IWDG_KEY_ACCESS         0x5555u      /* 22.3.4 p634 */
#define IWDG_KEY_START          0xCCCCu      /* 22.3.1 p633 */
#define IWDG_PR_DIV16           2u           /* 22.4.2 p636: 010 = /16     */

/* ---- DBG: base 0x4001 5800 (RM0490 2.2.2 Table 7 p50) ------------------ */
#define DBG_BASE          0x40015800u
#define DBG_APB_FZ1       (DBG_BASE + 0x08u)     /* 30.10.3 p1010-1011 */
#define DBG_APB_FZ1_IWDG_STOP   (1u << 12)

/* ---- Interrupt numbers, RM0490 13.3 Table 56 p260 ---------------------- */
#define IRQN_EXTI0_1            5u

/* ---- Cortex-M0+ core registers ------------------------------------------
 * TODO: from memory, not verified (ARMv6-M architecture / PM0223, not in
 * the provided sources). RM0490 13.2 p259 only says the SysTick
 * calibration value is 1000. */
#define SYST_CSR          (0xE000E010u)
#define SYST_RVR          (0xE000E014u)
#define SYST_CVR          (0xE000E018u)
#define SYST_CSR_ENABLE         (1u << 0)
#define SYST_CSR_TICKINT        (1u << 1)
#define SYST_CSR_CLKSOURCE      (1u << 2)    /* processor clock (HCLK)     */
#define NVIC_ISER         (0xE000E100u)
#define NVIC_ICPR         (0xE000E280u)

#endif /* REGS_H */
