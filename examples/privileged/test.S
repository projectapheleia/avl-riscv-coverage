# Machine mode -> supervisor mode -> machine mode
#
#   main        (M)  open the memory to supervisor mode. mret to supervisor mode with an interrupt
#                    pending, which is taken before its first instruction; then mret to s_entry
#   s_entry     (S)  sret to s_next
#   s_next      (S)  sfence.vma, ecall
#   trap_handler (M) the interrupt : clear it and carry on in main. Otherwise pass if the trap was
#                    the ecall from supervisor mode

    .text
    .globl  main
main:
    # One PMP region, all of memory : read, write and execute
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    # mstatus.MPP = supervisor
    li      t0, 0x1800
    csrc    mstatus, t0
    li      t0, 0x0800
    csrs    mstatus, t0

    # The supervisor software interrupt, pending and enabled, and not delegated : an interrupt of
    # machine mode is taken in any mode below it, so as soon as mret returns to supervisor mode,
    # before its first instruction. That mret returns to S, though the next instruction is in M
    csrw    mideleg, zero
    li      t0, 2
    csrs    mie, t0
    csrs    mip, t0
    la      t0, s_entry
    csrw    mepc, t0
    mret
after_interrupt:
    la      t0, s_entry
    csrw    mepc, t0
    mret

s_entry:
    # sstatus.SPP = supervisor
    li      t0, 0x100
    csrs    sstatus, t0

    la      t0, s_next
    csrw    sepc, t0
    sret

s_next:
    csrr    t0, sscratch
    sfence.vma
    ecall

    # Replaces the handler of crt0.S
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    bgez    t0, 2f                  # An exception
    li      t0, 2                   # The interrupt : cleared and disabled, mstatus.MPP is still S
    csrc    mip, t0
    csrc    mie, t0
    j       after_interrupt
2:  li      t1, 9                   # Environment call from S-mode
    li      a0, 0
    beq     t0, t1, 1f
    li      a0, 1
1:  j       exit
