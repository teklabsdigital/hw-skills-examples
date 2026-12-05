/*
 * stm32c011f6.ld - linker script for the STM32C011F6P6.
 *
 * Flash 32 KB at 0x0800 0000, 2 KB pages 0..15 (RM0490 2.2.2 Table 2 p47,
 * 4.3.1 Table 10 p57). Pages 0..13 hold the program; pages 14 and 15
 * (0x0800 7000 - 0x0800 7FFF) hold the remembered setting and are kept
 * out of the program by the FLASH length below.
 * SRAM 6 KB at 0x2000 0000 (RM0490 2.3 Table 8 p51; DS13866 p1).
 *
 * Linked with Arm GNU Toolchain 15.3.rel2; `make` checks the result
 * (test/check_elf.py). Not yet run on hardware.
 */
ENTRY(Reset_Handler)

MEMORY
{
    FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 28K
    STORE (r)   : ORIGIN = 0x08007000, LENGTH = 4K
    RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 6K
}

_estack = ORIGIN(RAM) + LENGTH(RAM);
_min_stack = 1024;

SECTIONS
{
    .isr_vector :
    {
        . = ALIGN(4);
        KEEP(*(.isr_vector))
        . = ALIGN(4);
    } > FLASH

    .text :
    {
        . = ALIGN(4);
        *(.text*)
        *(.rodata*)
        . = ALIGN(4);
    } > FLASH

    .ARM.exidx :
    {
        *(.ARM.exidx* .gnu.linkonce.armexidx.*)
    } > FLASH

    _sidata = LOADADDR(.data);

    .data :
    {
        . = ALIGN(4);
        _sdata = .;
        *(.data*)
        . = ALIGN(4);
        _edata = .;
    } > RAM AT > FLASH

    .bss (NOLOAD) :
    {
        . = ALIGN(4);
        _sbss = .;
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
    } > RAM

    ASSERT(_ebss + _min_stack <= _estack, "not enough SRAM left for the stack")
    ASSERT(g_vector_table == ORIGIN(FLASH), "vector table must be at 0x08000000")
}
