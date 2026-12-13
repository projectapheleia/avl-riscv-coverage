# Cache block coverage : a directed test of Zicbom and Zicboz
#
#   main          (M)    Each instruction on the first, a middle and the last byte of a block, and
#                        where there is no memory. Then, for each setting of the enables, the
#                        instructions from supervisor mode and from user mode. Last, from user
#                        mode with Sv39, on a page which is not mapped
#   operations    (S, U) Each instruction on the block at s9, then an ecall back to machine mode
#   trap_handler  (M)    An ecall returns to main in machine mode. Any other trap - an instruction
#                        which its mode is not enabled for - skips the instruction
#
# Instructions which trap are part of the test : their exception bins are what is being covered.

# The enables of menvcfg and senvcfg : CBIE (two bits), CBCFE and CBZE
    .equ    CBIE_FLUSH, 0x10        # cbo.inval is executed as a flush
    .equ    CBIE_INVAL, 0x30
    .equ    CBCFE,      0x40
    .equ    CBZE,       0x80
    .equ    ALL,        CBIE_INVAL | CBCFE | CBZE

    .data
    .balign 64
block:
    .fill   64, 1, 0x55
    .fill   64, 1, 0x55

# The root page table of Sv39. Only the gigapage of the program is mapped, at its own address
    .balign 4096
root:
    .fill   512, 8, 0

# Execute the operations in a mode (MPP : 0 user, 1 supervisor), with enables in menvcfg and senvcfg
    .macro  from mpp, menvcfg, senvcfg
    li      t0, \menvcfg
    csrw    menvcfg, t0
    li      t0, \senvcfg
    csrw    senvcfg, t0
    li      t0, 0x1800
    csrc    mstatus, t0
    li      t0, \mpp << 11
    csrs    mstatus, t0
    la      t0, operations
    csrw    mepc, t0
    la      s10, 1f
    mret
1:
    .endm

    .option norvc
    .text
    .globl  main
main:
    # One PMP region, all of memory : read, write and execute
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    #-----------------------------------------------------------------------------------------
    # Machine mode : always enabled. The address is of any byte of the block
    #-----------------------------------------------------------------------------------------
    la      a1, block
    .irp    offset, 0, 30, 63
    addi    a2, a1, \offset
    sd      a2, 0(a1)               # Something for cbo.zero to clear
    cbo.zero (a2)
    cbo.zero (a2)                   # Already zero
    cbo.clean (a2)
    cbo.flush (a2)
    cbo.inval (a2)
    .endr

    # No memory. The fault is a store fault, whatever the operation
    li      a2, 0x40000000
    cbo.zero (a2)
    cbo.clean (a2)
    cbo.flush (a2)
    cbo.inval (a2)

    #-----------------------------------------------------------------------------------------
    # Supervisor and user mode, with each setting of the enables
    #-----------------------------------------------------------------------------------------
    la      s9, block + 64
    from    1, ALL, 0                                   # S : enabled. senvcfg is not for supervisor mode
    from    0, ALL, ALL                                 # U : enabled
    from    0, ALL, 0                                   # U : disabled by senvcfg
    from    1, 0, ALL                                   # S : disabled by menvcfg
    from    0, 0, ALL                                   # U : disabled by menvcfg
    from    1, CBIE_FLUSH | CBCFE | CBZE, ALL           # S : cbo.inval is a flush
    from    0, CBIE_FLUSH | CBCFE | CBZE, ALL           # U : cbo.inval is a flush
    from    0, ALL, CBIE_FLUSH | CBCFE | CBZE           # U : cbo.inval is a flush, by senvcfg
    from    1, CBCFE, ALL                               # S : only clean and flush
    from    0, ALL, CBZE                                # U : only zero

    #-----------------------------------------------------------------------------------------
    # User mode with Sv39 : a block on a page which is not mapped. The fault is a store page fault
    #-----------------------------------------------------------------------------------------
    la      t0, root
    li      t1, (0x80000 << 10) | 0xdf                  # Valid, readable, writable, executable, user, accessed and dirty
    sd      t1, 16(t0)
    srli    t0, t0, 12
    li      t1, 8 << 60
    or      t0, t0, t1
    csrw    satp, t0
    li      s9, 0x1000
    from    0, ALL, ALL
    csrw    satp, x0

    li      a0, 0
    ret

    #-----------------------------------------------------------------------------------------
    # Each instruction, in the mode it was entered in
    #-----------------------------------------------------------------------------------------
operations:
    mv      a1, s9
    sd      a1, 0(a1)
    cbo.zero (a1)
    cbo.clean (a1)
    cbo.flush (a1)
    cbo.inval (a1)
    ecall

    #-----------------------------------------------------------------------------------------
    # An ecall returns to main, in machine mode. Any other trap skips the instruction
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t5, mcause
    addi    t5, t5, -8
    li      t6, 2
    bltu    t5, t6, 1f              # Environment call from U-mode (8) or S-mode (9)

    csrr    t5, mepc
    addi    t5, t5, 4
    csrw    mepc, t5
    mret

1:  csrw    mepc, s10
    li      t5, 0x1800
    csrs    mstatus, t5
    mret
