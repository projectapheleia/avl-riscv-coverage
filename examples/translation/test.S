# Translation cross : a directed test
#
#   main          Each scheme, each level of its leaves, each mode, each result, each access
#   build         The page tables : the address of good reached through a leaf at a level
#   trap_handler  (M) a fault of a load or store : skip the instruction. A fault of a fetch, or an
#                 ecall : return to machine mode at s11
#
# Two pages at the end of the text are accessed :
#
#   good  Permitted by PMP. It begins with an ecall, which returns to machine mode when it is
#         fetched
#   bad   Refused by PMP to supervisor and user mode : an access fault once it is translated
#
# Every mapping is the identity - a virtual address is its physical address - as an instruction is
# found in the elf file by its address, and only one which is found is traced. A leaf above level 0
# maps the superpage which holds both pages : 2M or 1G from 0x80000000, 512G or 256T from 0. At
# level 0 each page has a leaf of its own.
#
# For each size of page and each mode, a fetch, a load and a store are made :
#
#   translated    of good, through a leaf of the mode
#   page_fault    of good, through a leaf of the other mode : U set for supervisor mode (which may
#                 not access a page of user mode without SUM, nor execute one), clear for user mode
#   access_fault  of bad, through a leaf of the mode
#
# A load or store of supervisor or user mode is made by machine mode with mstatus.MPRV set and MPP
# the mode; a fetch by returning to the mode at the address.
#
# Any other trap fails the test.

# mstatus : MPRV, MPP, and MPP of supervisor mode. A comment on the line of a #define would be
# part of what it defines
#define MPRV    0x20000
#define MPP     0x1800
#define MPP_S   0x0800
#define MPP_U   0

# A leaf : V, R, W, X, A and D, and U for a page of user mode
#define LEAF    0xcf
#define USER    0x10

    .option norvc

    .section .text.pages, "ax", @progbits
    .balign 4096
good:
    ecall
    .balign 4096
bad:
    ecall
    .balign 4096

    .data
    .balign 4096
# The table of each level, from level 0
tables:
    .skip   5 * 4096

    .text

# Machine mode makes its loads and stores as the mode in MPP, then as itself again. A trap of a
# load or store of machine mode sets MPP to machine mode, so it is set again for each
.macro  as mode
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, MPRV | \mode
    csrs    mstatus, t0
.endm

.macro  as_m
    li      t0, MPRV
    csrc    mstatus, t0
.endm

# A load, a store and a fetch of \page from \mode
.macro  accesses page, mode
    as      \mode
    lw      t1, 0(\page)
    as_m
    as      \mode
    sw      zero, 8(\page)
    as_m
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, \mode
    csrs    mstatus, t0
    csrw    mepc, \page
    la      s11, 1f
    mret
1:
.endm

# Each result from \mode, with a leaf at level \level of a scheme of \levels levels. \own is the
# U bit of a page of the mode, \other that of the other mode
.macro  results levels, level, mode, own, other
    li      a0, \levels
    li      a1, \level
    li      a2, LEAF | \own
    call    build
    accesses s2, \mode
    accesses s3, \mode
    li      a2, LEAF | \other
    call    build
    accesses s2, \mode
.endm

# Both modes, with a leaf at level \level
.macro  level levels, level
    results \levels, \level, MPP_S, 0, USER
    results \levels, \level, MPP_U, USER, 0
.endm

# The page tables for a scheme of a0 levels, its leaf at level a1 with the bits a2, and satp
build:
    la      t0, tables
    la      t1, good
    addi    t2, a0, -1                          # The level of the entry
1:  li      t3, 9                               # The shift of the index of the level
    mul     t4, t2, t3
    addi    t4, t4, 12
    srl     t5, t1, t4
    andi    t5, t5, 511
    slli    t5, t5, 3
    slli    t6, t2, 12
    add     t6, t6, t0
    add     t5, t5, t6                          # The address of the entry
    beq     t2, a1, 2f
    addi    t6, t2, -1                          # Points to the table of the level below
    slli    t6, t6, 12
    add     t6, t6, t0
    srli    t6, t6, 12
    slli    t6, t6, 10
    ori     t6, t6, 1
    sd      t6, 0(t5)
    addi    t2, t2, -1
    j       1b
2:  srl     t6, t1, t4                          # The leaf : good, aligned to the size of the page
    sll     t6, t6, t4
    srli    t6, t6, 12
    slli    t6, t6, 10
    or      t6, t6, a2
    sd      t6, 0(t5)
    bnez    a1, 3f
    la      t3, bad                             # At level 0, bad has a leaf of its own
    srli    t3, t3, 12
    andi    t5, t3, 511
    slli    t5, t5, 3
    add     t5, t5, t0
    slli    t6, t3, 10
    or      t6, t6, a2
    sd      t6, 0(t5)
3:  addi    t6, a0, 5                           # satp : the mode (8 Sv39, 9 Sv48, 10 Sv57) and the root
    slli    t6, t6, 60
    addi    t3, a0, -1
    slli    t3, t3, 12
    add     t3, t3, t0
    srli    t3, t3, 12
    or      t6, t6, t3
    csrw    satp, t6
    sfence.vma
    ret

    .globl  main
main:
    mv      s10, ra

    # PMP : pmp0 refuses bad (NAPOT, 4K), pmp1 permits everything else (NAPOT, all of memory)
    la      t0, bad
    srli    t0, t0, 2
    ori     t0, t0, 0x1ff
    csrw    pmpaddr0, t0
    li      t0, -1
    csrw    pmpaddr1, t0
    li      t0, 0x1f18
    csrw    pmpcfg0, t0

    la      s2, good
    la      s3, bad

    level   3, 0
    level   3, 1
    level   3, 2
    level   4, 0
    level   4, 1
    level   4, 2
    level   4, 3
    level   5, 0
    level   5, 1
    level   5, 2
    level   5, 3
    level   5, 4

    csrw    satp, zero
    li      a0, 0
    mv      ra, s10
    ret

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    li      t1, 5                               # Load access fault
    beq     t0, t1, skip
    li      t1, 7                               # Store access fault
    beq     t0, t1, skip
    li      t1, 13                              # Load page fault
    beq     t0, t1, skip
    li      t1, 15                              # Store page fault
    beq     t0, t1, skip
    li      t1, 1                               # Instruction access fault
    beq     t0, t1, resume
    li      t1, 12                              # Instruction page fault
    beq     t0, t1, resume
    li      t1, 8                               # ecall from user mode
    beq     t0, t1, resume
    li      t1, 9                               # ecall from supervisor mode
    beq     t0, t1, resume
    li      a0, 1
    j       exit

skip:
    csrr    t0, mepc
    addi    t0, t0, 4
    csrw    mepc, t0
    mret

resume:
    li      t0, MPP
    csrs    mstatus, t0
    csrw    mepc, s11
    mret
