# Bit manipulation coverage : a directed test of the B extension (Zba, Zbb, Zbs) and of Zbc
#
#   main    Every instruction with two sources, with every pair of the values
#           Every instruction with one source, and a few immediates, with every value
#           Every immediate rotate amount and bit index
#           Every way the registers of each instruction can be the same
#
# The values are those the coverage plan asks for : the extremes of a register and of a word, a
# word with something in the upper half of its register, rotate amounts and bit indices at each
# end of their range (with and without bits above them), and bytes which are zero or have one bit.

    .data
    .balign 8
values:
    .dword  0, 1, 2, -1
    .dword  0x8000000000000000, 0x7fffffffffffffff      # The extremes of a register
    .dword  0x8000000000000001, 0x7ffffffffffffffe, -2  # One from each extreme, and from all ones
    .dword  0x0000000080000000, 0x000000007fffffff      # The extremes of a word
    .dword  0x0000000080000001, 0x000000007ffffffe      # One from each extreme of a word
    .dword  0x00000000ffffffff, 0xffffffff00000000      # A word of ones; nothing but an upper half
    .dword  0x3f, 0x41                                  # The highest amount; an amount of 1 with a bit above it
    .dword  0x80, 0x8000                                # A negative byte and halfword
    .dword  0x0123456789abcdef, 0xfedcba9876543210      # No byte is zero
    .dword  0x0100000000000000, 0xffffffffffffff7f      # The reverse of 1, and of the most positive value
    .dword  0x0100000000000080, 0xfeffffffffffff7f      # The reverse of one from each extreme
values_end:

# An instruction with every way its registers can be the same
    .macro  three op
    \op     t2, t0, t1
    \op     t0, t0, t1
    \op     t1, t0, t1
    \op     t2, t0, t0
    \op     t0, t0, t0
    .endm

    .macro  two op, extra:vararg
    \op     t2, t0 \extra
    \op     t0, t0 \extra
    .endm

    .text
    .globl  main
main:
    #-----------------------------------------------------------------------------------------
    # Two sources : every pair of values
    #-----------------------------------------------------------------------------------------
    la      s0, values
    la      s2, values_end
1:  la      s1, values
2:  ld      a0, 0(s0)
    ld      a1, 0(s1)
    .irp    op, sh1add, sh2add, sh3add, add.uw, sh1add.uw, sh2add.uw, sh3add.uw
    \op     a2, a0, a1
    .endr
    .irp    op, andn, orn, xnor, min, max, minu, maxu, rol, ror, rolw, rorw
    \op     a2, a0, a1
    .endr
    .irp    op, clmul, clmulh, clmulr, bclr, bext, binv, bset
    \op     a2, a0, a1
    .endr
    addi    s1, s1, 8
    bne     s1, s2, 2b
    addi    s0, s0, 8
    bne     s0, s2, 1b

    #-----------------------------------------------------------------------------------------
    # One source : every value. The immediates are the ends of their range
    #-----------------------------------------------------------------------------------------
    la      s0, values
1:  ld      a0, 0(s0)
    .irp    op, clz, ctz, cpop, clzw, ctzw, cpopw, sext.b, sext.h, zext.h, orc.b, rev8
    \op     a2, a0
    .endr
    .irp    n, 0, 1, 31, 63
    slli.uw a2, a0, \n
    rori    a2, a0, \n
    bclri   a2, a0, \n
    bexti   a2, a0, \n
    binvi   a2, a0, \n
    bseti   a2, a0, \n
    .endr
    .irp    n, 0, 1, 16, 31
    roriw   a2, a0, \n
    .endr
    addi    s0, s0, 8
    bne     s0, s2, 1b

    #-----------------------------------------------------------------------------------------
    # Every immediate : the operands of the instructions
    #-----------------------------------------------------------------------------------------
    li      a0, 0x0123456789abcdef
    .set    n, 0
    .rept   64
    slli.uw a2, a0, n
    rori    a2, a0, n
    bclri   a2, a0, n
    bexti   a2, a0, n
    binvi   a2, a0, n
    bseti   a2, a0, n
    .set    n, n + 1
    .endr
    .set    n, 0
    .rept   32
    roriw   a2, a0, n
    .set    n, n + 1
    .endr

    #-----------------------------------------------------------------------------------------
    # The registers of an instruction are the same
    #-----------------------------------------------------------------------------------------
    li      t0, 5
    li      t1, 3
    .irp    op, sh1add, sh2add, sh3add, add.uw, sh1add.uw, sh2add.uw, sh3add.uw
    three   \op
    .endr
    .irp    op, andn, orn, xnor, min, max, minu, maxu, rol, ror, rolw, rorw
    three   \op
    .endr
    .irp    op, clmul, clmulh, clmulr, bclr, bext, binv, bset
    three   \op
    .endr
    .irp    op, clz, ctz, cpop, clzw, ctzw, cpopw, sext.b, sext.h, zext.h, orc.b, rev8
    two     \op
    .endr
    .irp    op, slli.uw, rori, roriw, bclri, bexti, binvi, bseti
    two     \op, , 3
    .endr

    li      a0, 0
    ret
