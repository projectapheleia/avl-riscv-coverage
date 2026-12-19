# Atomics beyond A : a directed test
#
#   main          Zabha, Zacas and Zalasr in machine mode; Zawrs in machine and user mode
#   trap_handler  (M) a fault of a load, store or atomic : skip the instruction. An ecall : return
#                 to machine mode at s11. An illegal instruction : skip it
#
# Each atomic operation is made with each of nine values in memory, and with another of them as
# its operand, so each is both and each comparison is made. Then once with each ordering, once
# with each pair of registers the same, and at an address which is misaligned and one where there
# is no memory : both raise an exception.
#
# User mode is given all of memory by pmp0. Any other trap fails the test.

#define MPP     0x1800
#define TW      0x200000
#define NOWHERE 0x100000000

    .option norvc

    .data
    .balign 16
scratch:
    .dword  0, 0, 0, 0

# Nine values at each width : min, min + 1, negative, -1, 0, 1, positive, max - 1, max
    .equ    VALUES, 9
    .balign 8
values_b:
    .dword  -0x80, -0x7f, -0x10, -1, 0, 1, 0x10, 0x7e, 0x7f
values_h:
    .dword  -0x8000, -0x7fff, -0x100, -1, 0, 1, 0x100, 0x7ffe, 0x7fff
values_w:
    .dword  -0x80000000, -0x7fffffff, -0x10000, -1, 0, 1, 0x10000, 0x7ffffffe, 0x7fffffff
values_d:
    .dword  -0x8000000000000000, -0x7fffffffffffffff, -0x100000000, -1, 0, 1, 0x100000000, 0x7ffffffffffffffe, 0x7fffffffffffffff

    .text

# Store memory value i and load operand (i + 3) mod VALUES of the table at s0 : s1 is i, t1 the operand
.macro  operands store
    slli    t2, s1, 3
    add     t2, t2, s0
    ld      t3, 0(t2)
    la      a0, scratch
    \store  t3, 0(a0)
    addi    t2, s1, 3
    li      t3, VALUES
    blt     t2, t3, 2f
    addi    t2, t2, -VALUES
2:  slli    t2, t2, 3
    add     t2, t2, s0
    ld      t1, 0(t2)
.endm

.macro  amo_misaligned op, w
    addi    a1, a0, 1
    amo\op\().\w t0, t1, (a1)
.endm

.macro  amo_nowhere op, w
    li      a1, NOWHERE
    amo\op\().\w t0, t1, (a1)
.endm

# An atomic memory operation of width w (b or h), with each value, ordering, pair of registers and
# exception
.macro  amos w, store
    .irp    op, swap, add, xor, and, or, min, max, minu, maxu
    amo_body \op, \w, \store
    .endr
.endm

.macro  amo_body op, w, store
    la      s0, values_\w
    li      s1, 0
3:  operands \store
    amo\op\().\w t0, t1, (a0)
    addi    s1, s1, 1
    li      t2, VALUES
    blt     s1, t2, 3b
    li      t1, 1
    \store  t1, 0(a0)
    amo\op\().\w t0, t1, (a0)
    amo\op\().\w\().aq t0, t1, (a0)
    amo\op\().\w\().rl t0, t1, (a0)
    amo\op\().\w\().aqrl t0, t1, (a0)
    amo\op\().\w a0, t1, (a0)
    la      a0, scratch
    amo\op\().\w t1, t1, (a0)
    amo\op\().\w t0, a0, (a0)
    amo\op\().\w a0, a0, (a0)
    la      a0, scratch
    .ifc    \w, h
    amo_misaligned \op, \w
    .endif
    amo_nowhere \op, \w
.endm

# Compare-and-swap of width w : with each value in memory, compared with it (swapped) for an even
# i and with another value (not swapped) for an odd one
.macro  cas w, store
    la      s0, values_\w
    li      s1, 0
3:  operands \store
    andi    t2, s1, 1
    mv      t0, t3                              # The value in memory : swapped
    beqz    t2, 4f
    mv      t0, t1                              # Another : not swapped
4:  amocas.\w t0, t1, (a0)
    addi    s1, s1, 1
    li      t2, VALUES
    blt     s1, t2, 3b
    amocas.\w\().aq t0, t1, (a0)
    amocas.\w\().rl t0, t1, (a0)
    amocas.\w\().aqrl t0, t1, (a0)
    amocas.\w a0, t1, (a0)
    la      a0, scratch
    amocas.\w t1, t1, (a0)
    amocas.\w t0, a0, (a0)
    amocas.\w a0, a0, (a0)
    la      a0, scratch
    .ifnc   \w, b
    addi    a1, a0, 1
    amocas.\w t0, t1, (a1)
    .endif
    li      a1, NOWHERE
    amocas.\w t0, t1, (a1)
.endm

# Zalasr : a load with acquire (funct5 00110) of width f3 to rd from (rs1), and with release too
.macro  load_aq f3, rd, rs1, rl=0
    .insn   r 0x2f, \f3, 0x1a | \rl, \rd, \rs1, zero
.endm

# A store with release (funct5 00111) of rs2 to (rs1), and with acquire too
.macro  store_rl f3, rs1, rs2, aq=0
    .insn   r 0x2f, \f3, 0x1d | (\aq << 1), zero, \rs1, \rs2
.endm

# Each value loaded and stored at width f3, from the table at s0
.macro  lasr f3, size
    li      s1, 0
3:  slli    t2, s1, 3
    add     t2, t2, s0
    ld      t1, 0(t2)
    la      a0, scratch
    store_rl \f3, a0, t1
    load_aq \f3, t0, a0
    addi    s1, s1, 1
    li      t2, VALUES
    blt     s1, t2, 3b
    load_aq \f3, t0, a0, 1
    store_rl \f3, a0, t1, 1
    load_aq \f3, a0, a0                         # rd and rs1
    la      a0, scratch
    .if     \size > 1
    addi    a1, a0, 1
    load_aq \f3, t0, a1
    store_rl \f3, a1, t1
    .endif
    li      a1, NOWHERE
    load_aq \f3, t0, a1
    store_rl \f3, a1, t1
.endm

    .globl  main
main:
    mv      s10, ra

    # PMP : pmp0 permits all of memory to user mode. QEMU has no entry from reset, spike one
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    # --- Zabha
    amos    b, sb
    amos    h, sh
    cas     b, sb
    cas     h, sh

    # --- Zacas : a word and a doubleword, and a quadword of register pairs
    cas     w, sw
    cas     d, sd
    la      a0, scratch
    li      a2, 1
    li      a3, 2
    sd      a2, 0(a0)
    sd      a3, 8(a0)
    li      a4, 3
    li      a5, 4
    amocas.q a2, a4, (a0)                       # Memory holds 1, 2 : swapped for 3, 4
    amocas.q a2, a4, (a0)                       # Memory holds 3, 4 : not swapped
    amocas.q.aq a2, a4, (a0)
    amocas.q.rl a2, a4, (a0)
    amocas.q.aqrl a2, a4, (a0)
    amocas.q zero, a4, (a0)                     # The pairs of x0
    amocas.q a2, zero, (a0)
    amocas.q zero, zero, (a0)
    amocas.q a0, a4, (a0)                       # rd and rs1
    la      a0, scratch
    amocas.q a2, a2, (a0)                       # rd and rs2
    mv      a4, a0
    amocas.q a6, a4, (a4)                       # rs1 and rs2
    amocas.q a4, a4, (a4)                       # all three
    la      a0, scratch
    addi    a1, a0, 8
    amocas.q a2, a4, (a1)                       # Misaligned
    li      a1, NOWHERE
    amocas.q a2, a4, (a1)

    # --- Zalasr
    la      s0, values_b
    lasr    0, 1
    la      s0, values_h
    lasr    1, 2
    la      s0, values_w
    lasr    2, 4
    la      s0, values_d
    lasr    3, 8

    # --- Zawrs : with no reservation and with one, in machine mode, then in user mode with
    # mstatus.TW clear and set
    wrs.nto
    wrs.sto
    la      a0, scratch
    lr.w    t0, (a0)
    wrs.nto
    lr.w    t0, (a0)
    wrs.sto
    li      t0, MPP
    csrc    mstatus, t0                         # MPP : user mode
    la      t0, user
    csrw    mepc, t0
    la      s11, 5f
    mret
5:  li      t0, TW
    csrs    mstatus, t0
    li      t0, MPP
    csrc    mstatus, t0
    la      t0, user
    csrw    mepc, t0
    la      s11, 6f
    mret
6:  li      t0, TW
    csrc    mstatus, t0

    li      a0, 0
    mv      ra, s10
    ret

# User mode : the wait with and without a reservation, then back to machine mode
user:
    la      a0, scratch
    wrs.nto
    wrs.sto
    lr.w    t0, (a0)
    wrs.nto
    lr.w    t0, (a0)
    wrs.sto
    ecall

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    li      t1, 2                               # Illegal instruction : wrs.nto with TW
    beq     t0, t1, skip
    li      t1, 4                               # Load address misaligned
    beq     t0, t1, skip
    li      t1, 5                               # Load access fault
    beq     t0, t1, skip
    li      t1, 6                               # Store / AMO address misaligned
    beq     t0, t1, skip
    li      t1, 7                               # Store / AMO access fault
    beq     t0, t1, skip
    li      t1, 8                               # ecall from user mode
    beq     t0, t1, resume
    li      a0, 1
    j       exit

skip:
    csrr    t0, mepc
    addi    t0, t0, 4
    csrw    mepc, t0
    mret

resume:
    li      t0, MPP
    csrs    mstatus, t0
    csrw    mepc, s11
    mret
