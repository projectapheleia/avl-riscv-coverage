# Zfa coverage : a directed test of the additional floating point instructions, on RV32
#
#   main          Every constant of fli, in each format
#                 Minimum, maximum and the quiet comparisons with each pair of values, both ways round
#                 Rounding to an integer : each value, each rounding mode
#                 The modular conversion of a double to a word
#                 A double moved to and from a pair of integer registers
#   trap_handler  Skip the instruction which trapped (a rounding mode which is not one)

    .data
    .balign 8

# Pairs of doubles, converted to each format. Each class is in the table, and is each operand as
# the pairs are used both ways round
pairs:
    .double 1.0, 3.0
    .double -1.5, 0.0
    .double 0.0, -0.0                                   # Zeros of opposite sign
    .double 2.5, -2.5                                   # A tie
    .double 0.25, -0.25                                 # Rounds to a zero of either sign
    .dword  0x0000000000000001, 0x8000000000000001      # Subnormal
    .dword  0x7ff0000000000000, 0xfff0000000000000      # +inf, -inf
    .dword  0x7ff8000000000000, 0x3ff0000000000000      # Quiet NaN, 1.0
    .dword  0x7ff0000000000001, 0x7ff8000000000000      # Signaling NaN, quiet NaN
    .double -2.0, -8.0
    .double 0.0, 0.0                                    # The same value twice : the minimum and maximum are of its class
    .double -0.0, -0.0
    .dword  0x0000000000000001, 0x0000000000000001
    .dword  0x8000000000000001, 0x8000000000000001
    .dword  0x7ff0000000000000, 0x7ff0000000000000
    .dword  0xfff0000000000000, 0xfff0000000000000
pairs_end:

# Doubles to convert to a word
modular:
    .double 0.0, 1.0, -1.0, 100.0, -100.0               # Exact
    .double 1.5, -1.5, 0.25                             # A fraction is discarded
    .double 2147483647.0, -2147483648.0                 # The extremes of a word
    .double 2147483646.0, -2147483647.0                 # One from each extreme of a word
    .double 2147483648.0                                # One beyond : the most negative word
    .double 4294967297.0                                # 2^32 + 1 : 1
    .double 8589934591.5                                # 2^33 - 0.5 : -1
    .double 1.0e300                                     # No bit of it is in the low 32
    .dword  0x7ff0000000000000, 0xfff0000000000000      # +inf, -inf
    .dword  0x7ff8000000000000, 0x7ff0000000000001      # Quiet NaN, signaling NaN
    .dword  0x0000000000000001, 0x8000000000000001      # Subnormal
    .double -0.0
    .dword  0xffffffff00000000, 0x0000000100000000, 0x7fffffff00000000      # Upper halves of -1, 1 and the most positive word
    .dword  0x8000000100000000, 0x7ffffffe00000000      # Upper halves of one from each extreme of a word
modular_end:

# One format with each pair : minimum, maximum and the quiet comparisons, then rounding
    .macro  format f
    csrwi   fflags, 0
    fminm.\f fa2, fa0, fa1
    csrwi   fflags, 0
    fmaxm.\f fa2, fa0, fa1
    csrwi   fflags, 0
    fleq.\f a2, fa0, fa1
    csrwi   fflags, 0
    fltq.\f a2, fa0, fa1
    .irp    rm, rne, rtz, rdn, rup, rmm
    csrwi   fflags, 0
    fround.\f fa2, fa0, \rm
    csrwi   fflags, 0
    froundnx.\f fa2, fa0, \rm
    .endr
    .endm

    .text
    .globl  main
main:
    #-----------------------------------------------------------------------------------------
    # Every constant. Two of the smallest are subnormal in half precision
    #-----------------------------------------------------------------------------------------
    .irp    c, -1.0, min, 1.52587890625e-05, 3.0517578125e-05, 0.00390625, 0.0078125, 0.0625, 0.125
    fli.h   fa0, \c
    fli.s   fa0, \c
    fli.d   fa0, \c
    .endr
    .irp    c, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.625, 0.75, 0.875
    fli.h   fa0, \c
    fli.s   fa0, \c
    fli.d   fa0, \c
    .endr
    .irp    c, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0
    fli.h   fa0, \c
    fli.s   fa0, \c
    fli.d   fa0, \c
    .endr
    .irp    c, 8.0, 16.0, 128.0, 256.0, 32768.0, 65536.0, inf, nan
    fli.h   fa0, \c
    fli.s   fa0, \c
    fli.d   fa0, \c
    .endr

    #-----------------------------------------------------------------------------------------
    # Each pair, in each format, both ways round. The flags are cleared before each instruction,
    # as only a flag which is newly set can be seen
    #-----------------------------------------------------------------------------------------
    la      s0, pairs
    la      s1, pairs_end
1:  fld     fs0, 0(s0)
    fld     fs1, 8(s0)
    li      s2, 2

2:  fmv.d   fa0, fs0
    fmv.d   fa1, fs1
    format  d
    fcvt.s.d fa0, fs0
    fcvt.s.d fa1, fs1
    format  s
    fcvt.h.d fa0, fs0
    fcvt.h.d fa1, fs1
    format  h

    # The other way round
    fmv.d   fa3, fs0
    fmv.d   fs0, fs1
    fmv.d   fs1, fa3
    addi    s2, s2, -1
    bnez    s2, 2b

    addi    s0, s0, 16
    bne     s0, s1, 1b

    # Signaling NaNs in single and half precision : a conversion would have made them quiet
    li      a0, 0x7f800001
    fmv.w.x fa0, a0
    fli.s   fa1, 1.0
    format  s
    li      a0, 0x7c01
    fmv.h.x fa0, a0
    fli.h   fa1, 1.0
    format  h

    #-----------------------------------------------------------------------------------------
    # The dynamic rounding mode. 5 is not a rounding mode : the instruction is illegal
    #-----------------------------------------------------------------------------------------
    fli.d   fa0, 2.5
    .irp    rm, 0, 1, 2, 3, 4, 5
    csrwi   frm, \rm
    fround.d fa2, fa0
    froundnx.d fa2, fa0
    .endr
    csrwi   frm, 0

    # 5 and 6 of the rm field are reserved : the instruction is illegal
    .insn   r 0x53, 5, 0x21, fa2, fa0, x4       # fround.d with rm = 5
    .insn   r 0x53, 6, 0x21, fa2, fa0, x5       # froundnx.d with rm = 6

    #-----------------------------------------------------------------------------------------
    # A single which is not NaN boxed is treated as a NaN
    #-----------------------------------------------------------------------------------------
    la      s0, pairs
    fld     fa0, 0(s0)              # The lower half of 1.0, as a double, is zero
    fli.s   fa1, 1.0
    fminm.s fa2, fa0, fa1
    fleq.s  a2, fa0, fa1
    fround.s fa2, fa0

    #-----------------------------------------------------------------------------------------
    # The modular conversion, and the halves of each double moved out and back
    #-----------------------------------------------------------------------------------------
    la      s0, modular
    la      s1, modular_end
1:  fld     fa0, 0(s0)
    csrwi   fflags, 0
    fcvtmod.w.d a2, fa0, rtz
    fmv.x.w a0, fa0                 # The lower half, as RV32 has always moved it
    fmvh.x.d a1, fa0
    fmvp.d.x fa1, a0, a1
    addi    s0, s0, 8
    bne     s0, s1, 1b

    fmvp.d.x fa1, a1, a1            # Both halves from one register

    #-----------------------------------------------------------------------------------------
    # The floating point state off (mstatus.FS) : every instruction is illegal
    #-----------------------------------------------------------------------------------------
    li      t0, 0x6000
    csrc    mstatus, t0
    .irp    f, s, d, h
    fli.\f  fa2, 1.0
    fminm.\f fa2, fa0, fa1
    fmaxm.\f fa2, fa0, fa1
    fround.\f fa2, fa0
    froundnx.\f fa2, fa0
    fleq.\f a2, fa0, fa1
    fltq.\f a2, fa0, fa1
    .endr
    fcvtmod.w.d a2, fa0, rtz
    fmvh.x.d a1, fa0
    fmvp.d.x fa1, a0, a1
    li      t0, 0x2000
    csrs    mstatus, t0

    li      a0, 0
    ret

    #-----------------------------------------------------------------------------------------
    # Skip the instruction which trapped
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mepc
    addi    t5, t5, 4
    csrw    mepc, t5
    mret
