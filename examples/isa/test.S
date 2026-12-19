# ISA coverage : a directed test of the corner cases of the ISA coverage plan
#
#   main          (M)  multiply / divide, floating point, atomics, CSRs, loads and stores,
#                      compressed hints and reserved encodings, then user mode
#   user          (U)  illegal CSR access and mret, breakpoint, access fault, ecall back to M
#   trap_handler  (M)  skip the instruction which trapped. An ecall from U returns in M
#
# Instructions which trap are part of the test : their exception bins are what is being covered.

    .data
    .balign 8
scratch:
    .dword  0x8877665544332211, 0

# Pairs of doubles
doubles:
    .double 1.0, 3.0                                    # Inexact quotient
    .double -1.0, 0.0                                   # Divide by zero
    .double 0.0, -0.0                                   # 0 / 0 is invalid. Zeros of opposite sign
    .double 1.7976931348623157e308, 1.7976931348623157e308    # Overflow
    .double 2.2250738585072014e-308, 2.2250738585072014e-308  # Underflow
    .double 4.9406564584124654e-324, -1.0               # Subnormal
    .dword  0x7ff0000000000000, 0xfff0000000000000      # +inf, -inf
    .dword  0x7ff8000000000000, 0x3ff0000000000000      # Quiet NaN, 1.0
    .dword  0x7ff0000000000001, 0x7ff8000000000000      # Signaling NaN, quiet NaN
    .double -2.0, -8.0                                  # Both negative
doubles_end:

# Pairs of integers
integers:
    .dword  7, -2
    .dword  -7, 2
    .dword  -8, -2
    .dword  1, 0                                        # Divide by zero
    .dword  0x8000000000000000, -1                      # Overflow
    .dword  0xffffffff80000000, -1                      # Overflow of the 32-bit operations
    .dword  0x7fffffffffffffff, 0x7fffffffffffffff      # Product does not fit
    .dword  0, 1
integers_end:

    .text
    .globl  main
main:
    # One PMP region, all of memory : read, write and execute
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    #-----------------------------------------------------------------------------------------
    # "M" : every instruction with each pair of integers
    #-----------------------------------------------------------------------------------------
    la      s0, integers
    la      s1, integers_end
1:  ld      a0, 0(s0)
    ld      a1, 8(s0)
    .irp    op, mul, mulh, mulhsu, mulhu, mulw, div, divu, rem, remu, divw, divuw, remw, remuw
    \op     a2, a0, a1
    .endr
    addi    s0, s0, 16
    bne     s0, s1, 1b

    #-----------------------------------------------------------------------------------------
    # "D" : every instruction with each pair of doubles. The flags are cleared before each, as
    #       only a flag which is newly set can be seen
    #-----------------------------------------------------------------------------------------
    la      s0, doubles
    la      s1, doubles_end
1:  fld     fa0, 0(s0)
    fld     fa1, 8(s0)
    .irp    op, fadd.d, fsub.d, fmul.d, fdiv.d, fmin.d, fmax.d, fsgnj.d, fsgnjn.d, fsgnjx.d
    csrwi   fflags, 0
    \op     fa2, fa0, fa1
    .endr
    .irp    op, feq.d, flt.d, fle.d
    csrwi   fflags, 0
    \op     a2, fa0, fa1
    .endr
    csrwi   fflags, 0
    fsqrt.d fa2, fa1
    csrwi   fflags, 0
    fmadd.d fa2, fa0, fa1, fa0
    csrwi   fflags, 0
    fcvt.s.d fa2, fa0
    csrwi   fflags, 0
    fcvt.w.d a2, fa0, rtz
    csrwi   fflags, 0
    fcvt.lu.d a2, fa1, rtz
    fclass.d a2, fa0
    fclass.d a2, fa1
    addi    s0, s0, 16
    bne     s0, s1, 1b

    #-----------------------------------------------------------------------------------------
    # "F" : rounding modes, and a single-precision value which is not NaN boxed
    #-----------------------------------------------------------------------------------------
    la      s0, doubles
    fld     fa0, 0(s0)
    fld     fa1, 8(s0)
    fcvt.s.d fa0, fa0
    fcvt.s.d fa1, fa1

    # Static
    .irp    rm, rne, rtz, rdn, rup, rmm
    fdiv.s  fa2, fa0, fa1, \rm
    .endr
    .insn   r 0x53, 5, 0x0c, fa2, fa0, fa1      # fdiv.s with rm = 5 : reserved

    # Dynamic. 5 is not a rounding mode : the instruction is illegal
    .irp    rm, 0, 1, 2, 3, 4, 5
    csrwi   frm, \rm
    fdiv.s  fa2, fa0, fa1
    .endr
    csrwi   frm, 0

    # The upper half of a single must be all ones. This is treated as a NaN
    li      a0, 0x3f800000
    fmv.d.x fa0, a0
    fadd.s  fa2, fa0, fa1
    fclass.s a2, fa2

    #-----------------------------------------------------------------------------------------
    # "A"
    #-----------------------------------------------------------------------------------------
    la      a0, scratch
    li      a3, 5

    lr.w    a1, (a0)
    sc.w    a2, a3, (a0)            # Succeeds
    sc.w    a2, a3, (a0)            # Fails : no reservation
    lr.d.aq a1, (a0)
    sc.d.rl a2, a3, (a0)
    lr.w.aqrl a1, (a0)
    sc.w.aqrl a2, a3, (a0)

    .irp    op, amoswap, amoadd, amoxor, amoand, amoor, amomin, amomax, amominu, amomaxu
    \op\().w a1, a3, (a0)
    \op\().d.aqrl a1, a3, (a0)
    .endr
    li      a3, -1
    amomin.w a1, a3, (a0)           # Signed and unsigned comparisons differ
    amominu.w a1, a3, (a0)
    amomax.d.aq a1, a3, (a0)
    amomaxu.d.rl a1, a3, (a0)

    addi    a0, a0, 2
    amoadd.w a1, a3, (a0)           # Address misaligned
    lr.d    a1, (a0)                # Address misaligned

    #-----------------------------------------------------------------------------------------
    # "Zicsr" : each row of the table of when a CSR is read and written
    #-----------------------------------------------------------------------------------------
    li      a0, 0x55
    csrrw   x0, mscratch, a0        # Write
    csrrw   a1, mscratch, a0        # Read and write
    csrrs   a1, mscratch, x0        # Read
    csrrs   a1, mscratch, a0
    csrrc   a1, mscratch, x0
    csrrc   a1, mscratch, a0
    csrrwi  x0, mscratch, 3
    csrrwi  a1, mscratch, 3
    csrrsi  a1, mscratch, 0
    csrrsi  a1, mscratch, 3
    csrrci  a1, mscratch, 0
    csrrci  a1, mscratch, 3

    csrrs   a1, mvendorid, x0       # A read-only CSR can be read
    csrrs   a1, mvendorid, a0       # Illegal : written
    csrrw   a1, mvendorid, a0       # Illegal
    csrrci  a1, mvendorid, 1        # Illegal

    #-----------------------------------------------------------------------------------------
    # Base integer instructions, not compressed : each with each pair of integers
    #-----------------------------------------------------------------------------------------
    .option push
    .option norvc
    la      s0, integers
    la      s1, integers_end
1:  ld      a0, 0(s0)
    ld      a1, 8(s0)
    .irp    op, add, sub, sll, slt, sltu, xor, srl, sra, or, and, addw, subw, sllw, srlw, sraw
    \op     a2, a0, a1
    .endr
    .irp    op, addi, slti, sltiu, xori, ori, andi, addiw
    \op     a2, a0, -1
    \op     a2, a1, 1
    .endr
    .irp    op, slli, srli, srai
    \op     a2, a0, 63
    \op     a2, a0, 1
    .endr
    .irp    op, beq, bne, blt, bge, bltu, bgeu
    \op     a0, a1, 2f              # Forwards
2:
    .endr
    addi    s0, s0, 16
    bne     s0, s1, 1b              # Backwards

    # The idioms the specification names
    addi    x0, x0, 0               # nop
    addi    a2, a0, 0               # mv
    sltiu   a2, a0, 1               # seqz
    xori    a2, a0, -1              # not
    sltu    a2, x0, a0              # snez
    addiw   a2, a0, 0               # sext.w

    fence   rw, rw
    fence   iorw, iorw
    fence   r, w
    fence.tso
    .insn   4, 0x0100000f           # pause : a fence which is a hint (Zihintpause)

    #-----------------------------------------------------------------------------------------
    # Loads and stores : aligned, misaligned and to an address where there is no memory
    #-----------------------------------------------------------------------------------------
    la      a0, scratch
    .irp    op, lb, lh, lw, ld, lbu, lhu, lwu
    \op     a1, 0(a0)
    .endr
    .irp    op, sb, sh, sw, sd
    \op     a1, 8(a0)
    .endr

    lh      a1, 1(a0)               # Address misaligned
    lw      a1, 2(a0)
    ld      a1, 4(a0)
    sh      a1, 9(a0)
    sw      a1, 11(a0)
    sd      a1, 12(a0)

    li      a0, 0x40000000
    lw      a1, 0(a0)               # Access fault
    sw      a1, 0(a0)

    # The return address stack hints of jalr
    la      a0, 2f
    jalr    ra, 0(a0)               # Push
    la      t0, 3f
    jalr    ra, 0(t0)               # Pop then push
    j       4f
2:  jalr    t0, 0(ra)               # Pop then push
3:  jalr    x0, 0(ra)               # Pop
4:  la      ra, 5f
    jalr    ra, 1(ra)               # Push. The least significant bit of the target is cleared
    nop
5:  la      a0, 6f
    jalr    x0, 0(a0)               # Neither
6:  .option pop

    #-----------------------------------------------------------------------------------------
    # "C" : hints, which execute as no-ops, and reserved encodings, which are illegal
    #-----------------------------------------------------------------------------------------
    .insn   2, 0x0005               # c.nop with an immediate
    .insn   2, 0x0501               # c.addi a0, 0
    .insn   2, 0x4005               # c.li x0, 1
    .insn   2, 0x6005               # c.lui x0, 1
    .insn   2, 0x802a               # c.mv x0, a0
    .insn   2, 0x902a               # c.add x0, a0
    .insn   2, 0x0006               # c.slli x0, 1
    .insn   2, 0x8001               # c.srli s0, 0
    .insn   2, 0x8401               # c.srai s0, 0
    .insn   2, 0x4002               # c.lwsp x0 : reserved
    .insn   2, 0x0004               # c.addi4spn s1, 0 : reserved
    .insn   2, 0x6101               # c.addi16sp 0 : reserved
    .insn   2, 0x6081               # c.lui ra, 0 : reserved
    .insn   2, 0x2001               # c.addiw x0, 0 : reserved
    .insn   2, 0x6002               # c.ldsp x0 : reserved
    .insn   2, 0x8002               # c.jr x0 : reserved

    la      a5, 2f
    c.jalr  a5                      # Push
    c.j     3f
2:  c.jr    ra                      # Pop
3:  li      a0, 2
4:  c.addi  a0, -1
    c.bnez  a0, 4b                  # Taken backwards, then not taken
    c.beqz  a0, 5f                  # Taken forwards
    c.nop
5:  c.beqz  a5, 6f                  # Not taken
6:  c.bnez  a0, 6b                  # To itself (an offset of zero) : a0 is zero, not taken
    .option push
    .option norvc
7:  bne     a0, zero, 7b            # The same, of four bytes
    .option pop

    #-----------------------------------------------------------------------------------------
    # User mode
    #-----------------------------------------------------------------------------------------
    li      t0, 0x1800              # mstatus.MPP = user
    csrc    mstatus, t0
    la      t0, user
    csrw    mepc, t0
    mret

user:
    csrr    a1, fflags              # A user CSR
    csrr    a1, mscratch            # Illegal : a machine CSR
    csrw    mscratch, a1            # Illegal
    mret                            # Illegal
    ebreak                          # Breakpoint
    li      a0, 0x40000000
    ld      a1, 0(a0)               # Access fault
    sd      a1, 0(a0)
    la      a0, scratch
    ld      a1, 1(a0)               # Address misaligned
    sd      a1, 1(a0)
    .option push
    .option norvc
    ebreak                          # Not compressed
    .option pop
    ecall                           # Back to machine mode

    # Machine mode again
    ebreak
    .option push
    .option norvc
    ebreak
    .option pop
    ecall
    li      a0, 0
    j       exit

    #-----------------------------------------------------------------------------------------
    # Replaces the handler of crt0.S : return to the instruction after the one which trapped
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mepc
    lhu     t6, 0(t5)
    andi    t6, t6, 3
    addi    t5, t5, 2
    li      t4, 3
    bne     t6, t4, 1f              # A 16-bit instruction
    addi    t5, t5, 2
1:  csrw    mepc, t5

    csrr    t5, mcause
    li      t6, 8                   # Environment call from U-mode : return to M-mode
    bne     t5, t6, 2f
    li      t5, 0x1800
    csrs    mstatus, t5
2:  mret
