# Startup for the examples
#
#   _start         Set up the trap vector and a stack for the hart, then call main(hartid)
#   exit           End the simulation. a0 is the exit code, 0 is a pass
#   trap_handler   Any trap is a failure. A test replaces it by defining its own

    .section .text.init
    .globl  _start
_start:
    la      t0, trap_handler
    csrw    mtvec, t0

    # Floating point and vector state on (ignored where there is none)
    li      t0, 0x2200
    csrs    mstatus, t0

    # 4K of stack for each hart
    csrr    a0, mhartid
    la      sp, _stack_top
    slli    t0, a0, 12
    sub     sp, sp, t0

    call    main

    # Writing (code << 1) | 1 to tohost ends the simulation
    .globl  exit
exit:
    slli    a0, a0, 1
    ori     a0, a0, 1
    la      t0, tohost
#if __riscv_xlen == 64
    sd      a0, 0(t0)
#else
    sw      a0, 0(t0)
    sw      zero, 4(t0)
#endif
1:  j       1b

    .weak   trap_handler
    .balign 4
trap_handler:
    li      a0, 1
    j       exit

    .section .tohost, "aw", @progbits
    .balign 64
    .globl  tohost
    .type   tohost, @object
    .size   tohost, 8
tohost:
    .dword  0
    .balign 64
    .globl  fromhost
    .type   fromhost, @object
    .size   fromhost, 8
fromhost:
    .dword  0
