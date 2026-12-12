# Logic and shifts

    .text
    .globl  main
main:
    li      t0, 0x5a5a
    li      t1, 3

    and     t2, t0, t1
    or      t2, t0, t1
    xor     t2, t0, t1
    andi    t2, t0, 0xff
    ori     t2, t0, 0xff
    xori    t2, t0, -1
    sll     t2, t0, t1
    srl     t2, t0, t1
    sra     t2, t0, t1
    slli    t2, t0, 63
    srli    t2, t0, 1
    srai    t2, t0, 32
    sllw    t2, t0, t1
    srlw    t2, t0, t1
    sraw    t2, t0, t1
    slliw   t2, t0, 31
    srliw   t2, t0, 1
    sraiw   t2, t0, 16

    li      a0, 0
    ret
