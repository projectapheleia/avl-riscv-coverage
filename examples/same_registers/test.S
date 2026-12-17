# Same registers : a directed test
#
#   or        Register-register : rd and rs1, rd and rs2, rs1 and rs2, and all three, the same
#   ori       Register-immediate : rd and rs1 the same
#   bne       rs1 and rs2 the same : never taken
#   c.lw      rd' and rs1' the same, for each of the eight registers it can name
#   c.sw      rs2' and rs1' the same
#   vmand.mm  As or, with the 32 vector registers
#   vmv2r.v   vd and vs2 the same : a group of two registers, so an even one
#
# Every register is used, sp and ra among them, so each instruction is one which leaves it as it
# was : or-ing a register with zero or with itself. Only the loads change a register, and they are
# made with the eight compressed registers, of which s0 and s1 are kept and restored.
#
# Each case on x0 has the other operand another register, as x0 with x0 would be all_same.

    .option norvc

    .data
    .balign 8
scratch:
    .dword  0

    .text
    .globl  main
main:
    # --- or, ori and bne with every register but x0
    .irp    r, ra, sp, gp, tp, t0, t1, t2, s0, s1, a0, a1, a2, a3, a4, a5, a6, a7, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, t3, t4, t5, t6
    or      \r, \r, zero
    or      \r, zero, \r
    or      zero, \r, \r
    or      \r, \r, \r
    ori     \r, \r, 0
    bne     \r, \r, fail
    .endr

    # ... and with x0
    or      zero, zero, t0
    or      zero, t0, zero
    or      t0, zero, zero
    or      zero, zero, zero
    ori     zero, zero, 0
    bne     zero, zero, fail

    # --- The compressed load and store, with each register they can name holding the address
    mv      t0, s0
    mv      t1, s1
    .option rvc
    .irp    r, s0, s1, a0, a1, a2, a3, a4, a5
    la      \r, scratch
    c.sw    \r, 0(\r)
    c.lw    \r, 0(\r)
    .endr
    .option norvc
    mv      s0, t0
    mv      s1, t1

    # --- The vector registers : mask instructions name single registers, whatever vtype holds
    vsetvli t0, zero, e8, m1, ta, ma
    .irp    n, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31
    vmand.mm v\n, v\n, v0
    vmand.mm v\n, v0, v\n
    vmand.mm v0, v\n, v\n
    vmand.mm v\n, v\n, v\n
    .endr
    # v0 against v0 is all_same : each case on v0 with v1
    vmand.mm v0, v0, v1
    vmand.mm v0, v1, v0
    vmand.mm v1, v0, v0

    .irp    n, 0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30
    vmv2r.v v\n, v\n
    .endr

    li      a0, 0
    ret

fail:
    li      a0, 1
    ret
