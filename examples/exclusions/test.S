# Exclusions : a test whose coverage is whole only with the bins it cannot hit left out
#
#   main          (M)  a load after a store of the same bytes, of bytes inside it, of bytes holding
#                      it, and of some of its bytes and others. The last is a misaligned load
#   trap_handler  (M)  skip the instruction which trapped
#
# spike traps the misaligned load : its exception is covered, and a load which shares some bytes of
# a store, and not others, cannot be (spike.txt). QEMU makes it : the overlap is covered, and its
# exception cannot be (qemu.txt). An access fault cannot be on this processor (exclusions.txt).
#
# Then a vector configuration is read back, and a fixed point instruction made before and after vxrm
# is written.

    .data
    .balign 8
scratch:
    .dword  0, 0

    .text
    .globl  main
main:
    .option push
    .option norvc                   # The loads are those of I, not of C
    la      a0, scratch

    # Each store changes memory : a store of what memory holds is no store to load after
    li      a1, 1
    sd      a1, 0(a0)
    ld      a2, 0(a0)               # The same bytes
    li      a1, 2
    sd      a1, 0(a0)
    lw      a2, 0(a0)               # Inside the store
    li      a1, 3
    sw      a1, 0(a0)
    ld      a2, 0(a0)               # Holding the store
    li      a1, 4
    sw      a1, 0(a0)
    ld      a2, 2(a0)               # Some of its bytes, and others : misaligned
    .option pop

    # A vector configuration, read back : its fields are known from the reads, whichever simulator
    vsetivli t0, 4, e32, m1, ta, ma
    csrr    t1, vtype
    csrr    t1, vl

    # A fixed point instruction before vxrm is written, whose rounding mode is not known, then after
    vaadd.vv v1, v2, v3
    csrwi   vxrm, 2                             # rdn
    vaadd.vv v1, v2, v3

    li      a0, 0
    ret

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mepc
    lhu     t6, 0(t5)
    andi    t6, t6, 3
    addi    t5, t5, 2
    li      t4, 3
    bne     t6, t4, 1f              # A 16-bit instruction
    addi    t5, t5, 2
1:  csrw    mepc, t5
    mret
