# Quad precision : a directed test
#
#   main          Each pair of values through the arithmetic and comparisons, each value through the
#                 rest, each rounding mode, the conversions, and the loads and stores
#   trap_handler  (M) an illegal instruction, or a fault of a load or store : skip it
#
# gcc has no Q, so each instruction is written as its encoding : opcode 0x53 with funct7 the
# operation and the format 11 (quad), the fused multiply-adds as r4 with format 3, the loads and
# stores with funct3 4. fflags is cleared before each instruction which can raise a flag, as the log
# shows only a flag which was clear.
#
# Any other trap fails the test.

#define FS      0x6000
#define NOWHERE 0x100000000

    .option norvc

    .data
    .balign 16
# Quad precision values : 1.0, -1.0, 0, -0, inf, -inf, a quiet and a signaling NaN, the smallest
# subnormal of each sign, the largest value, the smallest normal value and 3.0
quads:
    .dword  0, 0x3fff000000000000
    .dword  0, 0xbfff000000000000
    .dword  0, 0
    .dword  0, 0x8000000000000000
    .dword  0, 0x7fff000000000000
    .dword  0, 0xffff000000000000
    .dword  0, 0x7fff800000000000
    .dword  1, 0x7fff000000000000
    .dword  1, 0
    .dword  1, 0x8000000000000000
    .dword  -1, 0x7ffeffffffffffff
    .dword  0, 0x0001000000000000
    .dword  0, 0x4000800000000000
quads_end:

# Integers to convert : 0, 1, -1, 100, the extremes of 64 bits and an inexact one
integers:
    .dword  0, 1, -1, 100, 0x8000000000000000, 0x7fffffffffffffff, 0x0123456789abcdef
integers_end:

# Double precision values to widen : one of each class, and a single precision value
doubles:
    .dword  0x3ff0000000000000, 0xbff0000000000000, 0, 0x8000000000000000, 0x7ff0000000000000
    .dword  0xfff0000000000000, 0x7ff8000000000000, 0x7ff0000000000001, 1, 0x8000000000000001
doubles_end:
single:
    .word   0x3f800000

    .balign 16
scratch:
    .dword  0, 0, 0, 0

    .text

# A quad operation : funct7 \f7, rounding mode or funct3 \f3
.macro  q f7, f3, rd, rs1, rs2
    csrw    fflags, zero
    .insn   r 0x53, \f3, \f7, \rd, \rs1, \rs2
.endm

.macro  flq rd, offset, rs1
    .insn   i 0x07, 4, \rd, \offset(\rs1)
.endm

.macro  fsq rs2, offset, rs1
    .insn   s 0x27, 4, \rs2, \offset(\rs1)
.endm

# The fused multiply-adds, opcodes 0x43 0x47 0x4b 0x4f
.macro  fused rd, rs1, rs2, rs3
    .irp    opcode, 0x43, 0x47, 0x4b, 0x4f
    csrw    fflags, zero
    .insn   r4 \opcode, 7, 3, \rd, \rs1, \rs2, \rs3
    .endr
.endm

# Two values through every instruction of two (or three) quad sources
.macro  pair
    q       0x03, 7, fa2, fa0, fa1              # fadd.q
    q       0x07, 7, fa2, fa0, fa1              # fsub.q
    q       0x0b, 7, fa2, fa0, fa1              # fmul.q
    q       0x0f, 7, fa2, fa0, fa1              # fdiv.q
    q       0x13, 0, fa2, fa0, fa1              # fsgnj.q
    q       0x13, 1, fa2, fa0, fa1              # fsgnjn.q
    q       0x13, 2, fa2, fa0, fa1              # fsgnjx.q
    q       0x17, 0, fa2, fa0, fa1              # fmin.q
    q       0x17, 1, fa2, fa0, fa1              # fmax.q
    q       0x53, 2, a2, fa0, fa1               # feq.q
    q       0x53, 1, a2, fa0, fa1               # flt.q
    q       0x53, 0, a2, fa0, fa1               # fle.q
    fused   fa2, fa0, fa1, fa1
.endm

# One value through every instruction of one quad source
.macro  one
    q       0x2f, 7, fa2, fa0, f0               # fsqrt.q
    q       0x73, 1, a2, fa0, f0                # fclass.q
    q       0x20, 7, fa2, fa0, f3               # fcvt.s.q
    q       0x21, 7, fa2, fa0, f3               # fcvt.d.q
    q       0x63, 7, a2, fa0, f0                # fcvt.w.q
    q       0x63, 7, a2, fa0, f1                # fcvt.wu.q
    q       0x63, 7, a2, fa0, f2                # fcvt.l.q
    q       0x63, 7, a2, fa0, f3                # fcvt.lu.q
.endm

    .globl  main
main:
    # --- Each pair of values, both ways round
    la      s0, quads
1:  la      s1, quads
2:  flq     fa0, 0, s0
    flq     fa1, 0, s1
    pair
    addi    s1, s1, 16
    la      t0, quads_end
    bltu    s1, t0, 2b
    addi    s0, s0, 16
    bltu    s0, t0, 1b

    # --- Each value alone
    la      s0, quads
3:  flq     fa0, 0, s0
    one
    addi    s0, s0, 16
    la      t0, quads_end
    bltu    s0, t0, 3b

    # --- Each rounding mode, of a quotient which is inexact : 1 / 3
    la      t0, quads
    flq     fa0, 0, t0
    flq     fa1, 192, t0
    .irp    rm, 0, 1, 2, 3, 4
    q       0x0f, \rm, fa2, fa0, fa1
    .endr
    .irp    frm, 0, 1, 2, 3, 4
    csrwi   frm, \frm
    q       0x0f, 7, fa2, fa0, fa1
    .endr
    csrwi   frm, 5                              # Not a rounding mode : dyn is illegal
    q       0x0f, 7, fa2, fa0, fa1
    csrwi   frm, 0
    q       0x0f, 5, fa2, fa0, fa1              # The reserved encodings of rm
    q       0x0f, 6, fa2, fa0, fa1

    # --- Integers to quad precision : each is exact
    la      s0, integers
4:  ld      a0, 0(s0)
    q       0x6b, 7, fa2, a0, x0                # fcvt.q.w
    q       0x6b, 7, fa2, a0, x1                # fcvt.q.wu
    q       0x6b, 7, fa2, a0, x2                # fcvt.q.l
    q       0x6b, 7, fa2, a0, x3                # fcvt.q.lu
    addi    s0, s0, 8
    la      t0, integers_end
    bltu    s0, t0, 4b

    # --- Double and single precision to quad precision
    la      s0, doubles
5:  fld     fa0, 0(s0)
    q       0x23, 7, fa2, fa0, f1               # fcvt.q.d
    addi    s0, s0, 8
    la      t0, doubles_end
    bltu    s0, t0, 5b
    la      t0, single
    flw     fa0, 0(t0)
    q       0x23, 7, fa2, fa0, f0               # fcvt.q.s

    # --- Loads and stores : aligned, misaligned, and where there is no memory
    la      a0, scratch
    flq     fa0, 0, a0
    fsq     fa0, 0, a0
    .irp    offset, 1, 2, 4, 8
    flq     fa0, \offset, a0
    fsq     fa0, \offset, a0
    .endr
    li      a1, NOWHERE
    flq     fa0, 0, a1
    fsq     fa0, 0, a1

    # --- With the floating point state off, every instruction is illegal
    li      t0, FS
    csrc    mstatus, t0
    flq     fa0, 0, a0
    fsq     fa0, 0, a0
    pair
    one
    q       0x6b, 7, fa2, a0, x0
    q       0x23, 7, fa2, fa0, f1
    q       0x23, 7, fa2, fa0, f0
    li      t0, FS
    csrs    mstatus, t0

    li      a0, 0
    ret

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    li      t1, 2                               # Illegal instruction
    beq     t0, t1, skip
    li      t1, 4                               # Load address misaligned
    beq     t0, t1, skip
    li      t1, 5                               # Load access fault
    beq     t0, t1, skip
    li      t1, 6                               # Store address misaligned
    beq     t0, t1, skip
    li      t1, 7                               # Store access fault
    beq     t0, t1, skip
    li      a0, 1
    j       exit

skip:
    csrr    t0, mepc
    addi    t0, t0, 4
    csrw    mepc, t0
    mret
