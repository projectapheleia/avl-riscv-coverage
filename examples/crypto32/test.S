# Scalar cryptography coverage : a directed test of Zk and Zks on RV32
#
#   main    Every instruction with two sources, with every pair of the values and, where it has
#           one, every byte selector
#           Every instruction with one source with every value
#           Every way the registers of each instruction can be the same
#           unzip of zip is the value it began with
#
# The values are those the coverage plan asks for : the extremes of a register, of a halfword
# and of a byte, bytes with one bit set, a value in one half of a register only and in its even
# or odd bits only, and indices into a table of four bytes or eight nibbles.

    .data
    .balign 4
values:
    .word   0, 1, -1
    .word   0x80000000, 0x7fffffff                      # The extremes of a register
    .word   0x80000001, 0x7ffffffe, -2                  # One from each extreme, and from all ones
    .word   0x0000ffff, 0xffff0000                      # Each half
    .word   0x55555555, 0xaaaaaaaa                      # The even bits, the odd bits
    .word   0xff, 0x8000, 0x80, 0x1000                  # A byte of ones; a byte with one bit
    .word   0x03020100                                  # Every index of a table of bytes
    .word   0x01234567, 0xfedcba98                      # Every index of a table of nibbles, and beyond it
    .word   0x01000000, 0xffffff7f                      # The reverse of 1, and of the most positive value
    .word   0x01000080, 0xfeffff7f                      # The reverse of one from each extreme
values_end:

# An instruction with every way its registers can be the same
    .macro  three op, extra:vararg
    \op     t2, t0, t1 \extra
    \op     t0, t0, t1 \extra
    \op     t1, t0, t1 \extra
    \op     t2, t0, t0 \extra
    \op     t0, t0, t0 \extra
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
2:  lw      a0, 0(s0)
    lw      a1, 0(s1)
    .irp    op, pack, packh, xperm4, xperm8
    \op     a2, a0, a1
    .endr
    .irp    op, andn, orn, xnor, rol, ror, clmul, clmulh
    \op     a2, a0, a1
    .endr
    .irp    op, sha512sig0h, sha512sig0l, sha512sig1h, sha512sig1l, sha512sum0r, sha512sum1r
    \op     a2, a0, a1
    .endr
    .irp    bs, 0, 1, 2, 3
    aes32esi  a2, a0, a1, \bs
    aes32esmi a2, a0, a1, \bs
    aes32dsi  a2, a0, a1, \bs
    aes32dsmi a2, a0, a1, \bs
    sm4ed   a2, a0, a1, \bs
    sm4ks   a2, a0, a1, \bs
    .endr
    addi    s1, s1, 4
    bne     s1, s2, 2b
    addi    s0, s0, 4
    bne     s0, s2, 1b

    #-----------------------------------------------------------------------------------------
    # One source : every value. unzip undoes zip
    #-----------------------------------------------------------------------------------------
    la      s0, values
1:  lw      a0, 0(s0)
    .irp    op, brev8, rev8, unzip, sm3p0, sm3p1, sha256sig0, sha256sig1, sha256sum0, sha256sum1
    \op     a2, a0
    .endr
    .irp    n, 0, 1, 16, 31
    rori    a2, a0, \n
    .endr
    zip     a2, a0
    unzip   a2, a2
    bne     a2, a0, fail
    addi    s0, s0, 4
    bne     s0, s2, 1b

    #-----------------------------------------------------------------------------------------
    # The registers of an instruction are the same
    #-----------------------------------------------------------------------------------------
    li      t0, 5
    li      t1, 3
    .irp    op, pack, packh, xperm4, xperm8, andn, orn, xnor, rol, ror, clmul, clmulh
    three   \op
    .endr
    .irp    op, sha512sig0h, sha512sig0l, sha512sig1h, sha512sig1l, sha512sum0r, sha512sum1r
    three   \op
    .endr
    .irp    op, aes32esi, aes32esmi, aes32dsi, aes32dsmi, sm4ed, sm4ks
    three   \op, , 1
    .endr
    .irp    op, brev8, rev8, zip, unzip, sm3p0, sm3p1, sha256sig0, sha256sig1, sha256sum0, sha256sum1
    two     \op
    .endr
    two     rori, , 3

    # Every rotate amount : the operands of the instruction
    li      a0, 0x01234567
    .set    n, 0
    .rept   32
    rori    a2, a0, n
    .set    n, n + 1
    .endr

    li      a0, 0
    ret

fail:
    li      a0, 1
    ret
