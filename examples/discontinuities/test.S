# Discontinuities : a directed test of the discontinuity coverage plan
#
#   main          (M)  1  every kind of transfer, to an address a few instructions away
#                      2  branches and jumps of 1KiB and 3KiB, within a page and to another
#                      3  every kind of jump to and from code more than 4KiB away (far_*)
#                      4  one transfer straight after another, and runs of one to ten instructions
#                      5  the branches, taken and not taken in every pattern of three
#                      6  exceptions returned from to the same instruction and to the next;
#                         interrupts after a store, a csr instruction, a trap return and wfi
#                      7  an address which cannot be fetched, reached by each kind of transfer
#                      8  the furthest a branch reaches back (-4096) and a compressed branch (-256)
#   s_code        (S)  exceptions and interrupts to supervisor and to machine mode
#   u_code        (U)  the same, from user mode; then a trap to supervisor mode whose handler
#                      cannot be fetched
#   s_back        (S)  an interrupt whose handler cannot be fetched, then back to machine mode
#   trap_handler  (M)  its first instruction is a jump. An exception is skipped, unless a7 or
#                      the cause says otherwise; an interrupt is made no longer pending, and a
#                      wfi it was taken in place of is skipped
#   s_trap        (S)  the same, for a trap delegated to supervisor mode
#
# Every instruction is of four bytes, so that a handler can skip one by adding four.
#
# What a handler does with an exception is asked for in a7 :
#
#   0   skip the instruction
#   1   (M) go on at s10, in machine mode
#   2   return to the instruction, which is executed again; a7 is cleared, so it is then skipped
#   3   (S) make the supervisor software interrupt pending, then skip
#   4   (S) make stvec an address which cannot be fetched, and s10 s_back, then skip
#
# An instruction access fault goes on at s10, in the mode it was raised in.

#define BAD 0x40000000                          /* An address with no memory */

    .text
    .option norvc
    .globl  main
main:
    mv      s11, ra
    li      s1, 0x2000000                       # msip, of the CLINT
    li      s2, 0x2004000                       # mtimecmp
    li      s3, 0x200bff8                       # mtime
    li      t0, -1
    sd      t0, 0(s2)                           # The time is never reached : no timer interrupt

    # One PMP region, all of memory : read, write and execute, for the modes below
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    #-----------------------------------------------------------------------------------------
    # 1  Every kind of transfer, near. The instruction after each is one which is not executed
    #-----------------------------------------------------------------------------------------
    beqz    zero, 1f                            # Taken branch, forwards
    div     t2, t2, t2
1:  j       3f                                  # Jump, forwards
2:  j       4f
3:  beqz    zero, 2b                            # Taken branch, backwards
    lw      t2, 0(sp)
4:  jal     a5, 5f                              # Jump : a5 is not a link register
    sd      t2, 0(sp)
near_fn:
    ret                                         # Return, forwards
5:  jal     ra, near_fn                         # Call, backwards
    la      t1, near_fn
    jalr    ra, t1                              # Indirect call
    la      t1, 6f
    jr      t1                                  # Indirect jump
    csrr    t2, mscratch
6:  jal     t0, near_swap                       # Call, which links to t0
    j       7f
near_swap:
    jalr    ra, t0                              # Co-routine swap : to the address in t0, linking to ra
7:  beqz    zero, . + 4                         # Taken branch to the next instruction

    #-----------------------------------------------------------------------------------------
    # 2  Further than a compressed branch reaches, in the same page and in another
    #-----------------------------------------------------------------------------------------
    j       reach
    .balign 4096
reach:
    beqz    zero, 1f                            # 1KiB forwards, in the page
    .skip   1020
1:  j       3f                                  # 3KiB forwards, to the next page
2:  j       4f
    .balign 4096
3:  beqz    zero, 2b                            # 3KiB backwards, to the page before

    #-----------------------------------------------------------------------------------------
    # 3  Further than a branch reaches : each kind of jump there and back
    #-----------------------------------------------------------------------------------------
4:  j       far_jump                            # Jump, and a jump back
far_back:
    jal     ra, far_fn                          # Call, and a return
    la      t1, far_fn
    jalr    ra, t1                              # Indirect call, and a return
    la      t1, far_jr
    la      t2, 5f
    jr      t1                                  # Indirect jump, and an indirect jump back
5:  la      t0, far_swap
    jalr    ra, t0                              # Co-routine swap, and one back

    #-----------------------------------------------------------------------------------------
    # 4  One transfer after another : a taken branch to a jump to a call of a function which only
    #    returns, to a taken branch. Then taken branches 1, 2, 3, 4, 6 and 10 instructions apart
    #-----------------------------------------------------------------------------------------
    beqz    zero, 1f
    nop
1:  j       2f
seq_fn:
    ret
2:  jal     ra, seq_fn
    beqz    zero, 3f
    nop
3:
    .irp    n, 0, 1, 2, 3, 5, 9
    .rept   \n
    nop
    .endr
    beqz    zero, . + 8
    nop
    .endr

    #-----------------------------------------------------------------------------------------
    # 5  Branches, one straight after another : T is taken, to the next of them, and N is not.
    #    N N N T N T T T N N holds every pattern of three, and every pair
    #-----------------------------------------------------------------------------------------
    .macro  T
    beq     zero, zero, . + 8
    nop
    .endm
    .macro  N
    bne     zero, zero, . + 8
    .endm

    N
    N
    N
    T
    N
    T
    T
    T
    N
    N
    nop

    #-----------------------------------------------------------------------------------------
    # 6  Traps to machine mode. Exceptions : skipped, raised by the instruction returned to, and
    #    returned to
    #-----------------------------------------------------------------------------------------
    li      a7, 0
    ecall                                       # Skipped
    ecall                                       # The first instruction after a trap return
    li      a7, 2
    ecall                                       # Executed again, then skipped

    # Interrupts. The machine software interrupt is made pending by a store to the CLINT
    li      t0, 0x88
    csrs    mie, t0                             # Machine software and timer interrupts
    li      t3, 1

    csrsi   mstatus, 8
    sw      t3, 0(s1)                           # Taken after the store which makes it pending
    csrci   mstatus, 8

    sw      t3, 0(s1)                           # Pending, and not enabled
    ecall
    csrsi   mstatus, 8                          # Taken after the csr instruction which enables it,
    csrci   mstatus, 8                          # ... the first instruction after a trap return

    sw      t3, 0(s1)
    la      t0, 1f
    csrw    mepc, t0
    li      t0, 0x1880                          # mstatus.MPP machine mode, and MPIE
    csrs    mstatus, t0
    mret                                        # Taken after the trap return which enables it
1:  csrci   mstatus, 8

    # The timer interrupt, late enough that wfi is waiting for it : a simulator whose time is that
    # of its host (QEMU) reaches wfi long before. Were it not to, the handler skips the wfi
    ld      t0, 0(s3)
    li      t1, 1000000
    add     t0, t0, t1
    sd      t0, 0(s2)
    csrsi   mstatus, 8
    wfi                                         # Taken after wfi
    csrci   mstatus, 8

    #-----------------------------------------------------------------------------------------
    # 7  An address which cannot be fetched, reached by a call, a jump, a return and a trap
    #    return. The handler goes on at s10
    #-----------------------------------------------------------------------------------------
    li      t3, BAD
    la      s10, 1f
    jalr    ra, t3
1:  la      s10, 2f
    jr      t3
2:  la      s10, 3f
    mv      ra, t3
    ret
3:  la      s10, 4f
    csrw    mepc, t3
    li      t0, 0x1800
    csrs    mstatus, t0
    mret
4:

    #-----------------------------------------------------------------------------------------
    # To supervisor mode. An illegal instruction and an environment call from user mode are
    # delegated, as is the supervisor software interrupt
    #-----------------------------------------------------------------------------------------
    li      t0, 0x104
    csrw    medeleg, t0
    li      t0, 0x2
    csrw    mideleg, t0
    la      t0, s_trap
    csrw    stvec, t0
    li      t0, 0x1800
    csrc    mstatus, t0
    li      t0, 0x800
    csrs    mstatus, t0
    la      t0, s_code
    csrw    mepc, t0
    li      t3, 1
    mret                                        # No trap is returned from

s_code:
    csrr    t2, mstatus                         # Illegal, to supervisor mode : skipped
    li      a7, 2
    csrr    t2, mstatus                         # ... executed again, then skipped
    ecall                                       # To machine mode

    csrsi   sie, 2
    csrsi   sstatus, 2
    csrsi   sip, 2                              # The supervisor software interrupt, to supervisor mode
    sw      t3, 0(s1)                           # The machine software interrupt, to machine mode
    csrr    t2, sscratch                        # ... which spike takes no later than a csr instruction

    la      t0, u_code
    csrw    sepc, t0
    li      t0, 0x100
    csrc    sstatus, t0
    sret                                        # No trap is returned from

u_code:
    ecall                                       # To supervisor mode
    csrr    t2, sstatus                         # Illegal, to supervisor mode
    ebreak                                      # Not delegated : to machine mode
    sw      t3, 0(s1)                           # The machine software interrupt, to machine mode
    frflags t2
    li      a7, 3
    ecall                                       # The supervisor software interrupt is pending as the
    nop                                         # ... handler returns : taken after its trap return

    li      a7, 4
    ecall                                       # stvec is now an address which cannot be fetched
    ecall                                       # An exception, then that of the fetch of its handler

    # Supervisor mode again : the instruction access fault was raised in it
s_back:
    la      s10, 1f
    csrsi   sstatus, 2
    csrsi   sip, 2                              # An interrupt, then the exception of the fetch of its handler
1:  csrci   sip, 2
    la      t0, s_trap
    csrw    stvec, t0

    la      s10, m_back
    li      a7, 1
    ecall                                       # To machine mode, at m_back

m_back:
    li      a7, 0

    # The furthest a branch reaches back, 4096 bytes, and a compressed branch, 256 : each to a jump on
    j       2f
1:  j       3f
    .fill   1023, 4, 0x00000013                 # 4092 bytes of nop, never executed
2:  beq     zero, zero, 1b                      # -4096
3:  li      s0, 0
    j       5f
    .option push
    .option rvc
4:  j       6f
    .fill   126, 2, 0x0001                      # 252 bytes of c.nop, never executed
5:  c.beqz  s0, 4b                              # -256
    .option pop
6:
    mv      ra, s11
    li      a0, 0
    ret

    #-----------------------------------------------------------------------------------------
    # Trap handler of machine mode
    #-----------------------------------------------------------------------------------------
    .balign 4
    .globl  trap_handler
trap_handler:
    j       m_trap                              # A transfer by the first instruction of a handler

m_trap:
    csrr    t4, mcause
    bltz    t4, m_interrupt
    li      t5, 1
    beq     t4, t5, m_goto                      # Instruction access fault
    beq     a7, t5, m_machine
    li      t5, 2
    beq     a7, t5, m_again
    csrr    t5, mepc                            # Skip the instruction
    addi    t5, t5, 4
    csrw    mepc, t5
    mret

m_again:
    li      a7, 0
    mret

m_machine:
    li      t5, 0x1800
    csrs    mstatus, t5
m_goto:
    csrw    mepc, s10
    mret

m_interrupt:
    sw      zero, 0(s1)                         # The software interrupt
    li      t5, -1
    sd      t5, 0(s2)                           # The timer interrupt
    csrr    t5, mepc                            # Taken in place of a wfi : nothing is left to end it,
    lw      t6, 0(t5)                           # ... so it is skipped
    li      t4, 0x10500073
    bne     t6, t4, 1f
    addi    t5, t5, 4
    csrw    mepc, t5
1:  mret

    #-----------------------------------------------------------------------------------------
    # Trap handler of supervisor mode
    #-----------------------------------------------------------------------------------------
    .balign 4
s_trap:
    csrr    t4, scause
    bltz    t4, s_interrupt
    li      t5, 2
    beq     a7, t5, s_again
    li      t5, 3
    bne     a7, t5, 1f
    csrsi   sip, 2
1:  li      t5, 4
    bne     a7, t5, 2f
    li      t5, BAD
    csrw    stvec, t5
    la      s10, s_back
2:  li      a7, 0
    csrr    t5, sepc                            # Skip the instruction
    addi    t5, t5, 4
    csrw    sepc, t5
    sret

s_again:
    li      a7, 0
    sret

s_interrupt:
    csrci   sip, 2
    sret

    #-----------------------------------------------------------------------------------------
    # Code more than 4KiB from any other
    #-----------------------------------------------------------------------------------------
    .skip   8192
far_jump:
    j       far_back
far_fn:
    ret
far_jr:
    jr      t2
far_swap:
    jalr    t0, ra
