# Code size reduction coverage : a directed test of Zcb, Zcmp and Zcmt
#
#   main          Zcb : each load, store and extension with each value, misaligned and faulting
#                 Zcmp : push then pop of every list of registers with every amount of extra stack,
#                 each kind of pop, a stack which is unaligned and one where there is no memory,
#                 and the two-register moves
#                 Zcmt : the first and last entry of the table for cm.jt and cm.jalt, a table
#                 where there is no memory, and a mode of jvt which is reserved
#   trap_handler  Skip the instruction which trapped
#
# Instructions which trap are part of the test : their exception bins are what is being covered.

    .data
    .balign 8
scratch:
    .dword  0, 0

values:
    .dword  0, 1, 1, -1, 5, -5, -2
    .dword  0x8000000000000000, 0x7fffffffffffffff, 1   # The extremes of a register
    .dword  0x8000000000000001, 0x7ffffffffffffffe      # One from each extreme of a register
    .dword  0x0000000080000000, 0x000000007fffffff      # The extremes of a word
    .dword  0x8000, 0x7fff, 0x80, 0x7f                  # The extremes of a halfword and of a byte
    .dword  0x8001, 0x7ffe, 0x81, 0x7e                  # One from each extreme of a halfword and of a byte
    .dword  0xffffffffffff0000                          # Nothing in the lower halfword
values_end:

# Push a list of registers with an amount of extra stack, then pop it. The stack adjustment of
# the assembler is the whole of it : what the registers need, and the extra
    .macro  frame list, base
    .irp    extra, 0, 16, 32, 48
    cm.push {\list}, -(\base + \extra)
    cm.pop  {\list}, \base + \extra
    .endr
    .endm

    .text
    .globl  main
main:
    mv      s11, ra                 # The test uses every other register the push and pop save
    mv      s10, sp

    #-----------------------------------------------------------------------------------------
    # Zcb : each value stored, loaded back and extended
    #-----------------------------------------------------------------------------------------
    la      a0, scratch
    la      s0, values
    la      s1, values_end
1:  ld      a1, 0(s0)
    c.sb    a1, 0(a0)
    c.sh    a1, 2(a0)
    c.lbu   a2, 0(a0)
    c.lhu   a2, 2(a0)
    c.lh    a2, 2(a0)
    .irp    op, c.zext.b, c.sext.b, c.zext.h, c.sext.h, c.zext.w, c.not
    mv      a2, a1
    \op     a2
    .endr
    ld      a3, 8(s0)               # The next value : the last is multiplied by what follows the table
    mv      a2, a1
    c.mul   a2, a3
    addi    s0, s0, 8
    bne     s0, s1, 1b

    li      a2, 3
    c.mul   a2, a2                  # A value multiplied by itself

    # The base is also the register loaded or stored
    la      a0, scratch
    c.lbu   a0, 1(a0)
    la      a0, scratch
    c.lhu   a0, 0(a0)
    la      a0, scratch
    c.lh    a0, 0(a0)
    la      a0, scratch
    c.sb    a0, 3(a0)
    c.sh    a0, 0(a0)

    # Misaligned : the offset is even, so the base is odd
    la      a0, scratch + 1
    c.lhu   a2, 0(a0)
    c.lh    a2, 2(a0)
    c.sh    a2, 0(a0)

    # No memory
    li      a0, 0x40000000
    c.lbu   a2, 0(a0)
    c.lhu   a2, 0(a0)
    c.lh    a2, 0(a0)
    c.sb    a2, 0(a0)
    c.sh    a2, 0(a0)

    #-----------------------------------------------------------------------------------------
    # Zcmp : every list of registers with every amount of extra stack. On RV64 a register needs
    # eight bytes, and the stack moves in multiples of sixteen
    #-----------------------------------------------------------------------------------------
    frame   ra, 16
    frame   "ra, s0", 16
    frame   "ra, s0-s1", 32
    frame   "ra, s0-s2", 32
    frame   "ra, s0-s3", 48
    frame   "ra, s0-s4", 48
    frame   "ra, s0-s5", 64
    frame   "ra, s0-s6", 64
    frame   "ra, s0-s7", 80
    frame   "ra, s0-s8", 80
    frame   "ra, s0-s9", 96
    mv      a4, s10                 # s10 and s11 are about to be saved, and restored
    mv      a5, s11
    frame   "ra, s0-s11", 112

    # A pop which returns : to the address it restores to ra
    la      ra, 1f
    cm.push {ra, s0-s1}, -32
    cm.popret {ra, s0-s1}, 32
1:  la      ra, 2f
    cm.push {ra}, -64
    cm.popretz {ra}, 64             # Returns zero
2:
    # Every list and amount for the pops which return too : the operands of the instructions
    .irp    extra, 0, 16, 32, 48
    la      ra, 3f
    cm.push {ra, s0-s11}, -(112 + \extra)
    cm.popret {ra, s0-s11}, 112 + \extra
3:  la      ra, 4f
    cm.push {ra, s0-s2}, -(32 + \extra)
    cm.popretz {ra, s0-s2}, 32 + \extra
4:
    .endr

    # A stack pointer which is not a multiple of sixteen
    addi    sp, sp, -8
    cm.push {ra, s0}, -16
    cm.pop  {ra, s0}, 16
    la      ra, 1f
    cm.push {ra}, -16
    cm.popret {ra}, 16
1:  la      ra, 2f
    cm.push {ra}, -16
    cm.popretz {ra}, 16
2:  addi    sp, sp, 8

    # A stack where there is no memory. A push or pop which faults does not move the stack pointer
    li      sp, 0x40000100
    cm.push {ra, s0}, -16
    cm.pop  {ra, s0}, 16
    cm.popret {ra, s0}, 16
    cm.popretz {ra, s0}, 16
    mv      sp, a4

    #-----------------------------------------------------------------------------------------
    # Zcmp : two registers moved at once, with each value
    #-----------------------------------------------------------------------------------------
    la      t0, values
    la      t1, values_end
1:  ld      a0, 0(t0)
    ld      a1, 8(t0)
    cm.mvsa01 s0, s1
    cm.mva01s s1, s0                # a0 and a1 are exchanged
    cm.mvsa01 s7, s2
    cm.mva01s s2, s7
    addi    t0, t0, 8
    bne     t0, t1, 1b

    cm.mva01s s3, s3                # One saved register to both
    .insn   2, 0xadae               # cm.mvsa01 s3, s3 : reserved

    #-----------------------------------------------------------------------------------------
    # Zcmt : jumps (cm.jt) to the first 32 entries of the table, calls (cm.jalt) to the rest
    #-----------------------------------------------------------------------------------------
    la      t0, table
    csrw    jvt, t0

    cm.jt   0
jt_0:
    cm.jt   7
jt_7:
    cm.jt   31
jt_31:
    cm.jalt 32
    cm.jalt 100
    cm.jalt 255

    # A table where there is no memory : the entry cannot be fetched
    li      t0, 0x40000000
    csrw    jvt, t0
    cm.jt   1
    cm.jalt 33

    # A mode of jvt which is reserved
    la      t0, table
    ori     t0, t0, 1
    csrw    jvt, t0
    cm.jt   2
    cm.jalt 34

    mv      ra, a5
    li      a0, 0
    ret

# Called through the table : return
called:
    ret

    #-----------------------------------------------------------------------------------------
    # Skip the 16-bit instruction which trapped. Only 16-bit instructions trap in this test
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mepc
    addi    t5, t5, 2
    csrw    mepc, t5
    mret

    # The jump table : 256 addresses
    .section .rodata
    .balign 64
table:
    .dword  jt_0
    .fill   6, 8, 0
    .dword  jt_7
    .fill   23, 8, 0
    .dword  jt_31
    .dword  called
    .fill   67, 8, 0
    .dword  called
    .fill   154, 8, 0
    .dword  called
