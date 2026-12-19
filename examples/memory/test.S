# Memory protection and translation : a directed test of the memory coverage plan
#
#   main          (M)  all of it. The loads and stores are made from machine mode with
#                      mstatus.MPRV set, so are protected and translated as the mode in mstatus.MPP
#                      (macros load, store) : a fault returns to the instruction after. A fetch is
#                      not changed by MPRV, so is made by going to the mode (macro enter)
#   u_stub        (S, U)  an environment call, which returns to machine mode
#   cross         (S)  an instruction of four bytes which lies across two pages
#   trap_handler  (M)  a fault of a load or store : skip the instruction. A fault of a fetch, or an
#                      environment call : return to machine mode at s10
#
#   1  Physical memory protection, entry by entry : NAPOT, NA4 and TOR, read, write and execute
#      allowed and refused, alone and over an entry of lower priority
#   2  The edges of a region, the sizes of a NAPOT region, supervisor mode
#   3  Sv39 : each permission, privilege, size of page and reason for a page fault. Accessed and
#      dirty bits, set by the processor with menvcfg.ADUE, and refused by PMP where the page table
#      may not be written. Fetches, from supervisor and user mode
#   4  Sv48 and Sv57 : each size of page, and the faults which are theirs
#   5  Every entry locked : it applies to machine mode

#define MPRV    0x20000
#define MPP     0x1800
#define SUM     0x40000
#define MXR     0x80000

#define M_MODE  3
#define S_MODE  1
#define U_MODE  0

# pmpcfg : permissions, address matching and lock
#define PMP_R   0x01
#define PMP_W   0x02
#define PMP_X   0x04
#define TOR     0x08
#define NA4     0x10
#define NAPOT   0x18
#define LOCK    0x80

# A page table entry
#define V       0x01
#define R       0x02
#define W       0x04
#define X       0x08
#define U       0x10
#define G       0x20
#define A       0x40
#define D       0x80
#define AD      0xc0

#define ENTRIES 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15

    # A load or a store of machine mode, made as another mode. A fault skips it
    .macro  load mode, address=s1, insn=ld
    li      t0, MPP | MPRV
    csrc    mstatus, t0
    li      t0, MPRV | (\mode << 11)
    csrs    mstatus, t0
    \insn   t2, 0(\address)
    li      t0, MPRV
    csrc    mstatus, t0
    .endm

    .macro  store mode, address=s1, insn=sd
    load    \mode, \address, \insn
    .endm

    # Go to a mode, at an address. It comes back, to the instruction after, by an environment call
    # or a fault of the fetch
    .macro  enter mode, target
    la      s10, 1f
    li      t0, MPP
    csrc    mstatus, t0
    li      t0, \mode << 11
    csrs    mstatus, t0
    la      t0, \target
    csrw    mepc, t0
    mret
    .balign 4
1:
    .endm

    # The configuration of one PMP entry : eight entries to a CSR, in the even CSRs
    .macro  pmp_cfg n, cfg
    li      t0, 0xff << (((\n) & 7) * 8)
    csrc    0x3a0 + (((\n) >> 3) << 1), t0
    li      t0, (\cfg) << (((\n) & 7) * 8)
    csrs    0x3a0 + (((\n) >> 3) << 1), t0
    .endm

    # The address of a PMP entry, from a register
    .macro  pmp_addr n, reg
    csrw    0x3b0 + (\n), \reg
    .endm

    # Each way a PMP entry can decide an access. s1 is a word of the page at s2, which also holds
    # u_stub
    .macro  pmp_entry n
    srli    t0, s2, 2                           # NAPOT, the page
    ori     t0, t0, 0x1ff
    pmp_addr \n, t0
    pmp_cfg \n, NAPOT|PMP_R
    load    U_MODE                              # Read allowed
    store   U_MODE                              # Write refused
    enter   U_MODE, u_stub                      # Execute refused
    pmp_cfg \n, NAPOT|PMP_R|PMP_W
    store   U_MODE                              # Write allowed
    pmp_cfg \n, NAPOT|PMP_X
    load    U_MODE                              # Read refused
    enter   U_MODE, u_stub                      # Execute allowed
    ld      t2, 0(s1)                           # Machine mode : the entry is not locked

    .if     \n < 15                             # The entry after it matches too, and is ignored
    li      t0, -1
    pmp_addr (\n+1), t0
    pmp_cfg (\n+1), NAPOT|PMP_R|PMP_W|PMP_X
    load    U_MODE
    pmp_cfg (\n+1), 0
    .endif

    srli    t0, s1, 2                           # NA4, the word
    pmp_addr \n, t0
    pmp_cfg \n, NA4|PMP_R|PMP_W
    load    U_MODE, s1, lw                      # All of the region
    load    U_MODE, s1, ld                      # Half inside it : refused

    .if     \n > 0                              # TOR : from the address of the entry before, which is off
    srli    t0, s2, 2
    pmp_addr (\n-1), t0
    .endif
    li      t0, 4096
    add     t0, t0, s2
    srli    t0, t0, 2
    pmp_addr \n, t0
    pmp_cfg \n, TOR|PMP_R
    load    U_MODE
    pmp_cfg \n, 0
    .endm

    # Map the page at slot * 4K to the data page, with the flags given. s3 is the last level table
    # of the low addresses, s4 the data page
    .macro  map slot, flags
    srli    t0, s4, 2
    ori     t0, t0, (\flags)
    sd      t0, \slot * 8(s3)
    sfence.vma
    li      s1, \slot * 4096
    .endm

    # The entry of a page of the program, which is mapped to itself
    .macro  page symbol, flags
    la      t0, \symbol
    srli    t0, t0, 12
    slli    t2, t0, 10
    ori     t2, t2, (\flags)
    li      t1, 0x80000
    sub     t0, t0, t1
    slli    t0, t0, 3
    la      t1, l0_program
    add     t0, t0, t1
    sd      t2, 0(t0)
    sfence.vma
    .endm

    # Translate with a table
    .macro  translate mode, root
    la      t0, \root
    srli    t0, t0, 12
    li      t1, \mode << 60
    or      t0, t0, t1
    csrw    satp, t0
    .endm

    # Point an entry of a page table at the table of the next level
    .macro  pointer table, index, next, flags=V
    la      t0, \next
    srli    t0, t0, 2
    ori     t0, t0, \flags
    la      t1, \table
    sd      t0, \index * 8(t1)
    .endm

    .text
    .globl  main
main:
    mv      s11, ra
    la      s1, pmp_word
    la      s2, pmp_page
    la      s3, l0_low
    la      s4, data_page

    pointer root39, 0, l1_low                   # The low addresses
    pointer root39, 2, l1_program               # The program, mapped to itself
    pointer root39, 5, l1_low, V|A              # A pointer with A set, which is reserved
    pointer l1_low, 0, l0_low
    pointer l1_program, 0, l0_program
    pointer root48, 0, root39                   # Sv48 and Sv57 : the table of the scheme below
    pointer root57, 0, root48

    #-----------------------------------------------------------------------------------------
    # 1  Physical memory protection, entry by entry
    #-----------------------------------------------------------------------------------------
    .irp    n, ENTRIES
    pmp_entry \n
    .endr

    #-----------------------------------------------------------------------------------------
    # 2  The edges of a region, the sizes of a NAPOT region, supervisor mode
    #-----------------------------------------------------------------------------------------
    srli    t0, s2, 2                           # The page
    ori     t0, t0, 0x1ff
    pmp_addr 0, t0
    pmp_cfg 0, NAPOT|PMP_R|PMP_W
    load    U_MODE, s2                          # Its first bytes
    li      s5, 4096 - 8
    add     s5, s5, s2
    load    U_MODE, s5                          # Its last
    load    S_MODE                              # Supervisor mode
    store   S_MODE
    addi    s5, s2, -8
    ld      t2, 0(s5)                           # Machine mode, up to the region : no entry matches
    load    U_MODE, s5                          # User mode : refused
    li      s5, 4096
    add     s5, s5, s2
    ld      t2, 0(s5)                           # Machine mode, from the end of the region

    srli    t0, s1, 2                           # 8 bytes
    pmp_addr 0, t0
    load    U_MODE
    srli    t0, s2, 2                           # 64 bytes
    ori     t0, t0, 0x7
    pmp_addr 0, t0
    load    U_MODE, s2
    li      t0, 0x80000000 >> 2                 # 2M
    li      t1, 0x3ffff
    or      t0, t0, t1
    pmp_addr 0, t0
    load    U_MODE
    pmp_cfg 0, 0

    # From here every mode may access all of memory, by the last entry
    li      t0, -1
    pmp_addr 15, t0
    pmp_cfg 15, NAPOT|PMP_R|PMP_W|PMP_X
    load    U_MODE

    li      t0, MPRV | MPP                      # MPRV, with machine mode in MPP
    csrs    mstatus, t0
    ld      t2, 0(s1)
    csrc    mstatus, t0

    #-----------------------------------------------------------------------------------------
    # 3  Sv39
    #-----------------------------------------------------------------------------------------
    translate 8, root39

    # Each leaf, loaded and stored from supervisor mode
    map     1, V|R|AD
    load    S_MODE
    store   S_MODE                              # Page fault : not writable
    map     1, V|R|W|AD
    load    S_MODE
    store   S_MODE
    map     1, V|X|AD
    load    S_MODE                              # Page fault : execute only
    li      t0, MXR
    csrs    mstatus, t0
    load    S_MODE                              # ... which MXR makes readable
    map     1, V|R|X|AD
    load    S_MODE
    li      t0, MXR
    csrc    mstatus, t0
    load    S_MODE
    map     1, V|R|W|X|AD|G
    load    S_MODE
    store   S_MODE

    # A page of user mode
    map     1, V|R|W|U|AD
    load    U_MODE
    store   U_MODE
    load    S_MODE                              # Page fault : SUM is clear
    li      t0, SUM
    csrs    mstatus, t0
    load    S_MODE
    store   S_MODE
    csrc    mstatus, t0
    map     1, V|R|W|AD
    load    U_MODE                              # Page fault : a page of supervisor mode

    # Accessed and dirty
    map     1, V|R|W|D
    load    S_MODE                              # Page fault : not accessed
    map     1, V|R|W|A
    load    S_MODE
    store   S_MODE                              # Page fault : not dirty
    li      t0, 1 << 61                         # menvcfg.ADUE : the processor sets them
    csrs    menvcfg, t0
    map     1, V|R|W
    load    S_MODE
    store   S_MODE
    li      t0, 1 << 61
    csrc    menvcfg, t0

    # Entries which are not valid, at each level, and which are reserved
    map     1, 0
    load    S_MODE
    li      s1, 3 << 21
    load    S_MODE
    li      s1, 4 << 30
    load    S_MODE
    map     1, V|W|AD                       # Writable, not readable
    load    S_MODE
    map     1, V                                # A pointer, at the last level
    load    S_MODE
    li      s1, 5 << 30                         # A pointer with A set
    load    S_MODE
    li      s1, 1 << 39                         # Not a canonical address
    load    S_MODE

    # Superpages : 2M and 1G, one which is misaligned, and the upper half of the addresses. The 1G
    # pages are all of memory, so the data page is at its own offset
    li      s1, 1 << 21
    load    S_MODE
    li      s1, 2 << 21
    load    S_MODE                              # Page fault : misaligned
    li      s5, 1 << 30
    sub     s5, s4, s5                          # data_page - 0x80000000 + 0x40000000
    load    S_MODE, s5
    store   S_MODE, s5
    li      s5, -1 << 30
    add     s5, s5, s4
    li      t0, 0x80000000
    sub     s5, s5, t0
    load    S_MODE, s5

    # Physical memory protection of a translated access : of the page, then of the page table
    map     1, V|R|W|AD
    srli    t0, s4, 2
    ori     t0, t0, 0x1ff
    pmp_addr 0, t0
    pmp_cfg 0, NAPOT
    load    S_MODE                              # Access fault : the page
    srli    t0, s3, 2
    ori     t0, t0, 0x1ff
    pmp_addr 0, t0
    load    S_MODE                              # Access fault : the page table
    li      t0, 1 << 61                         # ... and the store which sets A and D in it, with
    csrs    menvcfg, t0                         # menvcfg.ADUE : the entry permits a read and not a write
    pmp_cfg 0, NAPOT|PMP_R
    map     1, V|R|W
    load    S_MODE                              # Access fault : A cannot be set
    map     1, V|R|W|A
    store   S_MODE                              # Access fault : D cannot be set
    li      t0, 1 << 61
    csrc    menvcfg, t0
    pmp_cfg 0, 0

    # Fetches. The program is mapped to itself, as pages of supervisor mode
    enter   S_MODE, u_stub
    enter   U_MODE, u_stub                      # Page fault : a page of supervisor mode
    page    pmp_page, V|R|X|U|AD
    enter   U_MODE, u_stub
    enter   S_MODE, u_stub                      # Page fault : supervisor mode does not execute a page of user mode
    page    pmp_page, V|R|W|AD
    enter   S_MODE, u_stub                      # Page fault : not executable
    page    pmp_page, V|X|AD
    enter   S_MODE, u_stub                      # Execute only
    page    pmp_page, V|R|W|X|D
    enter   S_MODE, u_stub                      # Page fault : not accessed
    page    pmp_page, V|R|W|X|AD

    enter   S_MODE, cross                       # An instruction across two pages
    page    cross_end, 0
    enter   S_MODE, cross                       # Page fault : the second page
    page    cross_end, V|R|W|X|AD

    #-----------------------------------------------------------------------------------------
    # 4  Sv48 and Sv57. Their first entry is the table of the scheme below, so the same addresses
    #    reach the same pages : a page of each size, the level which is theirs, and both halves
    #-----------------------------------------------------------------------------------------
    .irp    mode, 9, 10
    .if     \mode == 9
    translate 9, root48
    .else
    translate 10, root57
    .endif

    map     1, V|R|W|AD
    load    S_MODE                              # 4K
    store   S_MODE
    li      s1, 1 << 21
    load    S_MODE                              # 2M
    li      s5, 1 << 30
    sub     s5, s4, s5
    load    S_MODE, s5                          # 1G
    li      s5, 1 << 39
    add     s5, s5, s4
    load    S_MODE, s5                          # 512G : all of physical memory, from address 0
    li      s5, 2 << 39
    load    S_MODE, s5                          # Page fault : not valid
    .if     \mode == 9
    li      s5, -1 << 39
    add     s5, s5, s4
    load    S_MODE, s5                          # The upper half
    li      s5, 1 << 48
    load    S_MODE, s5                          # Not a canonical address
    .else
    li      s5, 1 << 48
    add     s5, s5, s4
    load    S_MODE, s5                          # 256T
    li      s5, 2 << 48
    load    S_MODE, s5                          # Page fault : not valid
    li      s5, -1 << 48
    add     s5, s5, s4
    load    S_MODE, s5                          # The upper half
    li      s5, 1 << 57
    load    S_MODE, s5                          # Not a canonical address
    .endif
    .endr

    csrw    satp, zero
    li      s1, 4096

    #-----------------------------------------------------------------------------------------
    # 5  Every entry locked, on a word of its own : it applies to machine mode, and cannot be
    #    undone. Nothing else is matched, so machine mode alone can access it
    #-----------------------------------------------------------------------------------------
    la      s5, lock_words
    .irp    n, ENTRIES
    srli    t0, s5, 2
    pmp_addr \n, t0
    pmp_cfg \n, LOCK|NA4|PMP_R
    lw      t2, 0(s5)                           # Machine mode : allowed
    sw      t2, 0(s5)                           # ... and refused
    load    U_MODE, s5, lw
    addi    s5, s5, 8
    .endr

    mv      ra, s11
    li      a0, 0
    ret

    #-----------------------------------------------------------------------------------------
    # Trap to machine mode
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t4, mcause
    csrr    t5, mepc
    addi    t0, t4, -8                          # Environment call from user (8) or supervisor (9) mode
    li      t1, 1
    bleu    t0, t1, 2f
    beq     t4, t1, 2f                          # Instruction access fault (1)
    li      t1, 12                              # Instruction page fault
    beq     t4, t1, 2f

    lhu     t0, 0(t5)                           # A load or store : skip it, two bytes or four
    andi    t0, t0, 3
    addi    t5, t5, 2
    li      t1, 3
    bne     t0, t1, 1f
    addi    t5, t5, 2
1:  csrw    mepc, t5
    mret

2:  li      t0, MPP                             # To machine mode, at s10
    csrs    mstatus, t0
    csrw    mepc, s10
    mret

    #-----------------------------------------------------------------------------------------
    # Pages of the program which are protected and mapped on their own
    #-----------------------------------------------------------------------------------------
    .section .text.pages, "ax", @progbits
    .balign 4096
pmp_page:
u_stub:
    ecall
    .balign 8
pmp_word:
    .dword  0x0123456789abcdef

    .balign 4096
cross_page:
    .rept   2047
    c.nop
    .endr
cross:
    .option push
    .option norvc
    addi    t3, t3, 1                           # Two bytes on each page
    .option pop
cross_end = cross + 2
    ecall
    .balign 4096

    #-----------------------------------------------------------------------------------------
    # Page tables. The pointers from one to the next are written by the test
    #-----------------------------------------------------------------------------------------
    .data
    .balign 4096
root39:                                         # 1G each
    .quad   0                                   # 0 : the low addresses
    .quad   (0x80000000 >> 2) | V | R | W | X | AD      # 1 : all of memory
    .quad   0                                   # 2 : the program, mapped to itself
    .quad   0
    .quad   0                                   # 4 : not valid
    .quad   0                                   # 5 : a pointer with A set, which is reserved
    .fill   505, 8, 0
    .quad   (0x80000000 >> 2) | V | R | W | X | AD      # 511 : all of memory, in the upper half

l1_low:                                         # 2M each
    .quad   0                                   # 0 : the pages the test maps
    .quad   (0x80200000 >> 2) | V | R | W | X | AD
    .quad   (0x80201000 >> 2) | V | R | W | X | AD      # Misaligned
    .fill   509, 8, 0

l0_low:                                         # 4K each : written by the test
    .fill   512, 8, 0

l1_program:
    .quad   0
    .fill   511, 8, 0

l0_program:                                     # The first 2M of memory, as pages of supervisor mode
    .set    n, 0
    .rept   512
    .quad   ((0x80000000 + n * 4096) >> 2) | V | R | W | X | AD
    .set    n, n + 1
    .endr

root48:                                         # 512G each
    .quad   0                                   # 0 : the table of Sv39
    .quad   V | R | W | X | AD                  # 1 : all of physical memory, from address 0
    .fill   509, 8, 0
    .quad   V | R | W | X | AD                  # 511 : the same, in the upper half

root57:                                         # 256T each
    .quad   0                                   # 0 : the table of Sv48
    .quad   V | R | W | X | AD
    .fill   509, 8, 0
    .quad   V | R | W | X | AD

data_page:
    .fill   512, 8, 0

lock_words:
    .fill   16, 8, 0
