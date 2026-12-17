# Toggles : a directed test of the toggle coverage plan
#
# Every register operand of every type of instruction is given two values, A = 0x5555... and
# B = 0xaaaa..., in each position : each bit is 0 in one and 1 in the other, and the opposite of
# both its neighbours, so a bit stuck at either value, or shorted to the next, gives a wrong value.
# Each destination is written with A and B, or with all ones and zero, for the same reason.
#
# The base of a load, store or atomic instruction holds an address : the only memory is at
# 0x80000000, so its upper bits could not otherwise be set. Its loads and stores are made in
# machine mode with mstatus.MPRV set, which translates them as supervisor mode through two
# megapages of Sv39 :
#
#   virtual 0                        -> physical 0x80200000     base 0 : every bit clear
#   virtual 0xffffffffffe00000 ...   -> physical 0x80200000     base -1 : every bit set
#
# Neither page holds the program, and both are in the 128M of memory of QEMU. A return address and the target of jalr are addresses of the
# program : their low 16 bits are given the patterns by jumps placed in a block aligned to 64K, and
# the bits above are those of where the program is. Those bins are left open, for the user to waive.
#
# Any trap reaches the trap handler of the startup code, and fails the test.

#define MPRV    0x20000                         # mstatus.MPRV
#define MPP     0x1800                          # mstatus.MPP
#define MPP_S   0x0800                          # mstatus.MPP : supervisor mode
#define LEAF    ((0x80200000 >> 12 << 10) | 0xc7)   # D A W R V : a readable and writable leaf of 0x80200000
#define SV39    (8 << 60)                       # satp.MODE

    .data
    # The tables of Sv39 : the first and last entries of the root both point to one table of the
    # second level (written by the test, from its address), whose first and last entries are leaves of 2M
    .balign 4096
root:
    .zero   8 * 512
level1:
    .dword  LEAF                                # Virtual 0
    .zero   8 * 510
    .dword  LEAF                                # Virtual 0xffffffffffe00000

    # A value of each class, for fclass to set each bit of its result
classes:
    .dword  0xfff0000000000000                  # -infinity
    .dword  0xbff0000000000000                  # -1.0
    .dword  0x8000000000000001                  # Negative subnormal
    .dword  0x8000000000000000                  # -0.0
    .dword  0x0000000000000000                  # +0.0
    .dword  0x0000000000000001                  # Positive subnormal
    .dword  0x3ff0000000000000                  # 1.0
    .dword  0x7ff0000000000000                  # +infinity
    .dword  0x7ff0000000000001                  # Signaling NaN
    .dword  0x7ff8000000000000                  # Quiet NaN

    .text
    .option norvc

    # The loads and stores between translated and untranslated translate their address through the pages
    .macro  translated
    csrs    mstatus, t6
    .endm
    .macro  untranslated
    csrc    mstatus, t6
    .endm

    .globl  main
main:
    mv      s11, ra

    li      s0, 0x5555555555555555              # A
    li      s1, 0xaaaaaaaaaaaaaaaa              # B
    li      s2, 1
    li      s3, 0                               # The base of virtual 0 : every bit clear
    li      s4, -1                              # The base of the top of memory : every bit set
    li      t6, MPRV

    #-----------------------------------------------------------------------------------------
    # Integer
    #-----------------------------------------------------------------------------------------

    # computational : rd all ones, then zero
    add     a0, s0, s1
    add     a0, s1, s0
    sub     a0, s0, s0

    # multiply : rd A, then B
    mul     a0, s0, s2
    mul     a0, s1, s2
    mul     a0, s2, s0
    mul     a0, s2, s1

    # divide : rd A, then B. A value divided by itself gives the divisor both values
    div     a0, s0, s2
    div     a0, s1, s2
    divu    a0, s0, s0
    divu    a0, s1, s1

    # branch : neither is taken
    beq     s0, s1, fail
    beq     s1, s0, fail

    # csr : rd the value written before
    csrw    mscratch, s0
    csrrw   a0, mscratch, s1
    csrr    a0, mscratch

    #-----------------------------------------------------------------------------------------
    # Address translation : every access allowed by PMP, Sv39 through the root table, and loads
    # and stores of machine mode translated as supervisor mode while mstatus.MPRV is set
    #-----------------------------------------------------------------------------------------
    csrw    pmpaddr0, s4                        # NAPOT, all of memory
    li      t0, 0x1f                            # NAPOT R W X
    csrw    pmpcfg0, t0
    la      t0, level1                          # A pointer to the second level, from both ends of the root
    srli    t0, t0, 12
    slli    t0, t0, 10
    ori     t0, t0, 1                           # V
    la      t1, root
    sd      t0, 0(t1)
    la      t1, root + 8 * 511
    sd      t0, 0(t1)
    la      t0, root
    srli    t0, t0, 12
    li      t1, SV39
    or      t0, t0, t1
    csrw    satp, t0
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, MPP_S
    csrs    mstatus, t0

    # load, store : base 0 and base -1 (-1 - 7 is the last doubleword of memory)
    translated
    sd      s0, 0(s3)
    ld      a0, 0(s3)
    sd      s1, -7(s4)
    ld      a0, -7(s4)
    untranslated

    # atomic : rd the value before, rs2 the value swapped in. Base -4 is the last word : bits 0 and 1
    # of the address of an atomic instruction are never set
    li      s5, -4
    translated
    amoswap.d a0, s1, (s3)
    amoswap.d a0, s0, (s3)
    amoswap.w a0, s0, (s5)
    untranslated

    #-----------------------------------------------------------------------------------------
    # Floating point
    #-----------------------------------------------------------------------------------------

    # float_convert : A and B moved to the floating point registers, and back
    fmv.d.x fs0, s0
    fmv.d.x fs1, s1
    fmv.x.d a0, fs0
    fmv.x.d a0, fs1
    li      t0, 0x3ff0000000000000
    fmv.d.x fs2, t0                             # 1.0

    # float_computational : fs1, fs2, fd from a sign injection of a value with itself (a move); fs3 added
    fsgnj.d ft0, fs0, fs0
    fsgnj.d ft0, fs1, fs1
    fmadd.d ft0, fs2, fs2, fs0
    fmadd.d ft0, fs2, fs2, fs1

    # float_divide : fd A and B divided by 1.0. A value divided by itself gives the divisor both values
    fdiv.d  ft0, fs0, fs2
    fdiv.d  ft0, fs1, fs2
    fdiv.d  ft0, fs0, fs0
    fdiv.d  ft0, fs1, fs1

    # float_compare : fs1 and fs2; and fclass of each class, which sets each bit of rd
    feq.d   a0, fs0, fs1
    feq.d   a0, fs1, fs0
    la      t1, classes
    li      t2, 10
3:  fld     ft0, 0(t1)
    fclass.d a0, ft0
    addi    t1, t1, 8
    addi    t2, t2, -1
    bnez    t2, 3b

    # float_load, float_store : base 0 and base -1
    translated
    fsd     fs0, 0(s3)
    fld     ft0, 0(s3)
    fsd     fs1, -7(s4)
    fld     ft0, -7(s4)
    untranslated

    csrw    satp, zero

    #-----------------------------------------------------------------------------------------
    # jump : the return address and the target of jalr hold addresses of the program, which are
    # given the patterns in their low 16 bits by placing the jumps in a block aligned to 64K :
    #
    #   jalr  rs1 0x5555 (bit 0 is ignored), to 0x5550
    #   jal   at 0x5550 : rd 0x5554
    #   jalr  rs1 0xaaaa, to 0xaaa6
    #   jal   at 0xaaa6 : rd 0xaaaa
    #-----------------------------------------------------------------------------------------
    la      t0, block + 0x5555
    jalr    ra, -5(t0)

    .balign 0x10000
block:
    .org    block + 0x5550
    jal     ra, 4f
4:  la      t0, block + 0xaaaa
    jalr    ra, -4(t0)

    .org    block + 0xaaa6
    jal     ra, 5f
5:  li      a0, 0
    mv      ra, s11
    ret

fail:
    li      a0, 1
    j       exit
