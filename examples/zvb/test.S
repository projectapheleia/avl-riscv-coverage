# Vector bit manipulation : a directed test
#
#   main          Each instruction on the tables at each width, then with each configuration
#   trap_handler  (M) an illegal instruction : skip it
#
# The tables are of 16 elements at each width, loaded with an LMUL of 8 :
#
#   values   min, -1, 0, 1, max, 2, min + 1, max - 1, 0x40..., 0xfe..., then others. Each is an extreme
#            or one from it, and each count of leading and trailing zeros and of ones is reached by one of them
#   amounts  0, 1, 3, SEW - 1, SEW + 1, 2 SEW - 1, 2 SEW + 1 : each class of a rotate amount
#            (top SEW - 1) and of a widening shift amount (top 2 SEW - 1)
#
# vs2 is v8, vs1 v16 and vd v24. Each instruction is then executed with each LMUL, vl, tail and
# mask policy, and illegal : with a SEW it does not allow, or with vtype not valid.
#
# Any other trap fails the test.

    .option norvc

    .data
    .balign 8
values8:
    .byte   0x80, 0xff, 0, 1, 0x7f, 2, 0x81, 0x7e, 0x40, 0xfe, 0x55, 0x0f, 5, 6, 7, 8
values16:
    .half   0x8000, 0xffff, 0, 1, 0x7fff, 2, 0x8001, 0x7ffe, 0x4000, 0xfffe, 0x5555, 0x0f0f, 5, 6, 7, 8
values32:
    .word   0x80000000, 0xffffffff, 0, 1, 0x7fffffff, 2, 0x80000001, 0x7ffffffe, 0x40000000, 0xfffffffe, 0x55555555, 0x0f0f0f0f, 5, 6, 7, 8
values64:
    .dword  0x8000000000000000, -1, 0, 1, 0x7fffffffffffffff, 2, 0x8000000000000001, 0x7ffffffffffffffe
    .dword  0x4000000000000000, -2, 0x5555555555555555, 0x0f0f0f0f0f0f0f0f, 5, 6, 7, 8
amounts8:
    .byte   0, 1, 3, 7, 9, 15, 17, 0, 0, 0, 0, 0, 0, 0, 0, 0
amounts16:
    .half   0, 1, 3, 15, 17, 31, 33, 0, 0, 0, 0, 0, 0, 0, 0, 0
amounts32:
    .word   0, 1, 3, 31, 33, 63, 65, 0, 0, 0, 0, 0, 0, 0, 0, 0
amounts64:
    .dword  0, 1, 3, 63, 65, 127, 129, 0, 0, 0, 0, 0, 0, 0, 0, 0

    .text

# The tables at width \sew : values to vs2, amounts to vs1, 16 elements with an LMUL of 8
.macro  tables sew
    li      a5, 16
    vsetvli t0, a5, e\sew, m8, ta, ma
    la      t1, values\sew
    vle\sew\().v v8, (t1)
    la      t1, amounts\sew
    vle\sew\().v v16, (t1)
.endm

# A vector instruction with each configuration : \instr unmasked, \masked under v0, at width \sew
# with each LMUL of \lmuls, and illegal at \illegal (a width, or vill for a vtype not valid)
.macro  configurations sew, lmuls, illegal, instr, masked
    li      a5, 1
    .irp    lmul, \lmuls
    vsetvli t0, a5, e\sew, \lmul, ta, ma
    \instr
    .endr
    li      a5, 0                               # vl zero, partial and vlmax, tail undisturbed
    vsetvli t0, a5, e\sew, m1, tu, mu
    \instr
    li      a5, 3
    vsetvli t0, a5, e\sew, m1, tu, mu
    \instr
    li      a5, -1
    vsetvli t0, a5, e\sew, m1, tu, mu
    \instr
    li      a5, 2                               # The masks : all ones, some and none
    vsetvli t0, a5, e\sew, m1, ta, mu
    vmv.v.i v0, -1
    \masked
    vmv.v.i v0, 1
    \masked
    vmv.v.i v0, 0
    \masked
    vsetvli t0, a5, e\sew, m1, ta, ma
    vmv.v.i v0, 1
    \masked
    .ifc    \illegal, vill
    li      t1, 7 << 3                          # A reserved SEW : vill
    vsetvl  t0, a5, t1
    .else
    vsetvli t0, a5, e\illegal, m1, ta, ma
    .endif
    \instr
.endm

# An instruction of two vector sources at each width of \sews : values and amounts, then values and
# zero, then all ones and values
.macro  vv name, sews
    .irp    sew, \sews
    tables  \sew
    \name   v24, v8, v16
    vmv.v.i v16, 0
    \name   v24, v8, v16
    vmv.v.v v16, v8
    vmv.v.i v8, -1
    \name   v24, v8, v16
    .endr
.endm

# An instruction of one vector source at each width
.macro  v name
    .irp    sew, 8, 16, 32, 64
    tables  \sew
    \name   v24, v8
    .endr
.endm

# A scalar source of each extreme at width 64, or of each amount at width 8. In RV32 (the zvb32
# example) a register is 32 bits and is sign extended to SEW : the extremes are those of 32 bits
#if __riscv_xlen == 32
#define EXTREMES 0x80000000, 0x80000001, -1, 0, 1, 0x7ffffffe, 0x7fffffff
#else
#define EXTREMES 0x8000000000000000, 0x8000000000000001, -1, 0, 1, 0x7ffffffffffffffe, 0x7fffffffffffffff
#endif
.macro  vx_values name, sew
    tables  \sew
    .irp    x, EXTREMES
    li      t1, \x
    \name   v24, v8, t1
    .endr
.endm

.macro  vx_amounts name, top, beyond
    tables  8
    .irp    x, 0, 1, 3, \top, \beyond
    li      t1, \x
    \name   v24, v8, t1
    .endr
.endm

.macro  vi_amounts name, top, beyond
    tables  8
    .irp    x, 0, 1, 3, \top, \beyond
    \name   v24, v8, \x
    .endr
.endm

# An instruction with a scalar or immediate \operand, once at each width of \sews
.macro  widths name, sews, operand
    .irp    sew, \sews
    tables  \sew
    li      t1, 1
    \name   v24, v8, \operand
    .endr
.endm

    .globl  main
main:
    # --- Zvbb
    vv      vandn.vv, "8, 16, 32, 64"
    vx_values vandn.vx, 64
    v       vbrev.v
    v       vbrev8.v
    v       vrev8.v
    v       vclz.v
    v       vctz.v
    v       vcpop.v
    vv      vrol.vv, "8, 16, 32, 64"
    vv      vror.vv, "8, 16, 32, 64"
    vx_amounts vrol.vx, 7, 9
    vx_amounts vror.vx, 7, 9
    vi_amounts vror.vi, 7, 9
    vv      vwsll.vv, "8, 16, 32"
    vx_amounts vwsll.vx, 15, 17
    vi_amounts vwsll.vi, 15, 17

    widths  vandn.vx, "8, 16, 32", t1
    .irp    op, vrol.vx, vror.vx
    widths  \op, "16, 32, 64", t1
    .endr
    widths  vror.vi, "16, 32, 64", 1
    widths  vwsll.vx, "16, 32", t1
    widths  vwsll.vi, "16, 32", 1

    # --- Zvbc : 64 bits alone
    vv      vclmul.vv, 64
    vv      vclmulh.vv, 64
    vx_values vclmul.vx, 64
    vx_values vclmulh.vx, 64

    # --- Each configuration
    li      t1, 1
    configurations 8, "mf8, mf4, mf2, m1, m2, m4, m8", vill, "vandn.vv v24, v8, v16", "vandn.vv v24, v8, v16, v0.t"
    configurations 8, "mf8, mf4, mf2, m1, m2, m4, m8", vill, "vandn.vx v24, v8, t1", "vandn.vx v24, v8, t1, v0.t"
    .irp    op, vbrev.v, vbrev8.v, vrev8.v, vclz.v, vctz.v, vcpop.v
    configurations 8, "mf8, mf4, mf2, m1, m2, m4, m8", vill, "\op v24, v8", "\op v24, v8, v0.t"
    .endr
    .irp    op, vrol.vv, vror.vv
    configurations 8, "mf8, mf4, mf2, m1, m2, m4, m8", vill, "\op v24, v8, v16", "\op v24, v8, v16, v0.t"
    .endr
    .irp    op, vrol.vx, vror.vx
    configurations 8, "mf8, mf4, mf2, m1, m2, m4, m8", vill, "\op v24, v8, t1", "\op v24, v8, t1, v0.t"
    .endr
    configurations 8, "mf8, mf4, mf2, m1, m2, m4, m8", vill, "vror.vi v24, v8, 1", "vror.vi v24, v8, 1, v0.t"
    configurations 8, "mf8, mf4, mf2, m1, m2, m4", 64, "vwsll.vv v24, v8, v16", "vwsll.vv v24, v8, v16, v0.t"
    configurations 8, "mf8, mf4, mf2, m1, m2, m4", 64, "vwsll.vx v24, v8, t1", "vwsll.vx v24, v8, t1, v0.t"
    configurations 8, "mf8, mf4, mf2, m1, m2, m4", 64, "vwsll.vi v24, v8, 1", "vwsll.vi v24, v8, 1, v0.t"
    .irp    op, vclmul.vv, vclmulh.vv
    configurations 64, "m1, m2, m4, m8", 32, "\op v24, v8, v16", "\op v24, v8, v16, v0.t"
    .endr
    .irp    op, vclmul.vx, vclmulh.vx
    configurations 64, "m1, m2, m4, m8", 32, "\op v24, v8, t1", "\op v24, v8, t1, v0.t"
    .endr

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
    li      t1, 1                               # The scalar the configurations use
    mret
1:  li      a0, 1
    j       exit
