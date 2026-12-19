# Vector coverage : a directed test of the V extension
#
#   main            The sweep : four passes over every element width and register group. A pass
#                   sets the tail and mask policies, the mask, the rounding modes and which values
#                   come first in the vectors; the vector length is none, one, all but one or all
#                   of the elements, by turn. With each configuration every instruction is run,
#                   legal with it or not
#                   Every instruction with a configuration which is not supported (vill)
#                   Every instruction with a scalar, with every scalar
#                   The loads and stores with a stride of zero (x0, and a register holding zero)
#                   and a negative one, resumed part way through, at a misaligned address, where
#                   there is no memory, and across the end of memory
#                   The instructions on masks, with every pair of a set of masks
#                   The configuration instructions
#   configure       Set vtype and vl for a width, group, pass and kind of length
#   load_*          Fill the source registers from the tables
#   int_vv ...      The blocks of instructions : each instruction once, unmasked and masked
#   trap_handler    Skip the instruction which trapped
#
# Compiled with Zvfh (the zvfh example) the floating point values and scalars of 16 bits are
# half precision, and the sweep of the scalars includes them. Without it they are integers,
# and the floating point instructions are illegal at that width. With Zvfh the test also ends
# with a half precision sum, and fails if the result is not the one expected.
#
# Instructions which trap are part of the test : an instruction is illegal with most of the
# configurations it is run with, and a load or store is run where it must raise an exception.
#
# The registers of the blocks : v0 the mask, v8 the destination, v16 and v24 the sources, a2 and
# fa2 the scalars, a0 the address of a load or store and a3 its stride.

#define END 0x100000000             /* The end of the memory of spike : 2GiB from 0x80000000 */

    .data
    .balign 16

    # The integer values, at each width. In pairs, so that as elements of twice the width they are
    # also 1, the most negative, the most positive, -1 and 0. Each table is 256 bytes. The second
    # sixteen values, which a group of more than one register reaches, are one from each extreme,
    # alone and as elements of twice the width (1 and the most negative, -2 and the most positive).
    # A table of 64 bits has them among its first sixteen : no group reaches beyond. Its seventh and
    # eighth hold them as words, halves and bytes, the elements an extension of 64 bits reaches
ints8:
    .rept   8
    .byte   1, 0, 0, 0x80, -1, 0x7f, -1, -1, 0, 0, 0x7f, 0x80, 5, -5, -1, -1
    .byte   0x81, 0x7e, 1, 0x80, -2, 0x7f, 0, 0, 0x7e, 0x81, 1, 0x80, -2, 0x7f, -1, -1
    .endr
ints16:
    .rept   4
    .half   1, 0, 0, 0x8000, -1, 0x7fff, -1, -1, 0, 0, 0x7fff, 0x8000, 5, -5, -1, -1
    .half   0x8001, 0x7ffe, 1, 0x8000, -2, 0x7fff, 0, 0, 0x7ffe, 0x8001, 1, 0x8000, -2, 0x7fff, -1, -1
    .endr
ints32:
    .rept   2
    .word   1, 0, 0, 0x80000000, -1, 0x7fffffff, -1, -1, 0, 0, 0x7fffffff, 0x80000000, 5, -5, -1, -1
    .word   0x80000001, 0x7ffffffe, 1, 0x80000000, -2, 0x7fffffff, 0, 0, 0x7ffffffe, 0x80000001, 1, 0x80000000, -2, 0x7fffffff, -1, -1
    .endr
ints64:
    .rept   2
    .dword  1, 0, 0, 0x8000000000000000, -1, 0x7fffffffffffffff, 0x7ffffffe80000001, 0x7ffe80017e81817e
    .dword  0, 0, 0x7fffffffffffffff, 0x8000000000000000, 5, -5, 0x8000000000000001, 0x7ffffffffffffffe
    .endr

    # The floating point values : every class, the largest and smallest normal values, and values
    # which round
f32:
    .rept   4
    .word   0x7f800000, 0xff800000, 0x3fc00000, 0xc0200000      # +inf, -inf, 1.5, -2.5
    .word   0x00000001, 0x80000001, 0x80000000, 0x00000000      # The smallest subnormals, -0, +0
    .word   0x7f800001, 0x7fc00000, 0x7f7fffff, 0x00800000      # sNaN, qNaN, the largest and smallest normal
    .word   0x3f800000, 0xbf800000, 0xff7fffff, 0x3eaaaaab      # 1, -1, the most negative, 1/3
    .endr
f64:
    .rept   2
    .dword  0x7ff0000000000000, 0xfff0000000000000, 0x3ff8000000000000, 0xc004000000000000
    .dword  0x0000000000000001, 0x8000000000000001, 0x8000000000000000, 0x0000000000000000
    .dword  0x7ff0000000000001, 0x7ff8000000000000, 0x7fefffffffffffff, 0x0010000000000000
    # The most negative, then values which are subnormal in single precision, and 1/3
    .dword  0xffefffffffffffff, 0xb740000000000000, 0x3740000000000000, 0x3fd5555555555555
    .endr

    # Offsets of an indexed load or store : small, whatever the width they are read at
indices:
    .dword  0, 8, 16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112, 120

    # The mask of each pass : all set, mixed, all clear, mixed
masks:
    .fill   16, 1, 0xff
    .fill   16, 1, 0x55
    .fill   16, 1, 0x00
    .fill   16, 1, 0x33

    # Masks as operands : none, all, the first bit, the last of sixteen, one between, several
patterns:
    .fill   16, 1, 0x00
    .fill   16, 1, 0xff
    .byte   0x01, 0x00, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    .byte   0x00, 0x80, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    .byte   0x10, 0x00, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    .byte   0x50, 0x05, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0

    # How far into the floating point values vs1 starts, by pass. The distance from vs2 is 6, 3,
    # 1 and 7 : +0 meets a negative value, and in the pass which rounds down -0 meets +0 and 1
    # meets -1
vs1_starts:
    .byte   6, 5, 5, 13

    .balign 8
int_tables:     .dword  ints8, ints16, ints32, ints64
    # Half precision, with Zvfh (the zvfh example) : the same values as f32
#ifdef __riscv_zvfh
f16:
    .rept   8
    .half   0x7c00, 0xfc00, 0x3e00, 0xc100                      # +inf, -inf, 1.5, -2.5
    .half   0x0001, 0x8001, 0x8000, 0x0000                      # The smallest subnormals, -0, +0
    .half   0x7c01, 0x7e00, 0x7bff, 0x0400                      # sNaN, qNaN, the largest and smallest normal
    .half   0x3c00, 0xbc00, 0xfbff, 0x3555                      # 1, -1, the most negative, 1/3
    .endr
#define F16 f16
#else
#define F16 ints16
#endif

fp_tables:      .dword  ints8, F16, f32, f64            # There is no format of 8 bits, or without Zvfh of 16
wide_tables:    .dword  F16, f32, f64, f64              # The format of twice the width
seg_blocks:     .dword  seg_8, seg_16, seg_32, seg_64

    # The loads and stores which must raise an exception, or do something unusual : the address,
    # the stride, and the element to resume from
cases:
    .dword  buffer + 1024, 0, 0                         # A stride of zero
    .dword  buffer + 1024, -8, 0                        # A negative stride
    .dword  buffer, 8, 1                                # Resumed at element 1
    .dword  buffer + 1, 8, 0                            # Misaligned
    .dword  0x70000000, 8, 0                            # No memory
    # The end of memory : after the first element of a segment of each number of fields
    .dword  END - 8, 8, 0
    .dword  END - 16, 8, 0
    .dword  END - 24, 8, 0
    .dword  END - 32, 8, 0
    .dword  END - 40, 8, 0
    .dword  END - 48, 8, 0
    .dword  END - 56, 8, 0
    .dword  END - 64, 8, 0
cases_end:

buffer:
    .fill   4096, 1, 0

# An instruction unmasked, and masked
    .macro  both ops:vararg
    \ops
    \ops, v0.t
    .endm

# A floating point instruction, unmasked and masked. The flags are cleared before each : only
# one newly set is seen
    .macro  fboth ops:vararg
    csrw    fflags, x0
    \ops
    csrw    fflags, x0
    \ops, v0.t
    .endm

# A fused multiply-add, which also reads its destination : values are put there first. Those of
# twice the width for a widening one
    .macro  fmacc ops:vararg
    vl8re8.v v8, (a6)
    csrw    fflags, x0
    \ops
    vl8re8.v v8, (a6)
    csrw    fflags, x0
    \ops, v0.t
    .endm

    .macro  fwmacc ops:vararg
    vl8re8.v v8, (a7)
    csrw    fflags, x0
    \ops
    vl8re8.v v8, (a7)
    csrw    fflags, x0
    \ops, v0.t
    .endm

# A load or store, unmasked and masked. The configuration is set again before each, as a
# fault-only-first load can reduce vl, and then the element to start from
    .macro  mem ops:vararg
    vsetvl  x0, s7, s4
    csrw    vstart, t6
    \ops
    .endm

    .macro  mboth ops:vararg
    mem     \ops
    mem     \ops, v0.t
    .endm

# The segment loads and stores of a number of fields and a width
    .macro  segs nf, eew
    mboth   vlseg\nf\()e\eew\().v v8, (a0)
    mboth   vlseg\nf\()e\eew\()ff.v v8, (a0)
    mboth   vsseg\nf\()e\eew\().v v8, (a0)
    mboth   vlsseg\nf\()e\eew\().v v8, (a0), a3
    mboth   vssseg\nf\()e\eew\().v v8, (a0), a3
    mboth   vluxseg\nf\()ei\eew\().v v8, (a0), v24
    mboth   vloxseg\nf\()ei\eew\().v v8, (a0), v24
    mboth   vsuxseg\nf\()ei\eew\().v v8, (a0), v24
    mboth   vsoxseg\nf\()ei\eew\().v v8, (a0), v24
    .endm

# The strided segment loads and stores of a number of fields and a width, with rs2 of x0
    .macro  xsegs nf, eew
    mboth   vlsseg\nf\()e\eew\().v v8, (a0), zero
    mboth   vssseg\nf\()e\eew\().v v8, (a0), zero
    .endm

# vsetvli t0, a1 and vsetivli t0 with an encoding the assembler has no name for
    .macro  vsetvli_word zimm
    .insn   4, (\zimm << 20) | (11 << 15) | (7 << 12) | (5 << 7) | 0x57
    .endm

    .macro  vsetivli_word zimm, avl
    .insn   4, (3 << 30) | (\zimm << 20) | (\avl << 15) | (7 << 12) | (5 << 7) | 0x57
    .endm

    .text
    .globl  main
main:
    mv      s11, ra
    li      t6, 0

    #-----------------------------------------------------------------------------------------
    # The sweep
    #
    #   s1  Pass                s2  Width, 0 to 3 for 8 to 64 bits
    #   s3  Group, 0 to 6 for mf8 to m8
    #-----------------------------------------------------------------------------------------
    li      s1, 0
pass:
    csrw    vxrm, s1                        # The rounding modes of the pass
    fsrm    s1
    la      t0, masks
    slli    t1, s1, 4
    add     t0, t0, t1
    vl1re8.v v0, (t0)

    li      s3, 0
group:
    li      s2, 0
width:
    add     t3, s3, s2                      # The kind of vector length
    add     t3, t3, s1
    andi    t3, t3, 3
    jal     configure
    beqz    a5, 1f                          # Not a type the processor has

    jal     load_int
    jal     int_vv
    jal     int_vx
    jal     fp_from_int

    jal     load_memory
    jal     mem_block
    add     t0, s2, s1                      # The segments of one width, which changes with the pass
    andi    t0, t0, 3
    slli    t0, t0, 3
    la      t1, seg_blocks
    add     t1, t1, t0
    ld      t1, 0(t1)
    jalr    t1

    jal     load_fp
    jal     fp_vv
    jal     fp_vf
    jal     load_wide_vs1
    jal     fp_reduce
    jal     load_narrow_vs1
    jal     load_wide_vs2
    jal     fp_wide

1:  addi    s2, s2, 1
    li      t0, 4
    bne     s2, t0, width
    addi    s3, s3, 1
    li      t0, 7
    bne     s3, t0, group
    addi    s1, s1, 1
    li      t0, 4
    bne     s1, t0, pass

    #-----------------------------------------------------------------------------------------
    # A type which is not supported : every instruction is illegal
    #-----------------------------------------------------------------------------------------
    li      s1, 0
    li      s2, 0
    li      s3, 3
    li      s4, 1 << 63
    li      s7, 0
    vsetvl  x0, s7, s4
    jal     int_vv
    jal     int_vx
    jal     fp_from_int
    la      a0, buffer
    jal     mem_block
    jal     seg_8
    jal     seg_16
    jal     seg_32
    jal     seg_64
    jal     fp_vv
    jal     fp_vf
    jal     fp_reduce
    jal     fp_wide

    #-----------------------------------------------------------------------------------------
    # Every scalar, with each width. All of the elements, in groups of one register
    #-----------------------------------------------------------------------------------------
    la      t0, masks + 32                  # No element is active : a masked reduction gives its scalar
    vl1re8.v v0, (t0)
    li      s2, 0
scalars:
    li      t3, 3
    jal     configure
    li      s8, 0
1:  la      t0, ints64
    slli    t1, s8, 3
    add     t0, t0, t1
    ld      a2, 0(t0)
    la      t0, int_tables                  # Both vectors are the same, and start one value before
    slli    t1, s2, 3                       # the scalar
    add     t0, t0, t1
    ld      t0, 0(t0)
    addi    t1, s8, 15
    andi    t1, t1, 15
    sll     t1, t1, s2
    add     t0, t0, t1
    vl8re8.v v16, (t0)
    vl8re8.v v24, (t0)
    jal     int_vv
    jal     int_vx
    addi    s8, s8, 1
    li      t0, 16
    bne     s8, t0, 1b
    addi    s2, s2, 1
    li      t0, 4
    bne     s2, t0, scalars

    # The floating point scalars : the sixteen values, and one which is not NaN boxed. The
    # rounding mode is rmm, which no pass has, and then one which is not valid
#ifdef __riscv_zvfh
    li      s2, 1
#else
    li      s2, 2
#endif
    li      s3, 4                           # Groups of two registers : eight single precision elements
float_scalars:
    li      s8, 0
1:  li      t0, 4
    fsrm    t0
    li      t3, 3
    jal     configure
    jal     load_fp
    la      t0, f64
    slli    t1, s8, 3
    add     t0, t0, t1
    fld     fa2, 0(t0)                      # A double, which as a single is not NaN boxed
#ifdef __riscv_zvfh
    li      t0, 1
    bne     s2, t0, .Lnot_half
    li      t0, 16
    beq     s8, t0, 2f
    la      t0, f16
    slli    t1, s8, 1
    add     t0, t0, t1
    flh     fa2, 0(t0)
    j       2f
.Lnot_half:
#endif
    li      t0, 3
    beq     s2, t0, 2f
    li      t0, 16
    beq     s8, t0, 2f
    la      t0, f32
    slli    t1, s8, 2
    add     t0, t0, t1
    flw     fa2, 0(t0)
2:  la      t0, fp_tables                   # Both vectors are the same, and start three values
    slli    t1, s2, 3                       # before the scalar
    add     t0, t0, t1
    ld      t0, 0(t0)
    addi    t2, s8, 13
    andi    t2, t2, 15
    sll     t1, t2, s2
    add     s6, t0, t1
    mv      a6, s6
    vl8re8.v v16, (s6)
    vl8re8.v v24, (s6)
    slli    t1, t2, 3                       # What a widening multiply-add adds to : the same values
    la      a7, f64
    add     a7, a7, t1
    jal     fp_vv
    jal     fp_vf
    andi    t1, s8, 15                      # The scalar of a widening reduction
    slli    t1, t1, 3
    la      t0, f64
    add     t0, t0, t1
    vl8re8.v v24, (t0)
    jal     fp_reduce
    vl8re8.v v24, (s6)                      # A source of twice the width, from the same value
    addi    t1, s8, 13
    andi    t1, t1, 15
    slli    t1, t1, 3
    la      t0, f64
    add     t0, t0, t1
    vl8re8.v v16, (t0)
    jal     fp_wide
    jal     load_int
    jal     fp_from_int
    addi    s8, s8, 1
    li      t0, 17
    bne     s8, t0, 1b

    li      t0, 5                           # Not a rounding mode
    fsrm    t0
    jal     load_fp
    jal     fp_vv
    jal     fp_vf
    jal     load_wide_vs1
    jal     fp_reduce
    jal     load_narrow_vs1
    jal     load_wide_vs2
    jal     fp_wide
    jal     load_int
    jal     fp_from_int
    fsrm    x0

    addi    s2, s2, 1
    li      t0, 4
    bne     s2, t0, float_scalars

    #-----------------------------------------------------------------------------------------
    # Loads and stores : the cases of the table, with each width
    #-----------------------------------------------------------------------------------------
    la      t0, masks + 48
    vl1re8.v v0, (t0)
    li      s2, 0
    li      s3, 3
memory:
    li      t3, 3
    jal     configure
    la      s9, cases
1:  jal     load_memory
    ld      a0, 0(s9)
    ld      a3, 8(s9)
    ld      t6, 16(s9)
    jal     mem_block
    slli    t0, s2, 3                       # The segments of the width of the elements
    la      t1, seg_blocks
    add     t1, t1, t0
    ld      t1, 0(t1)
    jalr    t1
    andi    t0, a0, 1                       # Misaligned : the segments of every width, as the
    beqz    t0, 3f                          # index of an indexed one has a width of its own
    jal     seg_8
    jal     seg_16
    jal     seg_32
    jal     seg_64
3:  addi    s9, s9, 24
    la      t0, cases_end
    bne     s9, t0, 1b
    jal     load_memory                     # Every strided one with rs2 of x0
    li      t6, 0
    jal     stride_x0
    li      t6, 0
    addi    s2, s2, 1
    li      t0, 4
    bne     s2, t0, memory

    #-----------------------------------------------------------------------------------------
    # Masks : every pair of the patterns, with sixteen elements and then five
    #-----------------------------------------------------------------------------------------
    li      s2, 0
    li      t3, 3
    jal     configure
    li      s10, 2
masks_again:
    li      s8, 0
1:  li      s9, 0
2:  la      t0, patterns
    slli    t1, s8, 4
    add     t1, t0, t1
    vl1re8.v v16, (t1)
    slli    t1, s9, 4
    add     t1, t0, t1
    vl1re8.v v24, (t1)
    jal     mask_block
    addi    s9, s9, 1
    li      t0, 6
    bne     s9, t0, 2b
    addi    s8, s8, 1
    bne     s8, t0, 1b
    li      t0, 5
    vsetvl  x0, t0, s4
    addi    s10, s10, -1
    bnez    s10, masks_again

    # The registers of an instruction are the same
    vsetvl  x0, s5, s4
    .irp    op, vmand.mm, vmnand.mm, vmandn.mm, vmxor.mm, vmor.mm, vmnor.mm, vmorn.mm, vmxnor.mm
    \op     v8, v8, v24
    \op     v8, v16, v8
    \op     v8, v16, v16
    \op     v8, v8, v8
    .endr
    .irp    op, vmv1r.v, vmv2r.v, vmv4r.v, vmv8r.v
    \op     v8, v8
    .endr

    #-----------------------------------------------------------------------------------------
    # The configuration instructions
    #-----------------------------------------------------------------------------------------
    # Every width and group, with each policy
    li      a1, 5
    .irp    lmul, mf8, mf4, mf2, m1, m2, m4, m8
    vsetvli t0, a1, e8, \lmul, ta, ma
    vsetvli t0, a1, e16, \lmul, tu, ma
    vsetvli t0, a1, e32, \lmul, ta, mu
    vsetvli t0, a1, e64, \lmul, tu, mu
    vsetivli t0, 5, e8, \lmul, tu, mu
    vsetivli t0, 5, e16, \lmul, ta, mu
    vsetivli t0, 5, e32, \lmul, tu, ma
    vsetivli t0, 5, e64, \lmul, ta, ma
    .endr

    # A width and a group which are reserved
    vsetvli_word 0x20
    vsetvli_word 0x04
    vsetivli_word 0x20, 5
    vsetivli_word 0x04, 5

    # The length asked for, where sixteen elements fit : none, one, some, all and more
    .irp    avl, 0, 1, 5, 16, 31
    li      a1, \avl
    vsetvli t0, a1, e8, m1, ta, ma
    vsetivli t0, \avl, e8, m1, ta, ma
    .endr
    vsetvli t0, x0, e8, m1, ta, ma          # The most
    vsetvli x0, x0, e8, m1, ta, ma          # As it is

    # vsetvl : every value of the fields of vtype, then a bit above them
    li      a1, 5
    li      t1, 0
1:  vsetvl  t0, a1, t1
    addi    t1, t1, 1
    li      t2, 0x100
    bne     t1, t2, 1b
    vsetvl  t0, a1, t1
    li      t1, 0xc0
    .irp    avl, 0, 1, 16, 31
    li      a1, \avl
    vsetvl  t0, a1, t1
    .endr
    vsetvl  t0, x0, t1
    vsetvl  x0, x0, t1

    #-----------------------------------------------------------------------------------------
    # A widening sum with an operand of the wider format can overflow : the largest double, plus
    # or minus one, rounded away from zero. Each rounding mode with each sign, as each of the
    # instructions overflows with one of them
    #-----------------------------------------------------------------------------------------
    .pushsection .data
    .balign 8
overflow_cases:
    .dword  3, 0x7fefffffffffffff, 3, 0xffefffffffffffff
    .dword  2, 0xffefffffffffffff, 2, 0x7fefffffffffffff
    .popsection

    .macro  wide_value reg
    vsetivli x0, 4, e64, m2, ta, ma
    vmv.v.x \reg, t1
    vsetivli x0, 4, e32, m1, ta, ma
    csrw    fflags, x0
    .endm

    la      t3, overflow_cases
    li      t4, 4
9:  ld      t0, 0(t3)
    csrw    frm, t0
    ld      t1, 8(t3)
    li      t0, 0x3f800000                  # 1.0
    fmv.w.x fa2, t0
    vsetivli x0, 4, e32, m1, ta, ma
    vmv.v.x v4, t0
    wide_value v16
    .irp    op, vfwadd.wv, vfwsub.wv
    csrw    fflags, x0
    \op     v12, v16, v4
    .endr
    .irp    op, vfwadd.wf, vfwsub.wf
    csrw    fflags, x0
    \op     v12, v16, fa2
    .endr
    .irp    op, vfwmacc.vv, vfwnmacc.vv, vfwmsac.vv, vfwnmsac.vv
    wide_value v8
    \op     v8, v4, v4
    .endr
    .irp    op, vfwmacc.vf, vfwnmacc.vf, vfwmsac.vf, vfwnmsac.vf
    wide_value v8
    \op     v8, fa2, v4
    .endr
    .irp    op, vfwredosum.vs, vfwredusum.vs
    csrw    fflags, x0
    \op     v12, v4, v16
    .endr
    addi    t3, t3, 16
    addi    t4, t4, -1
    bnez    t4, 9b
    csrw    frm, x0

    #-----------------------------------------------------------------------------------------
    # A whole register is moved whatever vtype is, but not with the vector state off
    #-----------------------------------------------------------------------------------------
    la      a0, overflow_cases
    li      t0, 0x600
    csrc    mstatus, t0
    .irp    op, vs1r.v, vs2r.v, vs4r.v, vs8r.v
    \op     v8, (a0)
    .endr
    .irp    op, vl1re8.v, vl1re16.v, vl1re32.v, vl1re64.v, vl2re8.v, vl2re16.v, vl2re32.v, vl2re64.v
    \op     v8, (a0)
    .endr
    .irp    op, vl4re8.v, vl4re16.v, vl4re32.v, vl4re64.v, vl8re8.v, vl8re16.v, vl8re32.v, vl8re64.v
    \op     v8, (a0)
    .endr
    li      t0, 0x200
    csrs    mstatus, t0

    # The scalar of a widening sum, one from each extreme of twice the width, added to elements of zero
    vsetivli t0, 4, e8, m1, ta, ma
    vmv.v.i v16, 0
    .irp    x, 0x8001, 0x7ffe
    vsetivli t0, 1, e16, m1, ta, ma
    li      t0, \x
    vmv.s.x v24, t0
    vsetivli t0, 4, e8, m1, ta, ma
    vwredsum.vs v8, v16, v24
    vwredsumu.vs v8, v16, v24
    .endr

#ifdef __riscv_zvfh
    # A half precision sum whose result is known : 1.5 + 1.0 is 2.5. The test fails if it is not,
    # which it would be were the scalar or the elements not taken as half precision
    li      t0, 4
    vsetvli t0, t0, e16, m1, ta, ma
    li      t0, 0x3e00
    vmv.v.x v8, t0
    li      t0, 0x3c00
    fmv.h.x fa2, t0
    fsrm    x0
    vfadd.vf v8, v8, fa2
    vmv.x.s t0, v8
    li      t1, 0x4100
    li      a0, 1
    bne     t0, t1, .Ldone
#endif

    li      a0, 0
.Ldone:
    mv      ra, s11
    ret

    #-----------------------------------------------------------------------------------------
    # Set vtype and vl
    #
    #   s2, s3  Width and group         s1  Pass : bit 0 is tail agnostic, bit 1 mask agnostic
    #   t3      The length : 0 none, 1 one, 2 all but one, 3 all of the elements
    #
    #   a5      The number of elements of a group, 0 if the type is not supported
    #   s4, s7  vtype, and the length asked for
    #-----------------------------------------------------------------------------------------
configure:
    addi    t0, s3, 5
    andi    t0, t0, 7
    slli    t1, s2, 3
    or      t0, t0, t1
    andi    t1, s1, 3
    slli    t1, t1, 6
    or      s4, t0, t1
    vsetvl  s5, x0, s4
    mv      a5, s5
    beqz    s5, 9f
    li      s7, 0
    beqz    t3, 8f
    li      s7, 1
    addi    t3, t3, -1
    beqz    t3, 8f
    addi    s7, s5, -1
    addi    t3, t3, -1
    beqz    t3, 8f
    mv      s7, s5
8:  vsetvl  x0, s7, s4
9:  ret

    #-----------------------------------------------------------------------------------------
    # Fill the sources. A whole register load takes no notice of vtype. Each pass starts two
    # elements further into the table
    #-----------------------------------------------------------------------------------------
    # The integers, and a scalar
load_int:
    la      t0, int_tables
    slli    t1, s2, 3
    add     t0, t0, t1
    ld      t0, 0(t0)
    addi    t1, s2, 1
    sll     t1, s1, t1
    add     t0, t0, t1
    vl8re8.v v16, (t0)
    li      t1, 4
    sll     t1, t1, s2
    add     t0, t0, t1
    vl8re8.v v24, (t0)
    slli    t0, s3, 2
    add     t0, t0, s2
    add     t0, t0, s1
    andi    t0, t0, 15
    slli    t0, t0, 3
    la      t1, ints64
    add     t1, t1, t0
    ld      a2, 0(t1)
    ret

    # The floating point values of the width, and a scalar
load_fp:
    la      t0, fp_tables
    slli    t1, s2, 3
    add     t0, t0, t1
    ld      t0, 0(t0)
    addi    t1, s2, 1
    sll     t1, s1, t1
    add     t1, t0, t1
    vl8re8.v v16, (t1)
    mv      a6, t1                          # What a multiply-add adds to : the same
    la      t0, wide_tables                 # ... and for a widening one, of twice the width
    slli    t1, s2, 3
    add     t0, t0, t1
    ld      a7, 0(t0)
    addi    t1, s2, 2
    sll     t1, s1, t1
    add     a7, a7, t1
    slli    t0, s3, 2
    add     t0, t0, s2
    add     t0, t0, s1
    andi    t0, t0, 15
    la      t1, f64
    slli    t2, t0, 3
    add     t1, t1, t2
    fld     fa2, 0(t1)
#ifdef __riscv_zvfh
    li      t1, 1
    bne     s2, t1, .Lnot_half_scalar
    la      t1, f16
    slli    t2, t0, 1
    add     t1, t1, t2
    flh     fa2, 0(t1)
.Lnot_half_scalar:
#endif
    li      t1, 2
    bne     s2, t1, load_narrow_vs1
    la      t1, f32
    slli    t2, t0, 2
    add     t1, t1, t2
    flw     fa2, 0(t1)

    # vs1 : the values of the width, an odd number of elements on from those of vs2
load_narrow_vs1:
    la      t0, fp_tables
    slli    t1, s2, 3
    add     t0, t0, t1
    ld      t0, 0(t0)
    la      t1, vs1_starts
    add     t1, t1, s1
    lbu     t1, 0(t1)
    sll     t1, t1, s2
    add     t1, t0, t1
    vl8re8.v v24, (t1)
    ret

    # vs2 and vs1 : the values of twice the width
load_wide_vs2:
    la      t0, wide_tables
    slli    t1, s2, 3
    add     t0, t0, t1
    ld      t0, 0(t0)
    addi    t1, s2, 2
    sll     t1, s1, t1
    add     t0, t0, t1
    vl8re8.v v16, (t0)
    ret

load_wide_vs1:
    la      t0, wide_tables
    slli    t1, s2, 3
    add     t0, t0, t1
    ld      t0, 0(t0)
    addi    t1, s2, 2
    sll     t1, s1, t1
    add     t0, t0, t1
    vl8re8.v v24, (t0)
    ret

    # A load or store : the address, stride and indices, and something to store
load_memory:
    la      a0, buffer
    li      a3, 8
    la      t0, indices
    vl8re8.v v24, (t0)
    la      t0, ints64
    vl8re8.v v8, (t0)
    ret

    #-----------------------------------------------------------------------------------------
    # Integer and fixed point : two vectors
    #-----------------------------------------------------------------------------------------
int_vv:
    .irp    op, vadd.vv, vsub.vv, vand.vv, vor.vv, vxor.vv, vsll.vv, vsrl.vv, vsra.vv
    both    \op v8, v16, v24
    .endr
    .irp    op, vmseq.vv, vmsne.vv, vmsltu.vv, vmslt.vv, vmsleu.vv, vmsle.vv, vminu.vv, vmin.vv, vmaxu.vv, vmax.vv
    both    \op v8, v16, v24
    .endr
    .irp    op, vmul.vv, vmulh.vv, vmulhu.vv, vmulhsu.vv, vdivu.vv, vdiv.vv, vremu.vv, vrem.vv
    both    \op v8, v16, v24
    .endr
    .irp    op, vwaddu.vv, vwadd.vv, vwsubu.vv, vwsub.vv, vwmulu.vv, vwmul.vv, vwmulsu.vv
    both    \op v8, v16, v24
    .endr
    .irp    op, vwaddu.wv, vwadd.wv, vwsubu.wv, vwsub.wv, vnsrl.wv, vnsra.wv, vnclipu.wv, vnclip.wv
    both    \op v8, v16, v24
    .endr
    .irp    op, vsaddu.vv, vsadd.vv, vssubu.vv, vssub.vv, vaaddu.vv, vaadd.vv, vasubu.vv, vasub.vv, vsmul.vv, vssrl.vv, vssra.vv
    both    \op v8, v16, v24
    .endr
    .irp    op, vmacc.vv, vnmsac.vv, vmadd.vv, vnmsub.vv, vwmaccu.vv, vwmacc.vv, vwmaccsu.vv
    both    \op v8, v24, v16
    .endr
    .irp    op, vrgather.vv, vrgatherei16.vv
    both    \op v8, v16, v24
    .endr

    # With the mask as an operand : a carry, a borrow, or the choice of a merge
    .irp    op, vadc.vvm, vsbc.vvm, vmadc.vvm, vmsbc.vvm, vmerge.vvm
    \op     v8, v16, v24, v0
    .endr
    .irp    op, vmadc.vv, vmsbc.vv
    \op     v8, v16, v24
    .endr
    vmv.v.v v8, v24

    # One vector, and an immediate
    .irp    n, -1, 0, 1
    .irp    op, vadd.vi, vrsub.vi, vand.vi, vor.vi, vxor.vi, vmseq.vi, vmsne.vi, vmsleu.vi, vmsle.vi, vmsgtu.vi, vmsgt.vi, vsaddu.vi, vsadd.vi
    both    \op v8, v16, \n
    .endr
    vmv.v.i v8, \n
    .endr
    .irp    n, 0, 1
    .irp    op, vsll.vi, vsrl.vi, vsra.vi, vssrl.vi, vssra.vi, vnsrl.wi, vnsra.wi, vnclipu.wi, vnclip.wi
    both    \op v8, v16, \n
    .endr
    .endr
    .irp    n, 0, 1, 3, 31
    both    vrgather.vi v8, v16, \n
    both    vslideup.vi v8, v16, \n
    both    vslidedown.vi v8, v16, \n
    .endr
    vadc.vim v8, v16, 1, v0
    vmadc.vim v8, v16, 1, v0
    vmadc.vi v8, v16, -1
    vmerge.vim v8, v16, 1, v0

    # Extension
    .irp    op, vzext.vf2, vsext.vf2, vzext.vf4, vsext.vf4, vzext.vf8, vsext.vf8
    both    \op v8, v16
    .endr

    # Moves
    vmv.x.s a4, v16
    .irp    op, vmv1r.v, vmv2r.v, vmv4r.v, vmv8r.v
    \op     v8, v16
    .endr

    # Masks
mask_block:
    .irp    op, vmand.mm, vmnand.mm, vmandn.mm, vmxor.mm, vmor.mm, vmnor.mm, vmorn.mm, vmxnor.mm
    \op     v8, v16, v24
    .endr
    both    vcpop.m a4, v16
    both    vfirst.m a4, v16
    .irp    op, vmsbf.m, vmsif.m, vmsof.m, viota.m
    both    \op v8, v16
    .endr
    both    vid.v v8
    vcompress.vm v8, v16, v24

    # Reductions
int_reduce:
    .irp    op, vredsum.vs, vredand.vs, vredor.vs, vredxor.vs, vredminu.vs, vredmin.vs, vredmaxu.vs, vredmax.vs, vwredsumu.vs, vwredsum.vs
    both    \op v8, v16, v24
    .endr
    ret

    # Conversions of integers to floating point
fp_from_int:
    .irp    op, vfcvt.f.xu.v, vfcvt.f.x.v, vfwcvt.f.xu.v, vfwcvt.f.x.v, vfncvt.f.xu.w, vfncvt.f.x.w
    fboth   \op v8, v16
    .endr
    ret

    #-----------------------------------------------------------------------------------------
    # Integer and fixed point : a vector and a scalar
    #-----------------------------------------------------------------------------------------
int_vx:
    .irp    op, vadd.vx, vsub.vx, vrsub.vx, vand.vx, vor.vx, vxor.vx, vsll.vx, vsrl.vx, vsra.vx
    both    \op v8, v16, a2
    .endr
    .irp    op, vmseq.vx, vmsne.vx, vmsltu.vx, vmslt.vx, vmsleu.vx, vmsle.vx, vmsgtu.vx, vmsgt.vx, vminu.vx, vmin.vx, vmaxu.vx, vmax.vx
    both    \op v8, v16, a2
    .endr
    .irp    op, vmul.vx, vmulh.vx, vmulhu.vx, vmulhsu.vx, vdivu.vx, vdiv.vx, vremu.vx, vrem.vx
    both    \op v8, v16, a2
    .endr
    .irp    op, vwaddu.vx, vwadd.vx, vwsubu.vx, vwsub.vx, vwmulu.vx, vwmul.vx, vwmulsu.vx
    both    \op v8, v16, a2
    .endr
    .irp    op, vwaddu.wx, vwadd.wx, vwsubu.wx, vwsub.wx, vnsrl.wx, vnsra.wx, vnclipu.wx, vnclip.wx
    both    \op v8, v16, a2
    .endr
    .irp    op, vsaddu.vx, vsadd.vx, vssubu.vx, vssub.vx, vaaddu.vx, vaadd.vx, vasubu.vx, vasub.vx, vsmul.vx, vssrl.vx, vssra.vx
    both    \op v8, v16, a2
    .endr
    .irp    op, vmacc.vx, vnmsac.vx, vmadd.vx, vnmsub.vx, vwmaccu.vx, vwmacc.vx, vwmaccsu.vx, vwmaccus.vx
    both    \op v8, a2, v16
    .endr
    .irp    op, vrgather.vx, vslideup.vx, vslidedown.vx, vslide1up.vx, vslide1down.vx
    both    \op v8, v16, a2
    .endr
    .irp    op, vadc.vxm, vsbc.vxm, vmadc.vxm, vmsbc.vxm, vmerge.vxm
    \op     v8, v16, a2, v0
    .endr
    .irp    op, vmadc.vx, vmsbc.vx
    \op     v8, v16, a2
    .endr
    vmv.v.x v8, a2
    vmv.s.x v8, a2
    ret

    #-----------------------------------------------------------------------------------------
    # Floating point : two vectors, or one
    #-----------------------------------------------------------------------------------------
fp_vv:
    .irp    op, vfadd.vv, vfsub.vv, vfmul.vv, vfdiv.vv, vfmin.vv, vfmax.vv, vfsgnj.vv, vfsgnjn.vv, vfsgnjx.vv
    fboth   \op v8, v16, v24
    .endr
    .irp    op, vmfeq.vv, vmfle.vv, vmflt.vv, vmfne.vv, vfwadd.vv, vfwsub.vv, vfwmul.vv
    fboth   \op v8, v16, v24
    .endr
    .irp    op, vfmacc.vv, vfnmacc.vv, vfmsac.vv, vfnmsac.vv, vfmadd.vv, vfnmadd.vv, vfmsub.vv, vfnmsub.vv
    fmacc   \op v8, v24, v16
    .endr
    .irp    op, vfwmacc.vv, vfwnmacc.vv, vfwmsac.vv, vfwnmsac.vv
    fwmacc  \op v8, v24, v16
    .endr
    .irp    op, vfsqrt.v, vfrsqrt7.v, vfrec7.v, vfclass.v
    fboth   \op v8, v16
    .endr
    .irp    op, vfcvt.xu.f.v, vfcvt.x.f.v, vfcvt.rtz.xu.f.v, vfcvt.rtz.x.f.v
    fboth   \op v8, v16
    .endr
    .irp    op, vfwcvt.xu.f.v, vfwcvt.x.f.v, vfwcvt.rtz.xu.f.v, vfwcvt.rtz.x.f.v, vfwcvt.f.f.v
    fboth   \op v8, v16
    .endr
    .irp    op, vfredosum.vs, vfredusum.vs, vfredmin.vs, vfredmax.vs
    fboth   \op v8, v16, v24
    .endr
    vfmv.f.s fa3, v16
    ret

    # A vector and a scalar
fp_vf:
    .irp    op, vfadd.vf, vfsub.vf, vfrsub.vf, vfmul.vf, vfdiv.vf, vfrdiv.vf, vfmin.vf, vfmax.vf, vfsgnj.vf, vfsgnjn.vf, vfsgnjx.vf
    fboth   \op v8, v16, fa2
    .endr
    .irp    op, vmfeq.vf, vmfle.vf, vmflt.vf, vmfne.vf, vmfgt.vf, vmfge.vf, vfwadd.vf, vfwsub.vf, vfwmul.vf, vfslide1up.vf, vfslide1down.vf
    fboth   \op v8, v16, fa2
    .endr
    .irp    op, vfmacc.vf, vfnmacc.vf, vfmsac.vf, vfnmsac.vf, vfmadd.vf, vfnmadd.vf, vfmsub.vf, vfnmsub.vf
    fmacc   \op v8, fa2, v16
    .endr
    .irp    op, vfwmacc.vf, vfwnmacc.vf, vfwmsac.vf, vfwnmsac.vf
    fwmacc  \op v8, fa2, v16
    .endr
    vfmerge.vfm v8, v16, fa2, v0
    vfmv.v.f v8, fa2
    vfmv.s.f v8, fa2
    ret

    # The widening reductions : the scalar, in vs1, has twice the width
fp_reduce:
    fboth   vfwredosum.vs v8, v16, v24
    fboth   vfwredusum.vs v8, v16, v24
    ret

    # A source of twice the width, in vs2
fp_wide:
    fboth   vfwadd.wv v8, v16, v24
    fboth   vfwsub.wv v8, v16, v24
    fboth   vfwadd.wf v8, v16, fa2
    fboth   vfwsub.wf v8, v16, fa2
    .irp    op, vfncvt.xu.f.w, vfncvt.x.f.w, vfncvt.rtz.xu.f.w, vfncvt.rtz.x.f.w, vfncvt.f.f.w, vfncvt.rod.f.f.w
    fboth   \op v8, v16
    .endr
    ret

    #-----------------------------------------------------------------------------------------
    # Loads and stores
    #-----------------------------------------------------------------------------------------
mem_block:
    .irp    op, vle8.v, vle16.v, vle32.v, vle64.v, vle8ff.v, vle16ff.v, vle32ff.v, vle64ff.v, vse8.v, vse16.v, vse32.v, vse64.v
    mboth   \op v8, (a0)
    .endr
    .irp    op, vlse8.v, vlse16.v, vlse32.v, vlse64.v, vsse8.v, vsse16.v, vsse32.v, vsse64.v
    mboth   \op v8, (a0), a3
    .endr
    .irp    op, vluxei8.v, vluxei16.v, vluxei32.v, vluxei64.v, vloxei8.v, vloxei16.v, vloxei32.v, vloxei64.v
    mboth   \op v8, (a0), v24
    .endr
    .irp    op, vsuxei8.v, vsuxei16.v, vsuxei32.v, vsuxei64.v, vsoxei8.v, vsoxei16.v, vsoxei32.v, vsoxei64.v
    mboth   \op v8, (a0), v24
    .endr

    # Masks and whole registers
    mem     vsm.v v8, (a0)
    mem     vlm.v v8, (a0)
    .irp    op, vs1r.v, vs2r.v, vs4r.v, vs8r.v
    mem     \op v8, (a0)
    .endr
    .irp    op, vl1re8.v, vl1re16.v, vl1re32.v, vl1re64.v, vl2re8.v, vl2re16.v, vl2re32.v, vl2re64.v
    mem     \op v8, (a0)
    .endr
    .irp    op, vl4re8.v, vl4re16.v, vl4re32.v, vl4re64.v, vl8re8.v, vl8re16.v, vl8re32.v, vl8re64.v
    mem     \op v8, (a0)
    .endr
    ret

    # The strided loads and stores with rs2 of x0 : a stride of zero, with which an element may be
    # accessed fewer times than there are elements (a register holding zero is one of the cases)
stride_x0:
    .irp    op, vlse8.v, vlse16.v, vlse32.v, vlse64.v, vsse8.v, vsse16.v, vsse32.v, vsse64.v
    mboth   \op v8, (a0), zero
    .endr
    .irp    nf, 2, 3, 4, 5, 6, 7, 8
    .irp    eew, 8, 16, 32, 64
    xsegs   \nf, \eew
    .endr
    .endr
    ret

    # Segments, by width
seg_8:
    .irp    nf, 2, 3, 4, 5, 6, 7, 8
    segs    \nf, 8
    .endr
    ret

seg_16:
    .irp    nf, 2, 3, 4, 5, 6, 7, 8
    segs    \nf, 16
    .endr
    ret

seg_32:
    .irp    nf, 2, 3, 4, 5, 6, 7, 8
    segs    \nf, 32
    .endr
    ret

seg_64:
    .irp    nf, 2, 3, 4, 5, 6, 7, 8
    segs    \nf, 64
    .endr
    ret

    #-----------------------------------------------------------------------------------------
    # Skip the instruction which trapped : every one which can is four bytes. A load or store
    # which trapped part way through leaves vstart at the element, which is cleared
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mepc
    addi    t5, t5, 4
    csrw    mepc, t5
    csrr    t5, mstatus                     # vstart is there only with the vector state on
    srli    t5, t5, 9
    andi    t5, t5, 3
    beqz    t5, 1f
    csrw    vstart, x0
1:  mret
