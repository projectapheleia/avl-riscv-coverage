# Vector cryptography : a directed test
#
#   main          Each instruction with each configuration, then the round numbers
#   trap_handler  (M) an illegal instruction : skip it
#
# With a VLEN of 128 bits a register holds one element group of 4 elements of 32 bits (EGW 128).
# Each instruction is executed :
#
#   with the register group exactly one element group, vl one group, tail agnostic
#   with a register group of several, vl two groups, tail undisturbed
#   with vstart at the second group, and within the first (illegal)
#   with vl zero, and half a group (illegal)
#   with a register group too small (illegal), and a SEW not allowed (illegal)
#
# SM3 has groups of 8 elements (EGW 256), and SHA-512 of 4 elements of 64 bits : one group is two
# registers. vstart is written back to zero after each, as the log shows only what is written.
#
# vd is v8, vs2 v16 and vs1 v24. Any other trap fails the test.

    .option norvc

    .text

# \instr with each configuration : SEW \sew, element groups of \egs, LMULs \exact, \several and
# \small, and a SEW \other not allowed
.macro  configurations sew, egs, exact, several, small, other, instr
    li      a5, \egs
    vsetvli t0, a5, e\sew, \exact, ta, ma
    \instr
    li      a5, 2 * \egs
    vsetvli t0, a5, e\sew, \several, tu, ma
    \instr
    csrwi   vstart, \egs
    \instr
    csrwi   vstart, 1
    \instr
    csrwi   vstart, 0
    li      a5, 0
    vsetvli t0, a5, e\sew, \several, tu, ma
    \instr
    li      a5, \egs / 2
    vsetvli t0, a5, e\sew, \several, tu, ma
    \instr
    li      a5, \egs
    vsetvli t0, a5, e\sew, \small, ta, ma
    \instr
    vsetvli t0, a5, e\other, m1, ta, ma
    \instr
.endm

    .globl  main
main:
    # --- GHASH, AES, SM4 : 4 elements of 32 bits
    .irp    instr, "vghsh.vv v8, v16, v24", "vgmul.vv v8, v16", "vaesef.vv v8, v16", "vaesef.vs v8, v16", "vaesem.vv v8, v16", "vaesem.vs v8, v16", "vaesdf.vv v8, v16", "vaesdf.vs v8, v16", "vaesdm.vv v8, v16", "vaesdm.vs v8, v16", "vaesz.vs v8, v16", "vaeskf1.vi v8, v16, 1", "vaeskf2.vi v8, v16, 2", "vsm4k.vi v8, v16, 0", "vsm4r.vv v8, v16", "vsm4r.vs v8, v16"
    configurations 32, 4, m1, m2, mf2, 64, "\instr"
    .endr

    # --- SHA-2 : 4 elements of 32 bits (SHA-256) and of 64 (SHA-512)
    .irp    instr, "vsha2ch.vv v8, v16, v24", "vsha2cl.vv v8, v16, v24", "vsha2ms.vv v8, v16, v24"
    configurations 32, 4, m1, m2, mf2, 16, "\instr"
    configurations 64, 4, m2, m4, m1, 16, "\instr"
    .endr

    # --- SM3 : 8 elements of 32 bits
    .irp    instr, "vsm3c.vi v8, v16, 0", "vsm3me.vv v8, v16, v24"
    configurations 32, 8, m2, m4, m1, 64, "\instr"
    .endr

    # --- The round numbers
    li      a5, 4
    vsetvli t0, a5, e32, m1, ta, ma
    vaeskf1.vi v8, v16, 0                       # Out of range : 0, and above 10
    vaeskf1.vi v8, v16, 11
    vaeskf2.vi v8, v16, 1                       # Out of range : below 2, and above 14
    vaeskf2.vi v8, v16, 15
    vaeskf1.vi v8, v16, 17                      # Bit 4 is ignored : round 1, in range
    vaeskf2.vi v8, v16, 18                      # ... and round 2
    .irp    round, 1, 2, 3, 4, 5, 6, 7
    vsm4k.vi v8, v16, \round
    .endr
    li      a5, 8
    vsetvli t0, a5, e32, m2, ta, ma
    vsm3c.vi v8, v16, 5
    vsm3c.vi v8, v16, 31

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
