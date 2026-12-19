# Fences : a directed test
#
#   main          Machine mode, then supervisor mode with mstatus.TVM clear and set, then user mode
#   trap_handler  (M) an illegal instruction : skip it. An ecall : return to machine mode at s11
#
# Each mode executes the block of its own : the three instructions of Svinval, sinval.vma with each
# scope and between sfence.w.inval and sfence.inval.ir, and fence.i. Machine mode then stores a new
# immediate into an instruction, executes fence.i and then the instruction, which must be the new
# one.
#
# All three instructions of Svinval are illegal in user mode, and sinval.vma in supervisor mode with
# mstatus.TVM set. Any other trap fails the test.

#define MPP     0x1800
#define MPP_S   0x0800
#define TVM     0x100000

    .option norvc

    .text

# The instructions of Svinval, with each scope of sinval.vma, and fence.i. sinval.vma is outside
# the sequence (the fence before is sfence.inval.ir, or none), inside it (sfence.w.inval before,
# sfence.inval.ir after), closed only (sfence.inval.ir on both sides, as after an earlier sequence)
# and opened only (sfence.w.inval on both sides). The last sfence.inval.ir leaves the next block
# outside again
.macro  fences
    li      a0, 0x1000
    li      a1, 1
    sinval.vma zero, zero
    sinval.vma a0, zero
    sinval.vma zero, a1
    sinval.vma a0, a1
    sfence.w.inval
    sinval.vma zero, zero
    sinval.vma a0, a1
    sfence.inval.ir
    sinval.vma a0, zero
    sfence.inval.ir
    sfence.w.inval
    sinval.vma zero, a1
    sfence.w.inval
    sfence.inval.ir
    fence.i
.endm

# Return to mode \mpp at \label, until it makes an ecall
.macro  run mpp, label
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, \mpp
    csrs    mstatus, t0
    la      t0, \label
    csrw    mepc, t0
    la      s11, 1f
    mret
1:
.endm

    .globl  main
main:
    mv      s10, ra

    # PMP : pmp0 permits all of memory below machine mode. QEMU has no entry from reset, spike one
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    fences

    # --- A new immediate stored into the instruction at patched : 1 becomes 2
    la      t0, patched
    lw      t1, 0(t0)
    li      t2, 1 << 20                         # The immediate of addi is bits 31:20
    add     t1, t1, t2
    sw      t1, 0(t0)
    fence.i
patched:
    addi    a2, zero, 1
    li      t0, 2
    bne     a2, t0, fail

    run     MPP_S, supervisor
    li      t0, TVM
    csrs    mstatus, t0
    run     MPP_S, supervisor
    li      t0, TVM
    csrc    mstatus, t0
    run     0, user

    li      a0, 0
    mv      ra, s10
    ret

fail:
    li      a0, 1
    mv      ra, s10
    ret

supervisor:
    fences
    ecall

user:
    fences
    ecall

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    li      t1, 2                               # Illegal instruction
    beq     t0, t1, skip
    li      t1, 8                               # ecall from user mode
    beq     t0, t1, resume
    li      t1, 9                               # ecall from supervisor mode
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
