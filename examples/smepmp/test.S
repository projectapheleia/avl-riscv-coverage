# Smepmp : a directed test
#
#   main          Hart 0 : MML, then MML and MMWP. Hart 1 : MMWP alone
#   trap_handler  (M) a fault of a load or store : skip the instruction. A fault of a fetch, or an
#                 ecall : return to machine mode at s11
#
# Each hart first sets mseccfg.RLB, so that its locked entries can still be changed, then covers
# its program with locked entries : the text for machine mode to read and execute (LR-X), and the
# data and stacks to read and write (LRW-). With MML set machine mode may only execute what a
# locked entry permits it to.
#
#   area     8 bytes matched by pmp0 alone : with MML, pmp0 is given each setting of L, R, W and X
#   outside  8 bytes no entry matches
#
# Both are at the end of the text, as an instruction executed from them is only traced if it is
# in the text of the elf file.
#
# Each is read, written and executed from machine mode and from supervisor mode. A load or
# store of supervisor mode is made by machine mode with mstatus.MPRV set and MPP supervisor; a fetch
# by returning to supervisor mode at it. Each begins with an ecall, which returns to
# machine mode if the fetch is permitted.
#
# Any other trap fails the test.

# mstatus : MPRV, MPP, and MPP of supervisor mode. A comment on the line of a #define would be
# part of what it defines
#define MPRV    0x20000
#define MPP     0x1800
#define MPP_S   0x0800

# mseccfg
#define MML     1
#define MMWP    2
#define RLB     4

# pmpcfg0 : pmp3 the text below area (locked TOR, R X), pmp5 everything above them (locked TOR,
# R W). pmp2 and pmp4 give the bottom of each region, and are off. pmp0 is the entry under test, and
# the matching of an entry (A) is NAPOT or NA4
#define CONFIG  0x00008b008d000000
#define NAPOT   0x18
#define NA4     0x10

    .option norvc

    .section .text.pages, "ax", @progbits
    .balign 8
area:
    ecall
    .word   0                                   # Written
outside:
    ecall
    .word   0

    .data
done:
    .word   0                                   # Hart 1 has finished

    .section .rodata
# pmp0 with each setting of L, R, W and X, as LRWX from 0 to 15
lrwx:
    .irp    b, 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15
    .byte   ((\b >> 3) << 7) | (((\b >> 2) & 1) << 0) | (((\b >> 1) & 1) << 1) | ((\b & 1) << 2) | NAPOT
    .endr

    .text

# Machine mode makes its loads and stores as supervisor mode, then as itself again. A trap of a
# load or store of machine mode sets MPP to machine mode, so it is set again for each
.macro  as_s
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, MPP_S | MPRV
    csrs    mstatus, t0
.endm

.macro  as_m
    li      t0, MPRV
    csrc    mstatus, t0
.endm

# Read, write and execute \page, from machine mode then from supervisor mode
.macro  accesses page
    lw      t1, 0(\page)
    sw      zero, 4(\page)
    la      s11, 1f
    jalr    ra, 0(\page)
1:  as_s
    lw      t1, 0(\page)
    as_s
    sw      zero, 4(\page)
    as_m
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, MPP_S
    csrs    mstatus, t0
    csrw    mepc, \page
    la      s11, 2f
    mret
2:
.endm

# Give the hart its locked entries, and pmp0 the region area
setup:
    csrsi   mseccfg, RLB
    li      t0, 0x80000000 >> 2
    csrw    pmpaddr2, t0
    la      t0, area
    srli    t0, t0, 2
    csrw    pmpaddr3, t0
    la      t0, outside + 8
    srli    t0, t0, 2
    csrw    pmpaddr4, t0
    li      t0, 0x88000000 >> 2
    csrw    pmpaddr5, t0
    la      t0, area
    srli    t0, t0, 2                           # NAPOT : 8 bytes
    csrw    pmpaddr0, t0
    li      t0, CONFIG
    csrw    pmpcfg0, t0
    ret

    .globl  main
main:
    mv      s10, ra
    call    setup
    la      s2, area
    la      s4, outside
    li      s3, CONFIG
    bnez    a0, hart1

    # --- MML : pmp0 with each setting of L, R, W and X
    csrsi   mseccfg, MML
    la      s0, lrwx
    li      s1, 16
3:  lbu     t0, 0(s0)
    or      t0, t0, s3
    csrw    pmpcfg0, t0
    accesses s2
    addi    s0, s0, 1
    addi    s1, s1, -1
    bnez    s1, 3b

    # An access pmp0 matches only part of : a region of 4 bytes, and a load of 8
    la      t0, area
    srli    t0, t0, 2
    csrw    pmpaddr0, t0
    li      t0, 0x80 | NA4 | 7
    or      t0, t0, s3
    csrw    pmpcfg0, t0
    ld      t1, 0(s2)
    as_s
    ld      t1, 0(s2)
    as_m

    # Memory no entry matches, with MML and then with MML and MMWP
    accesses s4
    csrsi   mseccfg, MMWP
    accesses s4

    # Wait for hart 1
    la      t0, done
4:  lw      t1, 0(t0)
    beqz    t1, 4b
    li      a0, 0
    mv      ra, s10
    ret

    # --- MMWP alone : memory no entry matches
hart1:
    csrsi   mseccfg, MMWP
    accesses s4
    la      t0, done
    li      t1, 1
    sw      t1, 0(t0)
5:  wfi
    j       5b

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t0, mcause
    li      t1, 5                               # Load access fault
    beq     t0, t1, skip
    li      t1, 7                               # Store access fault
    beq     t0, t1, skip
    li      t1, 1                               # Instruction access fault
    beq     t0, t1, resume
    li      t1, 9                               # ecall from supervisor mode
    beq     t0, t1, resume
    li      t1, 11                              # ecall from machine mode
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
