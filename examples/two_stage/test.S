# Two-stage translation : a directed test
#
#   main          Each case of both stages of the translation of an address of a guest
#   build         The page tables of a stage : an address reached through a leaf at a level
#   trap_handler  (M) a fault of a load or store : skip the instruction. A fault of a fetch, or an
#                 ecall : return to machine mode at s11. It uses t5 and t6 alone, which hold nothing
#                 across an instruction which traps
#
# Two pages at the end of the text are accessed :
#
#   good  Permitted by PMP. It begins with an ecall, which returns to machine mode when the guest
#         fetches it
#   bad   Refused by PMP : an access fault once it is translated
#
# Every mapping is the identity - a guest virtual address is its guest physical address, and that
# its physical address - but for the cases which are about the addresses themselves, as an
# instruction is found in the elf file by its address.
#
# Loads, stores and hlvx are made from machine mode by the hypervisor loads and stores, as VS or VU
# (hstatus.SPVP), and once by a load of machine mode with mstatus.MPRV and MPV. A fetch is made by
# returning to VS or VU at the address.
#
# Any other trap fails the test.

# A comment on the line of a #define would be part of what it defines

# mstatus : MPRV, MPP, MXR and MPV
#define MPRV    0x20000
#define MPP     0x1800
#define MXR     0x80000
#define MPV     (1 << 39)

# hstatus.SPVP : a hypervisor load or store is made as VS
#define SPVP    0x100

# vsstatus : SUM and MXR
#define SUM     0x40000

# ADUE of menvcfg and henvcfg : the processor sets A and D (Svadu)
#define ADUE    (1 << 61)

# The bits of an entry
#define V       0x01
#define R       0x02
#define W       0x04
#define X       0x08
#define U       0x10
#define A       0x40
#define D       0x80

# A leaf of the first stage, of VS (and with U of VU), and one of the second : always U
#define LEAF    (V|R|W|X|A|D)
#define G_LEAF  (LEAF|U)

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
# The tables of the first stage at each level, from level 0 : the root of a scheme of n levels is
# the table of level n - 1
    .balign 4096
vs_tables:
    .skip   5 * 4096
# The tables of the second stage below its root, and its root, of 16K
g_tables:
    .skip   4 * 4096
    .balign 16384
g_root:
    .skip   4 * 4096

    .text

# The tables of a stage : 0 (the first) or 1 (the second), a scheme of \levels levels (0 : bare), a
# leaf at \level with the bits \bits. The leaf maps the page of \target holding \address, moved by
# \pages pages (to make a superpage misaligned)
.macro  stage which, levels, level, bits, address=s2, target=s2, pages=0
    li      a0, \levels
    li      a1, \level
    li      a2, \bits
    mv      a4, \address
    mv      a5, \target
    li      a6, \which
    li      a7, \pages
    call    build
.endm

.macro  vs levels, level, bits, pages=0
    stage   0, \levels, \level, \bits, pages=\pages
.endm

.macro  g levels, level, bits, pages=0
    stage   1, \levels, \level, \bits, pages=\pages
.endm

# The mode of a hypervisor load or store : 1 VS, 0 VU
.macro  as_v spvp
    li      t0, SPVP
    .if \spvp
    csrs    hstatus, t0
    .else
    csrc    hstatus, t0
    .endif
.endm

# A load, a store and a load which reads what may be executed (hlvx), of the page at \page
.macro  loads page
    hlv.w   t1, (\page)
    addi    t2, \page, 8
    hsv.w   zero, (t2)
    hlvx.wu t1, (\page)
.endm

# pmp0 over the 4K page at \page, with the permissions \cfg (pmp1 permits all memory below it). pmp0 is
# put back over bad with none
.macro  pmp0 page, cfg
    srli    t0, \page, 2
    ori     t0, t0, 0x1ff
    csrw    pmpaddr0, t0
    li      t0, 0x1f18 | \cfg
    csrw    pmpcfg0, t0
.endm

# A fetch of \page, from VS (\mpp 1) or VU (\mpp 0)
.macro  fetch page, mpp
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, (\mpp << 11)
    csrs    mstatus, t0
    li      t0, MPV
    csrs    mstatus, t0
    csrw    mepc, \page
    la      s11, 1f
    mret
1:
.endm

# A fetch, a load and a store of good from VS, through a leaf of the first stage at \vl and one of the
# second at \gl, each b for bare : the sizes of both pages crossed
.macro  sizes vl, gl
    .ifc    \vl, b
    vs      0, 0, LEAF
    .else
    vs      5, \vl, LEAF
    .endif
    .ifc    \gl, b
    g       0, 0, G_LEAF
    .else
    g       5, \gl, G_LEAF
    .endif
    hlv.w   t1, (s2)
    addi    t2, s2, 8
    hsv.w   zero, (t2)
    fetch   s2, 1
.endm

# Every access of good, and a fetch from VS, with a leaf of each kind of the stage built
.macro  permissions
    loads   s2
    fetch   s2, 1
.endm

# A leaf at level 0 of the stage whose tables are at t0, mapping the page t1 to itself with the bits a2
.macro  leaf0
    srli    t3, t1, 12
    andi    t4, t3, 511
    slli    t4, t4, 3
    add     t4, t4, t0
    slli    t3, t3, 10
    or      t3, t3, a2
    sd      t3, 0(t4)
.endm

# The page tables of a stage. a0 the levels of its scheme (0 : bare), a1 the level of the leaf and a2
# its bits, a4 the address, a5 its target, a6 the stage (0 vsatp, 1 hgatp), a7 pages added to the leaf.
# Every entry of the path is written, so what an earlier call wrote is never reached. At level 0, bad
# has a leaf of its own, and in the second stage so has each page of the tables of the first
build:
    la      t0, vs_tables
    beqz    a6, 1f
    la      t0, g_tables
1:  beqz    a0, 8f
    addi    t2, a0, -1                          # The level of the entry
2:  li      t3, 9                               # The shift of the index of the level
    mul     t4, t2, t3
    addi    t4, t4, 12
    srl     t5, a4, t4
    li      t6, 511
    addi    t3, a0, -1
    bne     t2, t3, 3f
    beqz    a6, 3f
    li      t6, 2047                            # The root of the second stage has two more bits
3:  and     t5, t5, t6
    slli    t5, t5, 3
    slli    t6, t2, 12                          # The table of the level
    add     t6, t6, t0
    bne     t2, t3, 4f
    beqz    a6, 4f
    la      t6, g_root
4:  add     t5, t5, t6                          # The address of the entry
    beq     t2, a1, 5f
    addi    t6, t2, -1                          # Points to the table of the level below
    slli    t6, t6, 12
    add     t6, t6, t0
    srli    t6, t6, 12
    slli    t6, t6, 10
    ori     t6, t6, V
    sd      t6, 0(t5)
    addi    t2, t2, -1
    j       2b
5:  srl     t6, a5, t4                          # The leaf : the target, aligned to the size of the page
    sll     t6, t6, t4
    srli    t6, t6, 12
    add     t6, t6, a7
    slli    t6, t6, 10
    or      t6, t6, a2
    sd      t6, 0(t5)
    bnez    a1, 7f
    mv      t1, s3                              # At level 0 : bad
    leaf0
    beqz    a6, 7f
    la      t1, vs_tables                       # ... and the tables of the first stage
    li      t2, 5
6:  leaf0
    li      t3, 4096
    add     t1, t1, t3
    addi    t2, t2, -1
    bnez    t2, 6b
7:  addi    t6, a0, 5                           # The mode : 8 Sv39(x4), 9 Sv48(x4), 10 Sv57(x4)
    slli    t6, t6, 60
    addi    t3, a0, -1                          # ... and the root
    slli    t3, t3, 12
    add     t3, t3, t0
    beqz    a6, 9f
    la      t3, g_root
9:  srli    t3, t3, 12
    or      t6, t6, t3
    j       10f
8:  li      t6, 0                               # Bare
10: bnez    a6, 11f
    csrw    vsatp, t6
    j       12f
11: csrw    hgatp, t6
12: hfence.gvma zero, zero
    hfence.vvma zero, zero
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
    as_v    1

    #-----------------------------------------------------------------------------------------
    # The sizes of the pages of both stages, crossed : Sv57 and Sv57x4, or bare
    #-----------------------------------------------------------------------------------------
    .irp    vl, b, 0, 1, 2, 3, 4
    .irp    gl, b, 0, 1, 2, 3, 4
    sizes   \vl, \gl
    .endr
    .endr

    #-----------------------------------------------------------------------------------------
    # Every scheme of each stage : a load, through a leaf at level 0
    #-----------------------------------------------------------------------------------------
    .irp    vl, 0, 3, 4, 5
    .irp    gl, 0, 3, 4, 5
    vs      \vl, 0, LEAF
    g       \gl, 0, G_LEAF
    hlv.w   t1, (s2)
    .endr
    .endr

    #-----------------------------------------------------------------------------------------
    # The permissions of the leaf of each stage : readable, executable, writable. Refused by PMP
    #-----------------------------------------------------------------------------------------
    g       3, 0, G_LEAF
    .irp    bits, (V|R|A|D), (V|X|A|D), (V|R|W|A|D)
    vs      3, 0, \bits
    permissions
    .endr
    vs      0, 0, LEAF
    .irp    bits, (V|R|U|A|D), (V|X|U|A|D), (V|R|W|U|A|D)
    g       3, 0, \bits
    permissions
    .endr
    g       3, 0, G_LEAF
    loads   s3

    #-----------------------------------------------------------------------------------------
    # The U bit of the first stage against the mode : a page of VU from VS, with and without
    # vsstatus.SUM, and fetched; one of VS from VU
    #-----------------------------------------------------------------------------------------
    vs      3, 0, LEAF|U
    hlv.w   t1, (s2)                            # From VS, without SUM : a page fault
    li      t0, SUM
    csrs    vsstatus, t0
    hlv.w   t1, (s2)                            # With SUM
    csrc    vsstatus, t0
    fetch   s2, 1                               # Fetched from VS : a page fault
    as_v    0
    hlv.w   t1, (s2)                            # From VU
    vs      3, 0, LEAF
    hlv.w   t1, (s2)                            # A page of VS, from VU : a page fault
    as_v    1
    hlv.w   t1, (s2)                            # From VS

    #-----------------------------------------------------------------------------------------
    # MXR : a load of an executable page which is not readable. In the first stage vsstatus.MXR
    # or mstatus.MXR permits it, in the second only mstatus.MXR
    #-----------------------------------------------------------------------------------------
    vs      3, 0, (V|X|A|D)
    hlv.w   t1, (s2)                            # A page fault
    li      t0, MXR
    csrs    vsstatus, t0
    hlv.w   t1, (s2)
    csrc    vsstatus, t0
    csrs    mstatus, t0
    hlv.w   t1, (s2)
    csrc    mstatus, t0

    vs      0, 0, LEAF
    g       3, 0, (V|X|U|A|D)
    hlv.w   t1, (s2)                            # A guest page fault
    li      t0, MXR
    csrs    vsstatus, t0
    hlv.w   t1, (s2)                            # vsstatus.MXR is not of the second stage : a guest page fault
    csrc    vsstatus, t0
    csrs    mstatus, t0
    hlv.w   t1, (s2)
    csrc    mstatus, t0

    #-----------------------------------------------------------------------------------------
    # The accessed and dirty bits of each stage : clear, a fault; set by the processor, with
    # henvcfg.ADUE for the first stage and menvcfg.ADUE for the second; a load of a page which is
    # not dirty
    #-----------------------------------------------------------------------------------------
    g       3, 0, G_LEAF
    vs      3, 0, (V|R|W|X|D)
    hlv.w   t1, (s2)                            # Not accessed : a page fault
    vs      3, 0, (V|R|W|X|A)
    hsv.w   zero, (s2)                          # Not dirty : a page fault
    hlv.w   t1, (s2)
    li      t0, ADUE
    csrs    menvcfg, t0
    csrs    henvcfg, t0
    vs      3, 0, (V|R|W|X|D)
    hlv.w   t1, (s2)                            # Set by the processor
    vs      3, 0, (V|R|W|X|A)
    hsv.w   zero, (s2)
    li      t0, ADUE
    csrc    henvcfg, t0
    csrc    menvcfg, t0

    vs      0, 0, LEAF
    g       3, 0, (V|R|W|X|U|D)
    hlv.w   t1, (s2)                            # Not accessed : a guest page fault
    g       3, 0, (V|R|W|X|U|A)
    hsv.w   zero, (s2)                          # Not dirty : a guest page fault
    hlv.w   t1, (s2)
    li      t0, ADUE
    csrs    menvcfg, t0
    g       3, 0, (V|R|W|X|U|D)
    hlv.w   t1, (s2)                            # Set by the processor
    g       3, 0, (V|R|W|X|U|A)
    hsv.w   zero, (s2)
    li      t0, ADUE
    csrc    menvcfg, t0

    #-----------------------------------------------------------------------------------------
    # The store which sets A and D, refused. In the first stage by the second, whose leaves (also
    # those of the tables of the first) are not writable : a guest page fault. In the second stage by
    # PMP, which lets its table of level 0 be read and not written : an access fault. Neither entry
    # is changed
    #-----------------------------------------------------------------------------------------
    li      t0, ADUE
    csrs    menvcfg, t0
    csrs    henvcfg, t0
    vs      3, 0, (V|R|W|X|D)
    g       3, 0, (V|R|X|U|A|D)
    hlv.w   t1, (s2)                            # A cannot be set : a guest page fault
    vs      3, 0, (V|R|W|X|A)
    g       3, 0, (V|R|X|U|A|D)
    hsv.w   zero, (s2)                          # D cannot be set : a guest page fault
    li      t0, ADUE
    csrc    henvcfg, t0

    vs      0, 0, LEAF
    la      t1, g_tables
    pmp0    t1, 1                               # R : the table of level 0 of the second stage
    g       3, 0, (V|R|W|X|U|D)
    hlv.w   t1, (s2)                            # A cannot be set : an access fault
    g       3, 0, (V|R|W|X|U|A)
    hsv.w   zero, (s2)                          # D cannot be set : an access fault
    pmp0    s3, 0
    li      t0, ADUE
    csrc    menvcfg, t0

    #-----------------------------------------------------------------------------------------
    # hlvx needs PMP to permit both reading and executing : an entry over good with R alone, then X
    # alone, is an access fault once both stages have translated it
    #-----------------------------------------------------------------------------------------
    vs      3, 0, LEAF
    g       3, 0, G_LEAF
    pmp0    s2, 1
    hlvx.wu t1, (s2)
    pmp0    s2, 4
    hlvx.wu t1, (s2)
    pmp0    s3, 0

    #-----------------------------------------------------------------------------------------
    # Page faults of the first stage : each reason, and an entry which is not valid at each level
    #-----------------------------------------------------------------------------------------
    g       3, 0, G_LEAF
    vs      3, 0, LEAF
    li      t0, 1 << 40                         # Bits above 39 which are not copies of bit 38
    add     t0, t0, s2
    hlv.w   t1, (t0)
    .irp    level, 0, 1, 2, 3, 4
    vs      5, \level, 0
    hlv.w   t1, (s2)
    .endr
    vs      3, 0, (V|W|A|D)               # Writable and not readable : reserved
    hlv.w   t1, (s2)
    vs      3, 0, V                             # A pointer at the last level
    hlv.w   t1, (s2)
    vs      3, 1, LEAF, 1                       # A superpage which is not aligned
    hlv.w   t1, (s2)

    #-----------------------------------------------------------------------------------------
    # Guest page faults of the second stage : each reason, and an entry which is not valid at
    # each level
    #-----------------------------------------------------------------------------------------
    vs      0, 0, LEAF
    g       3, 0, G_LEAF
    li      t0, 1 << 41                         # Beyond the 41 bits of Sv39x4
    add     t0, t0, s2
    hlv.w   t1, (t0)
    .irp    level, 0, 1, 2, 3, 4
    g       5, \level, 0
    hlv.w   t1, (s2)
    .endr
    g       3, 0, (V|W|U|A|D)           # Writable and not readable : reserved
    hlv.w   t1, (s2)
    g       3, 0, V                             # A pointer at the last level
    hlv.w   t1, (s2)
    g       3, 0, LEAF                          # U clear : a page of the second stage must be of user mode
    hlv.w   t1, (s2)
    g       3, 1, G_LEAF, 1                     # A superpage which is not aligned
    hlv.w   t1, (s2)

    # Of an entry of the first stage : its root is not mapped by the second
    vs      3, 0, LEAF
    g       3, 0, G_LEAF
    la      t0, vs_tables + 2 * 4096
    srli    t0, t0, 12
    andi    t0, t0, 511
    slli    t0, t0, 3
    la      t1, g_tables
    add     t0, t0, t1
    sd      zero, 0(t0)
    hfence.gvma zero, zero
    hlv.w   t1, (s2)

    #-----------------------------------------------------------------------------------------
    # A guest physical address beyond the virtual addresses of a scheme : bit 39 of Sv39x4, with
    # the first stage bare
    #-----------------------------------------------------------------------------------------
    vs      0, 0, LEAF
    li      s4, 1 << 39
    add     s4, s4, s2
    stage   1, 3, 2, G_LEAF, address=s4
    hlv.w   t1, (s4)

    #-----------------------------------------------------------------------------------------
    # A load of machine mode, with mstatus.MPRV and MPV : made as VS, translated in both stages
    #-----------------------------------------------------------------------------------------
    vs      3, 0, LEAF
    g       3, 0, G_LEAF
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, MPRV | MPV | 0x800
    csrs    mstatus, t0
    lw      t1, 0(s2)
    li      t0, MPRV | MPV
    csrc    mstatus, t0

    csrw    vsatp, zero
    csrw    hgatp, zero
    li      a0, 0
    mv      ra, s10
    ret

    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mcause
    li      t6, 5                               # Load access fault
    beq     t5, t6, skip
    li      t6, 7                               # Store access fault
    beq     t5, t6, skip
    li      t6, 13                              # Load page fault
    beq     t5, t6, skip
    li      t6, 15                              # Store page fault
    beq     t5, t6, skip
    li      t6, 21                              # Load guest page fault
    beq     t5, t6, skip
    li      t6, 23                              # Store guest page fault
    beq     t5, t6, skip
    li      t6, 1                               # Instruction access fault
    beq     t5, t6, resume
    li      t6, 12                              # Instruction page fault
    beq     t5, t6, resume
    li      t6, 20                              # Instruction guest page fault
    beq     t5, t6, resume
    li      t6, 8                               # ecall from VU
    beq     t5, t6, resume
    li      t6, 10                              # ecall from VS
    beq     t5, t6, resume
    li      a0, 1
    j       exit

skip:
    csrr    t5, mepc
    addi    t5, t5, 4
    csrw    mepc, t5
    mret

# Back to machine mode, after the fetch
resume:
    li      t5, MPP
    csrs    mstatus, t5
    li      t5, MPV
    csrc    mstatus, t5
    csrw    mepc, s11
    mret
