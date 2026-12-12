# Machine mode -> supervisor mode -> machine mode
#
#   main        (M)  open the memory to supervisor mode, mret to s_entry
#   s_entry     (S)  sret to s_next
#   s_next      (S)  sfence.vma, ecall
#   trap_handler (M) pass if the trap was the ecall from supervisor mode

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
    li      t1, 9                   # Environment call from S-mode
    li      a0, 0
    beq     t0, t1, 1f
    li      a0, 1
1:  j       exit
