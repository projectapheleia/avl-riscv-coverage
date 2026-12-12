# Addition, subtraction and comparison

    .text
    .globl  main
main:
    li      t0, 100
    li      t1, -7

    add     t2, t0, t1
    sub     t2, t0, t1
    addw    t2, t0, t1
    subw    t2, t0, t1
    addi    t2, t0, -2048
    addi    t2, t0, 2047
    addiw   t2, t0, 1
    slt     t2, t0, t1
    sltu    t2, t0, t1
    slti    t2, t0, -1
    sltiu   t2, t0, 1
    lui     t2, 0xfffff
    auipc   t2, 0

    li      a0, 0
    ret
