/* Bare metal link for spike : everything from the start of its memory */

OUTPUT_ARCH(riscv)
ENTRY(_start)

SECTIONS
{
    . = 0x80000000;

    .text : {
        *(.text.init)
        *(.text .text.*)
    }

    /* tohost / fromhost : spike's host interface, used to end the simulation */
    . = ALIGN(0x1000);
    .tohost : { *(.tohost) }

    . = ALIGN(0x1000);
    .rodata : { *(.rodata .rodata.* .srodata .srodata.*) }
    .data   : { *(.data .data.* .sdata .sdata.*) }
    .bss    : { *(.bss .bss.* .sbss .sbss.* COMMON) }

    /* A 4K stack for each of up to 4 harts */
    . = ALIGN(16);
    . += 0x4000;
    _stack_top = .;
}
