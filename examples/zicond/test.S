# Zicond coverage : a directed test of the integer conditional operations
#
#   main    czero.eqz and czero.nez with every pair of the values, as value and condition
#           Every way their registers can be the same
#           A conditional select, as the specification builds one from the two

    .data
    .balign 8
values:
    .dword  0, 1, -1, 5, -5
    .dword  0x8000000000000000, 0x7fffffffffffffff      # The extremes : only the top bit, all but the top bit
    .dword  0x8000000000000001, 0x7ffffffffffffffe      # One from each extreme
values_end:

    .text
    .globl  main
main:
    la      s0, values
    la      s2, values_end
1:  la      s1, values
2:  ld      a0, 0(s0)
    ld      a1, 0(s1)
    czero.eqz a2, a0, a1
    czero.nez a2, a0, a1
    addi    s1, s1, 8
    bne     s1, s2, 2b
    addi    s0, s0, 8
    bne     s0, s2, 1b

    # The registers of an instruction are the same
    .irp    op, czero.eqz, czero.nez
    li      t0, 5
    li      t1, 3
    \op     t2, t0, t1
    \op     t0, t0, t1
    \op     t1, t0, t1
    \op     t2, t0, t0
    \op     t0, t0, t0
    .endr

    # a0 = a3 ? a1 : a2, without a branch
    li      a1, 11
    li      a2, 22
    li      a3, 1
    czero.eqz t0, a1, a3
    czero.nez t1, a2, a3
    or      a0, t0, t1
    addi    a0, a0, -11             # 0 : passed
    ret
