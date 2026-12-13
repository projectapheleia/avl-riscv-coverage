# Illegal instructions, in machine mode and then in user mode
#
#   main          (M)  each kind of illegal instruction, then mret to u_entry
#   u_entry       (U)  encodings which are not instructions, mret, a machine CSR, ecall
#   trap_handler  (M)  skip an illegal instruction. The ecall from U passes; any other trap fails
#
# Instructions which trap are the test : their exception bins are what is being covered.

    .text
    .globl  main
main:
    # One PMP region, all of memory : read, write and execute, for user mode
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    #-----------------------------------------------------------------------------------------
    # An encoding which is not an instruction
    #-----------------------------------------------------------------------------------------
    .insn   2, 0x0000                           # All zeros : the defined illegal instruction
    .4byte  0xffffffff                          # All ones : data, as .insn refuses it
    .insn   4, 0x00002063                       # A branch with a reserved funct3
    .insn   4, 0x022180d7                       # vadd.vv v1, v2, v3 : the processor has no V

    #-----------------------------------------------------------------------------------------
    # A reserved encoding of an instruction
    #-----------------------------------------------------------------------------------------
    .insn   2, 0x0004                           # c.addi4spn s1, 0
    .insn   r 0x53, 5, 0x00, fa0, fa0, fa1      # fadd.s with rm = 5
    .insn   r 0x53, 6, 0x00, fa0, fa0, fa1      # fadd.s with rm = 6

    #-----------------------------------------------------------------------------------------
    # State which is not valid, or is off
    #-----------------------------------------------------------------------------------------
    csrwi   frm, 5                              # Not a rounding mode
    fadd.s  fa0, fa0, fa1
    csrwi   frm, 0

    li      t0, 0x6000                          # mstatus.FS off
    csrc    mstatus, t0
    fadd.s  fa0, fa0, fa1, rne
    c.fldsp fa0, 0(sp)                          # A compressed load and store
    c.fsd   fa0, 0(s0)
    csrr    t0, fflags                          # A CSR of the state which is off
    li      t0, 0x2000
    csrs    mstatus, t0

    #-----------------------------------------------------------------------------------------
    # A CSR which does not exist, and a write of one which is read-only
    #-----------------------------------------------------------------------------------------
    csrr    t0, 0x8ff
    csrw    mvendorid, t0

    #-----------------------------------------------------------------------------------------
    # User mode : mstatus.MPP = user
    #-----------------------------------------------------------------------------------------
    li      t0, 0x1800
    csrc    mstatus, t0
    la      t0, u_entry
    csrw    mepc, t0
    mret

u_entry:
    .4byte  0xffffffff
    .insn   2, 0x0000
    mret                                        # Illegal below machine mode
    csrr    t0, mstatus                         # A machine CSR
    ecall

    # Replaces the handler of crt0.S
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    li      t1, 8                   # Environment call from U-mode : the end of the test
    li      a0, 0
    beq     t0, t1, exit
    li      t1, 2                   # Illegal instruction
    li      a0, 1
    bne     t0, t1, exit

    # Skip it : two bytes, or four where the low bits are 11
    csrr    t0, mepc
    lhu     t1, 0(t0)
    andi    t1, t1, 3
    addi    t0, t0, 2
    li      t2, 3
    bne     t1, t2, 1f
    addi    t0, t0, 2
1:  csrw    mepc, t0
    mret
