# Startup for one hart of a core with no CSRs (PicoRV32) : common/crt0.S without its CSR accesses (mtvec, mstatus, mhartid)
#
#   _start   Set up a stack, then call main
#   exit     Write (a0 << 1) | 1 to tohost, which ends the simulation. 0 is a pass

    .section .text.init
    .globl  _start
_start:
    la      sp, _stack_top
    call    main

    .globl  exit
exit:
    slli    a0, a0, 1
    ori     a0, a0, 1
    la      t0, tohost
    sw      a0, 0(t0)
    sw      zero, 4(t0)
1:  j       1b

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
