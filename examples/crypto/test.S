# Scalar cryptography coverage : a directed test of Zk and Zks on RV64
#
#   main          Every instruction with two sources, with every pair of the values
#                 Every instruction with one source with every value, and every rotate amount
#                 Every byte selector of SM4, and every round number of the AES key schedule
#                 A round number which is reserved
#                 Every way the registers of each instruction can be the same
#                 The entropy source : read with a write, and read without one, which is refused;
#                 from user mode, without and with the permission of mseccfg
#                 AES-128 of the example of FIPS-197, appendix C.1
#   user          Return to the caller in user mode
#   trap_handler  Skip the instruction which trapped; an ecall of user mode returns in machine mode
#
# The values are those the coverage plan asks for : the extremes of a register, of a word (with
# and without something above it), of a halfword and of a byte, bytes with one bit set, and
# indices into a table of eight bytes or sixteen nibbles.

    .data
    .balign 8
values:
    .dword  0, 1, -1
    .dword  0x8000000000000000, 0x7fffffffffffffff      # The extremes of a register
    .dword  0x8000000000000001, 0x7ffffffffffffffe, -2  # One from each extreme, and from all ones
    .dword  0x0000000080000000, 0x000000007fffffff      # The extremes of a word
    .dword  0x0000000080000001, 0x000000007ffffffe      # One from each extreme of a word
    .dword  0x00000000ffffffff, 0xffffffff00000000      # A word of ones; nothing but an upper half
    .dword  0xffffffff80000000, 0x0000000100000001      # A word with something above it
    .dword  0xffff, 0xff                                # A halfword and a byte of ones
    .dword  0x8000, 0x80, 0x1000                        # A byte with one bit, at each end and between
    .dword  0x0706050403020100                          # Every index of a table of bytes
    .dword  0x0123456789abcdef, 0xfedcba9876543210      # Every index of a table of nibbles; no byte is zero
    .dword  0x0100000000000000, 0xffffffffffffff7f      # The reverse of 1, and of the most positive value
    .dword  0x0100000000000080, 0xfeffffffffffff7f      # The reverse of one from each extreme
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
2:  ld      a0, 0(s0)
    ld      a1, 0(s1)
    .irp    op, pack, packh, packw, xperm4, xperm8
    \op     a2, a0, a1
    .endr
    .irp    op, andn, orn, xnor, rol, ror, rolw, rorw, clmul, clmulh
    \op     a2, a0, a1
    .endr
    .irp    op, aes64es, aes64esm, aes64ds, aes64dsm, aes64ks2
    \op     a2, a0, a1
    .endr
    .irp    bs, 0, 1, 2, 3
    sm4ed   a2, a0, a1, \bs
    sm4ks   a2, a0, a1, \bs
    .endr
    addi    s1, s1, 8
    bne     s1, s2, 2b
    addi    s0, s0, 8
    bne     s0, s2, 1b

    #-----------------------------------------------------------------------------------------
    # One source : every value, and every round number of the key schedule
    #-----------------------------------------------------------------------------------------
    la      s0, values
1:  ld      a0, 0(s0)
    .irp    op, brev8, rev8, aes64im, sm3p0, sm3p1
    \op     a2, a0
    .endr
    .irp    n, 0, 1, 31, 63
    rori    a2, a0, \n
    .endr
    .irp    n, 0, 1, 16, 31
    roriw   a2, a0, \n
    .endr
    .irp    op, sha256sig0, sha256sig1, sha256sum0, sha256sum1, sha512sig0, sha512sig1, sha512sum0, sha512sum1
    \op     a2, a0
    .endr
    .set    n, 0
    .rept   11
    aes64ks1i a2, a0, n
    .set    n, n + 1
    .endr
    addi    s0, s0, 8
    bne     s0, s2, 1b

    #-----------------------------------------------------------------------------------------
    # A round number of 11 is reserved : aes64ks1i a2, a0, 11
    #-----------------------------------------------------------------------------------------
    .insn   i 0x13, 1, a2, a0, 0x31b

    #-----------------------------------------------------------------------------------------
    # The registers of an instruction are the same
    #-----------------------------------------------------------------------------------------
    li      t0, 5
    li      t1, 3
    .irp    op, pack, packh, packw, xperm4, xperm8, aes64es, aes64esm, aes64ds, aes64dsm, aes64ks2
    three   \op
    .endr
    .irp    op, andn, orn, xnor, rol, ror, rolw, rorw, clmul, clmulh
    three   \op
    .endr
    three   sm4ed, , 1
    three   sm4ks, , 2
    .irp    op, brev8, aes64im, sm3p0, sm3p1
    two     \op
    .endr
    .irp    op, sha256sig0, sha256sig1, sha256sum0, sha256sum1, sha512sig0, sha512sig1, sha512sum0, sha512sum1
    two     \op
    .endr
    two     aes64ks1i, , 4
    two     rev8
    two     rori, , 3
    two     roriw, , 3

    # Every rotate amount : the operands of the instructions
    li      a0, 0x0123456789abcdef
    .set    n, 0
    .rept   64
    rori    a2, a0, n
    .set    n, n + 1
    .endr
    .set    n, 0
    .rept   32
    roriw   a2, a0, n
    .set    n, n + 1
    .endr

    #-----------------------------------------------------------------------------------------
    # The entropy source. A read must also write; one which does not is an illegal instruction
    #-----------------------------------------------------------------------------------------
    csrrw   a0, seed, x0
    csrrw   a0, seed, x0
    csrrs   a0, seed, x0

    # User mode is refused the entropy source until mseccfg.USEED gives it. All of memory is
    # opened to user mode first
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    jal     t1, user
    csrrw   a0, seed, x0                    # Refused
    ecall

    li      s3, 1 << 8                      # mseccfg.USEED
    csrs    0x747, s3
    jal     t1, user
    csrrw   a0, seed, x0
    ecall
    csrc    0x747, s3

    #-----------------------------------------------------------------------------------------
    # AES-128, FIPS-197 appendix C.1 : key 000102...0f, plaintext 00112233...ff
    #
    #   a0, a1  The state, lower and upper half
    #   t0, t1  The round key
    #-----------------------------------------------------------------------------------------
    li      t0, 0x0706050403020100
    li      t1, 0x0f0e0d0c0b0a0908
    li      a0, 0x7766554433221100
    li      a1, 0xffeeddccbbaa9988

    # One round : add the round key, the round itself, and the next round key
    .macro  aes_round n, op
    xor     a0, a0, t0
    xor     a1, a1, t1
    \op     a2, a0, a1
    \op     a1, a1, a0
    mv      a0, a2
    aes64ks1i t2, t1, \n
    aes64ks2  t0, t2, t0
    aes64ks2  t1, t0, t1
    .endm

    .irp    n, 0, 1, 2, 3, 4, 5, 6, 7, 8
    aes_round \n, aes64esm
    .endr
    aes_round 9, aes64es
    xor     a0, a0, t0
    xor     a1, a1, t1

    li      t0, 0x30047b6ad8e0c469
    li      t1, 0x5ac5b47080b7cdd8
    bne     a0, t0, fail
    bne     a1, t1, fail

    li      a0, 0
    ret

fail:
    li      a0, 1
    ret

    #-----------------------------------------------------------------------------------------
    # Return to the caller in user mode. An ecall is the way back to machine mode
    #-----------------------------------------------------------------------------------------
user:
    li      t0, 0x1800
    csrc    mstatus, t0
    csrw    mepc, t1
    mret

    #-----------------------------------------------------------------------------------------
    # Skip the instruction which trapped, and stay in machine mode after an ecall of user mode.
    # Only 32-bit instructions trap in this test
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mepc
    addi    t5, t5, 4
    csrw    mepc, t5
    csrr    t5, mcause
    addi    t5, t5, -8
    bnez    t5, 1f
    li      t5, 0x1800
    csrs    mstatus, t5
1:  mret
