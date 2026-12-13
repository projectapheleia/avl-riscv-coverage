# Half precision coverage : a directed test of Zfh
#
#   main          Arithmetic, comparison and classification with each pair of values, both ways round
#                 The conversions, to and from the other formats and integers
#                 Each rounding mode, static and dynamic, and one which is not a rounding mode
#                 A value which is not NaN boxed, and loads and stores which are misaligned
#   trap_handler  Skip the instruction which trapped
#
# Instructions which trap are part of the test : their exception bins are what is being covered.

    .data
    .balign 8
scratch:
    .dword  0x8877665544332211, 0

# Pairs of half precision values. Each class is in the table, and is each operand as the pairs
# are used both ways round
halves:
    .half   0x3c00, 0x4200          # 1.0, 3.0 : an inexact quotient
    .half   0xbc00, 0x0000          # -1.0, 0.0 : divide by zero
    .half   0x0000, 0x8000          # 0.0, -0.0 : 0 / 0 is invalid. Zeros of opposite sign
    .half   0x7bff, 0x7bff          # The largest value : overflow
    .half   0x0400, 0x0400          # The smallest normal value : underflow
    .half   0x0401, 0x4200          # A quotient which is tiny and inexact : underflow
    .half   0x0001, 0xbc00          # The smallest subnormal value, -1.0
    .half   0x8001, 0x3c00          # A negative subnormal value, 1.0
    .half   0x7c00, 0xfc00          # +inf, -inf
    .half   0x7e00, 0x3c00          # Quiet NaN, 1.0
    .half   0x7c01, 0x7e00          # Signaling NaN, quiet NaN
    .half   0xc000, 0xc800          # -2.0, -8.0 : both negative
halves_end:

# Integers to convert to half precision, which holds 11 bits and nothing above 65504
    .balign 8
integers:
    .dword  0, 1, -1, 100, -100
    .dword  2049                    # 12 bits : inexact
    .dword  65536, -65536           # Beyond the range : overflow
    .dword  0x7fffffffffffffff
integers_end:

# Single and double precision values to convert to half precision
    .balign 8
doubles:
    .double 1.0, -2.5, 0.0, -0.0
    .double 0.1                     # Inexact
    .double 1.0e10, -1.0e10         # Overflow
    .double 1.0e-10                 # Underflow
    .double 1.0e-6                  # Subnormal in half precision
    .dword  0x7ff0000000000000, 0xfff0000000000000      # +inf, -inf
    .dword  0x7ff8000000000000, 0x7ff0000000000001      # Quiet NaN, signaling NaN
    .dword  0x0000000000000001, 0x8000000000000001      # Subnormal
doubles_end:

    .text
    .globl  main
main:
    #-----------------------------------------------------------------------------------------
    # Every instruction with each pair, both ways round. The flags are cleared before each, as
    # only a flag which is newly set can be seen
    #-----------------------------------------------------------------------------------------
    la      s0, halves
    la      s1, halves_end
1:  flh     fa0, 0(s0)
    flh     fa1, 2(s0)
    li      s2, 2
2:  .irp    op, fadd.h, fsub.h, fmul.h, fdiv.h, fmin.h, fmax.h, fsgnj.h, fsgnjn.h, fsgnjx.h
    csrwi   fflags, 0
    \op     fa2, fa0, fa1
    .endr
    .irp    op, feq.h, flt.h, fle.h
    csrwi   fflags, 0
    \op     a2, fa0, fa1
    .endr
    csrwi   fflags, 0
    fsqrt.h fa2, fa0
    .irp    op, fmadd.h, fmsub.h, fnmadd.h, fnmsub.h
    csrwi   fflags, 0
    \op     fa2, fa0, fa1, fa0
    csrwi   fflags, 0
    \op     fa2, fa1, fa1, fa0
    .endr
    fclass.h a2, fa0

    # To the other formats, and to integers
    .irp    op, fcvt.s.h, fcvt.d.h
    csrwi   fflags, 0
    \op     fa2, fa0
    .endr
    .irp    op, fcvt.w.h, fcvt.wu.h, fcvt.l.h, fcvt.lu.h
    csrwi   fflags, 0
    \op     a2, fa0, rtz
    .endr
    fmv.x.h a2, fa0
    fmv.h.x fa2, a2

    # The other way round
    fmv.h   fa3, fa0
    fmv.h   fa0, fa1
    fmv.h   fa1, fa3
    addi    s2, s2, -1
    bnez    s2, 2b

    addi    s0, s0, 4
    bne     s0, s1, 1b

    #-----------------------------------------------------------------------------------------
    # Integers to half precision
    #-----------------------------------------------------------------------------------------
    la      s0, integers
    la      s1, integers_end
1:  ld      a0, 0(s0)
    .irp    op, fcvt.h.w, fcvt.h.wu, fcvt.h.l, fcvt.h.lu
    csrwi   fflags, 0
    \op     fa2, a0
    .endr
    addi    s0, s0, 8
    bne     s0, s1, 1b

    #-----------------------------------------------------------------------------------------
    # Single and double precision to half precision
    #-----------------------------------------------------------------------------------------
    la      s0, doubles
    la      s1, doubles_end
1:  fld     fa0, 0(s0)
    csrwi   fflags, 0
    fcvt.h.d fa2, fa0
    fcvt.s.d fa1, fa0
    csrwi   fflags, 0
    fcvt.h.s fa2, fa1
    addi    s0, s0, 8
    bne     s0, s1, 1b

    # A signaling NaN, and subnormal values, in single precision
    .irp    bits, 0x7f800001, 0x00000001, 0x80000001
    li      a0, \bits
    fmv.w.x fa1, a0
    csrwi   fflags, 0
    fcvt.h.s fa2, fa1
    .endr

    #-----------------------------------------------------------------------------------------
    # Rounding modes
    #-----------------------------------------------------------------------------------------
    la      s0, halves
    flh     fa0, 0(s0)
    flh     fa1, 2(s0)
    li      a0, 2049

    # Static
    .irp    rm, rne, rtz, rdn, rup, rmm
    fdiv.h  fa2, fa0, fa1, \rm
    fsqrt.h fa2, fa1, \rm
    fmadd.h fa2, fa0, fa1, fa1, \rm
    fcvt.h.l fa2, a0, \rm
    fcvt.h.s fa2, fa0, \rm
    fcvt.w.h a2, fa2, \rm
    .endr
    .insn   r 0x53, 5, 0x0e, fa2, fa0, fa1      # fdiv.h with rm = 5 : reserved
    .insn   r 0x53, 6, 0x6a, fa2, a0, x2        # fcvt.h.l with rm = 6 : reserved

    # Dynamic. 5 is not a rounding mode : the instruction is illegal
    .irp    rm, 0, 1, 2, 3, 4, 5
    csrwi   frm, \rm
    fdiv.h  fa2, fa0, fa1
    fcvt.h.l fa2, a0
    .endr
    csrwi   frm, 0

    #-----------------------------------------------------------------------------------------
    # The upper bits of a half must be all ones. This is 1.0, but is treated as a NaN
    #-----------------------------------------------------------------------------------------
    li      a0, 0x3c00
    fmv.d.x fa0, a0
    fadd.h  fa2, fa0, fa1
    fadd.h  fa2, fa1, fa0
    fclass.h a2, fa2
    fcvt.s.h fa2, fa0
    feq.h   a2, fa0, fa0

    #-----------------------------------------------------------------------------------------
    # Loads and stores : aligned, misaligned and to an address where there is no memory
    #-----------------------------------------------------------------------------------------
    la      a0, scratch
    flh     fa0, 0(a0)
    fsh     fa0, 8(a0)
    flh     fa0, 1(a0)              # Address misaligned
    fsh     fa0, 9(a0)
    li      a0, 0x40000000
    flh     fa0, 0(a0)              # Access fault
    fsh     fa0, 0(a0)

    # The floating point state off (mstatus.FS) : every instruction is illegal
    la      a0, scratch
    li      t0, 0x6000
    csrc    mstatus, t0
    flh     fa0, 0(a0)
    fsh     fa0, 8(a0)
    fadd.h  fa2, fa1, fa0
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
    lhu     t6, 0(t5)
    andi    t6, t6, 3
    addi    t5, t5, 2
    li      t4, 3
    bne     t6, t4, 1f              # A 16-bit instruction
    addi    t5, t5, 2
1:  csrw    mepc, t5
    mret
