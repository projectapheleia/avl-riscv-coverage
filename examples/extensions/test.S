# Every instruction of Zba, Zbb, Zbs and Zicond, once
#
# The instructions of ISA/Zba, ISA/Zbb, ISA/Zbs and ISA/Zicond are 100% covered (any_mode). The operand coverage of each instruction
# has a single register hit for each operand.

    .text
    .globl  main
main:
    li      a1, 0x0123456789abcdef
    li      a2, 13

    # Zba
    sh1add  a0, a1, a2
    sh2add  a0, a1, a2
    sh3add  a0, a1, a2
    add.uw  a0, a1, a2
    sh1add.uw a0, a1, a2
    sh2add.uw a0, a1, a2
    sh3add.uw a0, a1, a2
    slli.uw a0, a1, 4

    # Zbb
    andn    a0, a1, a2
    orn     a0, a1, a2
    xnor    a0, a1, a2
    clz     a0, a1
    clzw    a0, a1
    ctz     a0, a1
    ctzw    a0, a1
    cpop    a0, a1
    cpopw   a0, a1
    max     a0, a1, a2
    maxu    a0, a1, a2
    min     a0, a1, a2
    minu    a0, a1, a2
    sext.b  a0, a1
    sext.h  a0, a1
    zext.h  a0, a1
    rol     a0, a1, a2
    rolw    a0, a1, a2
    ror     a0, a1, a2
    rorw    a0, a1, a2
    rori    a0, a1, 40
    roriw   a0, a1, 20
    orc.b   a0, a1
    rev8    a0, a1

    # Zbs
    bclr    a0, a1, a2
    bclri   a0, a1, 50
    bext    a0, a1, a2
    bexti   a0, a1, 50
    binv    a0, a1, a2
    binvi   a0, a1, 50
    bset    a0, a1, a2
    bseti   a0, a1, 50

    # Zicond
    czero.eqz a0, a1, a2
    czero.nez a0, a1, a2

    li      a0, 0
    ret
