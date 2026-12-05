/*
 * startup.s - vector table, reset handler and three tiny CPU helpers for
 * the STM32C011F6P6 (Cortex-M0+). Written in assembly so the C code needs
 * no compiler extensions at all.
 *
 * Vector table layout: RM0490 Rev 6, 13.3 Table 56 p259-261
 * (16 core entries, then IRQ positions 0..31 from address 0x40).
 *
 * Built with Arm GNU Toolchain 15.3.rel2; not yet run on hardware.
 */
    .syntax unified
    .cpu cortex-m0plus
    .thumb

/* ------------------------------------------------------------------------ */
    .section .isr_vector, "a", %progbits
    .align 2
    .global g_vector_table
g_vector_table:
    .word _estack                   /* 0x00 initial stack pointer          */
    .word Reset_Handler             /* 0x04 Reset                          */
    .word NMI_Handler               /* 0x08 NMI (SRAM parity, CSS)         */
    .word HardFault_Handler         /* 0x0C HardFault                      */
    .word 0, 0, 0, 0, 0, 0, 0       /* 0x10-0x28 reserved                  */
    .word Default_Handler           /* 0x2C SVCall                         */
    .word 0, 0                      /* 0x30-0x34 reserved                  */
    .word Default_Handler           /* 0x38 PendSV                         */
    .word SysTick_Handler           /* 0x3C SysTick                        */
    .word Default_Handler           /* 0x40 IRQ 0  WWDG                    */
    .word Default_Handler           /* 0x44 IRQ 1  PVM                     */
    .word Default_Handler           /* 0x48 IRQ 2  RTC                     */
    .word Default_Handler           /* 0x4C IRQ 3  FLASH                   */
    .word Default_Handler           /* 0x50 IRQ 4  RCC/CRS                 */
    .word EXTI0_1_IRQHandler        /* 0x54 IRQ 5  EXTI line 0 and 1       */
    .word Default_Handler           /* 0x58 IRQ 6  EXTI2_3                 */
    .word Default_Handler           /* 0x5C IRQ 7  EXTI4_15                */
    .word Default_Handler           /* 0x60 IRQ 8  USB                     */
    .word Default_Handler           /* 0x64 IRQ 9  DMA1 channel 1          */
    .word Default_Handler           /* 0x68 IRQ 10 DMA1 channel 2, 3       */
    .word Default_Handler           /* 0x6C IRQ 11 DMAMUX, DMA1 ch 4-7     */
    .word Default_Handler           /* 0x70 IRQ 12 ADC                     */
    .word Default_Handler           /* 0x74 IRQ 13 TIM1 BRK/UP/TRG/COM     */
    .word Default_Handler           /* 0x78 IRQ 14 TIM1 CC                 */
    .word Default_Handler           /* 0x7C IRQ 15 TIM2                    */
    .word Default_Handler           /* 0x80 IRQ 16 TIM3                    */
    .word 0                         /* 0x84 IRQ 17 reserved                */
    .word 0                         /* 0x88 IRQ 18 reserved                */
    .word Default_Handler           /* 0x8C IRQ 19 TIM14                   */
    .word Default_Handler           /* 0x90 IRQ 20 TIM15                   */
    .word Default_Handler           /* 0x94 IRQ 21 TIM16                   */
    .word Default_Handler           /* 0x98 IRQ 22 TIM17                   */
    .word Default_Handler           /* 0x9C IRQ 23 I2C1                    */
    .word Default_Handler           /* 0xA0 IRQ 24 I2C2                    */
    .word Default_Handler           /* 0xA4 IRQ 25 SPI1                    */
    .word Default_Handler           /* 0xA8 IRQ 26 SPI2                    */
    .word Default_Handler           /* 0xAC IRQ 27 USART1                  */
    .word Default_Handler           /* 0xB0 IRQ 28 USART2                  */
    .word Default_Handler           /* 0xB4 IRQ 29 USART3/4                */
    .word Default_Handler           /* 0xB8 IRQ 30 FDCAN_IT0               */
    .word Default_Handler           /* 0xBC IRQ 31 FDCAN_IT1               */

/* ------------------------------------------------------------------------ */
    .text
    .align 1

    .global Reset_Handler
    .type Reset_Handler, %function
    .thumb_func
Reset_Handler:
    /* Errata ES0569 2.2.5 p5: the first SRAM access after a reset may
     * fail; do a dummy read before anything else touches SRAM. */
    ldr  r0, =0x20000000
    ldr  r1, [r0]

    ldr  r0, =_estack
    mov  sp, r0

    /* Copy .data from flash to SRAM. */
    ldr  r0, =_sidata
    ldr  r1, =_sdata
    ldr  r2, =_edata
1:  cmp  r1, r2
    bhs  2f
    ldr  r3, [r0]
    str  r3, [r1]
    adds r0, r0, #4
    adds r1, r1, #4
    b    1b

    /* Zero .bss. */
2:  ldr  r1, =_sbss
    ldr  r2, =_ebss
    movs r3, #0
3:  cmp  r1, r2
    bhs  4f
    str  r3, [r1]
    adds r1, r1, #4
    b    3b

4:  bl   main
    /* main never returns; if it did, wait for the watchdog. */
5:  b    5b
    .size Reset_Handler, . - Reset_Handler
    .ltorg

/* Unused or fault vectors: stop here; the hardware watchdog resets the
 * part within about half a second and the star starts again. */
    .global Default_Handler
    .type Default_Handler, %function
    .thumb_func
Default_Handler:
    b    Default_Handler
    .size Default_Handler, . - Default_Handler

    .weak NMI_Handler
    .thumb_set NMI_Handler, Default_Handler
    .weak HardFault_Handler
    .thumb_set HardFault_Handler, Default_Handler
    .weak SysTick_Handler
    .thumb_set SysTick_Handler, Default_Handler
    .weak EXTI0_1_IRQHandler
    .thumb_set EXTI0_1_IRQHandler, Default_Handler

/* void cpu_wfi(void): wait for interrupt (Sleep mode, SLEEPDEEP = 0). */
    .global cpu_wfi
    .type cpu_wfi, %function
    .thumb_func
cpu_wfi:
    wfi
    bx   lr
    .size cpu_wfi, . - cpu_wfi

/* void cpu_irq_disable(void): set PRIMASK. */
    .global cpu_irq_disable
    .type cpu_irq_disable, %function
    .thumb_func
cpu_irq_disable:
    cpsid i
    bx   lr
    .size cpu_irq_disable, . - cpu_irq_disable

/* void cpu_irq_enable(void): clear PRIMASK. */
    .global cpu_irq_enable
    .type cpu_irq_enable, %function
    .thumb_func
cpu_irq_enable:
    cpsie i
    bx   lr
    .size cpu_irq_enable, . - cpu_irq_enable

    .end
