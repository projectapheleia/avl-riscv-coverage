# BFloat16 : a directed test
#
#   main          The scalar conversions, then each vector instruction
#   trap_handler  (M) an illegal instruction : skip it
#
# Scalar : each conversion of each value of a table (a value of each class, and those which raise
# each flag), with each static rounding mode, the dynamic mode with each mode in frm, and with the
# reserved encodings and a frm which is not valid, which are illegal. fflags is cleared before each,
# as the log shows only a flag which was clear.
#
# Vector : each instruction on the tables as vectors of 16 elements, then with each LMUL, vl, tail
# and mask policy, a mask of all ones, of some and of none, each rounding mode, and a SEW other
# than 16 and a frm not valid, which are illegal. A product of two BFloat16 values is exact in
# single precision : the multiply-add raises underflow only with a product below the smallest
# subnormal, and overflow only with one above the largest value.
#
# Any other trap fails the test.

#define FS      0x6000

    .option norvc

    .data
    .balign 8
# Single precision : 1.0 first, which is exact, then a value of each class, then the largest value
# (overflow), a tiny inexact value (underflow) and an inexact value. NaN boxed in a register
singles:
    .word   0x3f800000, 0xff800000, 0xbf800000, 0x80400000, 0x80000000, 0x00000000, 0x00400000, 0x7f800000
    .word   0x7f800001, 0x7fc00000, 0x7f7fffff, 0x00400001, 0x3f800001, 0x3f800000, 0x3f800000, 0x3f800000

# BFloat16 : 1.0, a value of each class, the largest value and the smallest subnormal
halves:
    .half   0x3f80, 0xff80, 0xbf80, 0x8040, 0x8000, 0x0000, 0x0040, 0x7f80
    .half   0x7f81, 0x7fc0, 0x7f7f, 0x0001, 0x3f80, 0x3f80, 0x3f80, 0x3f80
# The other factor of the multiply-add : 1.0, but 2.0 against the largest value (overflow) and
# 2^-20 against the smallest subnormal (underflow)
factors:
    .half   0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80
    .half   0x3f80, 0x3f80, 0x4000, 0x3580, 0x3f80, 0x3f80, 0x3f80, 0x3f80
ones:
    .half   0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80
    .half   0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80, 0x3f80

# The registers of the scalar conversions, 64 bits each : single precision values then BFloat16,
# each NaN boxed, and last one of each which is not
    .balign 8
scalar_singles:
    .dword  0xffffffff3f800000, 0xffffffffff800000, 0xffffffffbf800000, 0xffffffff80400000
    .dword  0xffffffff80000000, 0xffffffff00000000, 0xffffffff00400000, 0xffffffff7f800000
    .dword  0xffffffff7f800001, 0xffffffff7fc00000, 0xffffffff7f7fffff, 0xffffffff00400001
    .dword  0xffffffff3f800001, 0x000000003f800000
scalar_singles_end:
scalar_halves:
    .dword  0xffffffffffff3f80, 0xffffffffffffff80, 0xffffffffffffbf80, 0xffffffffffff8040
    .dword  0xffffffffffff8000, 0xffffffffffff0000, 0xffffffffffff0040, 0xffffffffffff7f80
    .dword  0xffffffffffff7f81, 0xffffffffffff7fc0, 0x0000000000003f80
scalar_halves_end:
# The scalar of .vf which makes a product overflow (2.0, against the largest value) and underflow
# (2^-20, against the smallest subnormal)
vf_factors:
    .dword  0xffffffffffff4000, 0xffffffffffff3580

    .text

# Each value of a table through an instruction, fflags cleared before each
.macro  each table, end, instr:vararg
    la      s0, \table
    la      s1, \end
1:  fld     fa0, 0(s0)
    csrw    fflags, zero
    \instr
    addi    s0, s0, 8
    bltu    s0, s1, 1b
.endm

# A scalar conversion with each rounding mode : static, dynamic with each frm, reserved and invalid.
# Each is written as its encoding, funct7 and rs2, with the rm field : gas takes no rounding mode for
# fcvt.s.bf16, which is exact, but the field is still decoded
.macro  scalar table, end, funct7, rs2
    .irp    rm, 0, 1, 2, 3, 4
    each    \table, \end, .insn r 0x53, \rm, \funct7, fa1, fa0, f\rs2
    .endr
    .irp    frm, 0, 1, 2, 3, 4
    csrwi   frm, \frm
    each    \table, \end, .insn r 0x53, 7, \funct7, fa1, fa0, f\rs2
    .endr
    csrwi   frm, 5                              # Not a rounding mode : dyn is illegal
    .insn   r 0x53, 7, \funct7, fa1, fa0, f\rs2
    csrwi   frm, 0
    .insn   r 0x53, 5, \funct7, fa1, fa0, f\rs2  # The reserved encodings of rm
    .insn   r 0x53, 6, \funct7, fa1, fa0, f\rs2
.endm

# A vector instruction with each configuration : \instr unmasked, \masked under v0
.macro  configurations instr, masked
    li      a5, 1
    .irp    lmul, mf4, mf2, m1, m2, m4
    vsetvli t0, a5, e16, \lmul, ta, ma
    csrw    fflags, zero
    \instr
    .endr
    vsetvli t0, zero, e16, m1, tu, mu           # vl zero, partial and vlmax, tail undisturbed
    li      a5, 0
    vsetvli t0, a5, e16, m1, tu, mu
    \instr
    li      a5, 3
    vsetvli t0, a5, e16, m1, tu, mu
    \instr
    li      a5, -1
    vsetvli t0, a5, e16, m1, tu, mu
    \instr
    li      a5, 8                               # The masks : all ones, some and none
    vsetvli t0, a5, e16, m1, ta, mu
    vmv.v.i v0, -1
    \masked
    vmv.v.i v0, 5
    \masked
    vmv.v.i v0, 0
    \masked
    vsetvli t0, a5, e16, m1, ta, ma
    vmv.v.i v0, 5
    \masked
    .irp    frm, 1, 2, 3, 4                     # Each rounding mode
    csrwi   frm, \frm
    \instr
    .endr
    csrwi   frm, 5                              # Illegal : frm not valid, and a SEW of 32
    \instr
    csrwi   frm, 0
    vsetvli t0, a5, e32, m1, ta, ma
    \instr
.endm

    .globl  main
main:
    # --- Scalar
    scalar  scalar_singles, scalar_singles_end, 0x22, 8     # fcvt.bf16.s
    scalar  scalar_halves, scalar_halves_end, 0x20, 6       # fcvt.s.bf16

    # With the floating point state off, both are illegal
    li      t0, FS
    csrc    mstatus, t0
    fcvt.bf16.s fa1, fa0
    fcvt.s.bf16 fa1, fa0
    li      t0, FS
    csrs    mstatus, t0

    # --- Vector : the tables as vectors of 16 elements
    li      a5, 16
    vsetvli t0, a5, e32, m4, ta, ma
    la      t1, singles
    vle32.v v8, (t1)
    vsetvli t0, a5, e16, m2, ta, ma
    la      t1, halves
    vle16.v v4, (t1)
    la      t1, factors
    vle16.v v16, (t1)
    la      t1, ones
    vle16.v v20, (t1)

    csrw    fflags, zero
    vfncvtbf16.f.f.w v12, v8                    # Single precision to BFloat16
    csrw    fflags, zero
    vfwcvtbf16.f.f.v v24, v4                    # BFloat16 to single precision

    # The multiply-add, into -0.0 : the classes of vs2, and then those of vs1
    li      t1, 0x80000000
    vsetvli t0, a5, e32, m4, ta, ma
    vmv.v.x v24, t1
    vsetvli t0, a5, e16, m2, ta, ma
    csrw    fflags, zero
    vfwmaccbf16.vv v24, v16, v4
    vsetvli t0, a5, e32, m4, ta, ma
    vmv.v.x v24, t1
    vsetvli t0, a5, e16, m2, ta, ma
    csrw    fflags, zero
    vfwmaccbf16.vv v24, v4, v20

    # .vf : the classes of vs2, times 1.0, into -0.0
    vsetvli t0, a5, e32, m4, ta, ma
    vmv.v.x v24, t1
    vsetvli t0, a5, e16, m2, ta, ma
    la      t2, scalar_halves
    fld     fa0, 0(t2)
    csrw    fflags, zero
    vfwmaccbf16.vf v24, fa0, v4
    la      t2, vf_factors
    fld     fa0, 0(t2)
    csrw    fflags, zero
    vfwmaccbf16.vf v24, fa0, v4                 # Overflow
    fld     fa0, 8(t2)
    csrw    fflags, zero
    vfwmaccbf16.vf v24, fa0, v4                 # Underflow

    # The scalar of .vf : each value, as one element
    li      a5, 1
    vsetvli t0, a5, e16, m1, ta, ma
    each    scalar_halves, scalar_halves_end, vfwmaccbf16.vf v24, fa0, v20

    configurations "vfncvtbf16.f.f.w v12, v8", "vfncvtbf16.f.f.w v12, v8, v0.t"
    configurations "vfwcvtbf16.f.f.v v24, v4", "vfwcvtbf16.f.f.v v24, v4, v0.t"
    configurations "vfwmaccbf16.vv v24, v16, v4", "vfwmaccbf16.vv v24, v16, v4, v0.t"
    configurations "vfwmaccbf16.vf v24, fa0, v4", "vfwmaccbf16.vf v24, fa0, v4, v0.t"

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
