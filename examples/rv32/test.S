# Every shift amount of the RV32 immediate shifts
#
# operands.slli / operands.srli / operands.srai : the shamtw coverpoint is 100% covered.
# The register coverpoints are not - only t0, t1 and t2 are used.

    .text
    .globl  main
main:
    mv      s0, ra
    li      t0, 0x80000001

    # Shift by 0 .. 31
    .set    n, 0
    .rept   32
    slli    t1, t0, n
    srli    t2, t0, n
    srai    t2, t0, n
    .set    n, n + 1
    .endr

    # The compressed shifts have no shift by 0
    .set    n, 1
    .rept   31
    c.slli  t1, n
    .set    n, n + 1
    .endr

    # c.jal only exists in RV32 : the same encoding is c.addiw in RV64
    c.jal   leaf

    li      a0, 0
    jr      s0

leaf:
    mul     t1, t0, t0
    mulhu   t2, t0, t0
    ret
