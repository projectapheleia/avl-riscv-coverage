# Floating point in integer registers : a directed test
#
#   main          For each precision : each pair of values through the arithmetic and comparisons,
#                 each value through the rest, each rounding mode; then the conversions between
#                 the precisions and from integers
#   trap_handler  (M) an illegal instruction : skip it
#
# The values are in the integer registers : a single precision value loaded with lw, a half
# precision one with lh (sign extended, as a result is written), a double with ld. fflags is cleared
# before each instruction, as the log shows only a flag which was clear.
#
# Any other trap fails the test.

    .option norvc

    .data
    .balign 8
# A value of each class : 1.0, -1.0, the smallest subnormal of each sign, 0, -0, inf, -inf, a quiet
# and a signaling NaN; then 3.0, the largest value and the smallest normal one
singles:
    .word   0x3f800000, 0xbf800000, 0x00000001, 0x80000001, 0, 0x80000000, 0x7f800000, 0xff800000
    .word   0x7fc00000, 0x7f800001, 0x40400000, 0x7f7fffff, 0x00800000
singles_end:
    .balign 8
doubles:
    .dword  0x3ff0000000000000, 0xbff0000000000000, 1, 0x8000000000000001, 0, 0x8000000000000000
    .dword  0x7ff0000000000000, 0xfff0000000000000, 0x7ff8000000000000, 0x7ff0000000000001
    .dword  0x4008000000000000, 0x7fefffffffffffff, 0x0010000000000000
doubles_end:
halves:
    .half   0x3c00, 0xbc00, 0x0001, 0x8001, 0, 0x8000, 0x7c00, 0xfc00, 0x7e00, 0x7c01, 0x4200, 0x7bff, 0x0400
halves_end:
    .balign 8
integers:
    .dword  0, 1, -1, 100, 0x8000000000000000, 0x7fffffffffffffff, 0x0123456789abcdef, 65536
integers_end:

    .text

.macro  op instr:vararg
    csrw    fflags, zero
    \instr
.endm

# Two values, in a0 and a1, through every instruction of two (or three) sources of format f
.macro  pair f
    op      fadd.\f a2, a0, a1
    op      fsub.\f a2, a0, a1
    op      fmul.\f a2, a0, a1
    op      fdiv.\f a2, a0, a1
    op      fsgnj.\f a2, a0, a1
    op      fsgnjn.\f a2, a0, a1
    op      fsgnjx.\f a2, a0, a1
    op      fmin.\f a2, a0, a1
    op      fmax.\f a2, a0, a1
    op      feq.\f a2, a0, a1
    op      flt.\f a2, a0, a1
    op      fle.\f a2, a0, a1
    op      fmadd.\f a2, a0, a1, a1
    op      fmsub.\f a2, a0, a1, a1
    op      fnmadd.\f a2, a0, a1, a1
    op      fnmsub.\f a2, a0, a1, a1
.endm

# One value, in a0, through every instruction of one source of format f
.macro  one f
    op      fsqrt.\f a2, a0
    op      fclass.\f a2, a0
    op      fcvt.w.\f a2, a0
    op      fcvt.wu.\f a2, a0
    op      fcvt.l.\f a2, a0
    op      fcvt.lu.\f a2, a0
.endm

# A precision : its table, the instruction which loads a value, its format, and the funct7 of its
# fdiv, for the reserved rounding modes
.macro  precision table, end, load, size, f, div
    la      s0, \table
1:  la      s1, \table
2:  \load   a0, 0(s0)
    \load   a1, 0(s1)
    pair    \f
    addi    s1, s1, \size
    la      t0, \end
    bltu    s1, t0, 2b
    addi    s0, s0, \size
    bltu    s0, t0, 1b

    la      s0, \table
3:  \load   a0, 0(s0)
    one     \f
    addi    s0, s0, \size
    la      t0, \end
    bltu    s0, t0, 3b

    # Each rounding mode, of 1 / 3 : static, dynamic with each mode in frm, and frm not valid
    la      t0, \table
    \load   a0, 0(t0)
    \load   a1, 10 * \size(t0)
    .irp    rm, rne, rtz, rdn, rup, rmm
    op      fdiv.\f a2, a0, a1, \rm
    .endr
    .irp    frm, 0, 1, 2, 3, 4
    csrwi   frm, \frm
    op      fdiv.\f a2, a0, a1, dyn
    .endr
    csrwi   frm, 5
    op      fdiv.\f a2, a0, a1, dyn
    csrwi   frm, 0
    .insn   r 0x53, 5, \div, a2, a0, a1           # The reserved encodings of rm
    .insn   r 0x53, 6, \div, a2, a0, a1
.endm

    .globl  main
main:
    precision singles, singles_end, lw, 4, s, 0x0c
    precision doubles, doubles_end, ld, 8, d, 0x0d
    precision halves, halves_end, lh, 2, h, 0x0e

    # --- Integers to each precision
    la      s0, integers
4:  ld      a0, 0(s0)
    .irp    f, s, d, h
    op      fcvt.\f\().w a2, a0
    op      fcvt.\f\().wu a2, a0
    op      fcvt.\f\().l a2, a0
    op      fcvt.\f\().lu a2, a0
    .endr
    addi    s0, s0, 8
    la      t0, integers_end
    bltu    s0, t0, 4b

    # --- Between the precisions
    la      s0, singles
    la      s1, doubles
    la      s2, halves
5:  lw      a0, 0(s0)
    ld      a1, 0(s1)
    lh      a3, 0(s2)
    op      fcvt.d.s a2, a0
    op      fcvt.h.s a2, a0
    op      fcvt.s.d a2, a1
    op      fcvt.h.d a2, a1
    op      fcvt.s.h a2, a3
    op      fcvt.d.h a2, a3
    addi    s0, s0, 4
    addi    s1, s1, 8
    addi    s2, s2, 2
    la      t0, halves_end
    bltu    s2, t0, 5b

    li      a0, 0
    ret

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    li      t1, 2                               # Illegal instruction
    bne     t0, t1, 1f
    csrr    t0, mepc
    addi    t0, t0, 4
    csrw    mepc, t0
    mret
1:  li      a0, 1
    j       exit
