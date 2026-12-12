# Loads and stores of every size

    .text
    .globl  main
main:
    la      t0, buffer
    li      t1, -2

    sb      t1, 0(t0)
    sh      t1, 2(t0)
    sw      t1, 4(t0)
    sd      t1, 8(t0)

    lb      t2, 0(t0)
    lbu     t2, 0(t0)
    lh      t2, 2(t0)
    lhu     t2, 2(t0)
    lw      t2, 4(t0)
    lwu     t2, 4(t0)
    ld      t2, 8(t0)

    # A negative offset
    addi    t0, t0, 16
    ld      t2, -8(t0)

    li      a0, 1
    bne     t1, t2, 1f
    li      a0, 0
1:  ret

    .data
    .balign 8
buffer:
    .dword  0, 0
