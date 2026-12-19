# The hypervisor extension : see the Makefile
#
# Every instruction is four bytes, so the machine mode trap handler can step over one which
# traps. The handler returns to the mode which trapped, except for an environment call, which
# is the way back to machine mode.

    .option norvc

    .equ    MPV,    1 << 39             # mstatus : virtualisation before the trap
    .equ    SPV,    1 << 7              # hstatus : virtualisation before the trap
    .equ    SPVP,   1 << 8              # hstatus : a hypervisor load or store is made as VS
    .equ    HU,     1 << 9              # hstatus : hypervisor loads and stores in U
    .equ    VT,     7 << 20             # hstatus : VTVM, VTW, VTSR
    .equ    SPP,    1 << 8              # sstatus
    .equ    VSSIP,  1 << 2
    .equ    SV39,   8 << 60
    .equ    CBO,    0xf0                # envcfg : CBZE, CBCFE, and CBIE to invalidate
    .equ    CBO_FLUSH, 0xd0             # envcfg : cbo.inval is executed as a flush

    # Pages a guest sees : 1G pages which map an address to itself. V R W X A D, and U
    .equ    PAGE,   0xcf
    .equ    USER,   0x10

    .data

    # A cache block, for the cache block instructions
    .balign 64
block:
    .fill   8, 8, -1

    .balign 16
buf:
    .dword  0x8899aabbccddeeff, 0x0011223344556677

    # First stage, of a guest in VS : 1G to 4G mapped. The first 1G is not
    .balign 4096
vs_root:
    .dword  0
    .dword  (0x40000 << 10) | PAGE, (0x80000 << 10) | PAGE, (0xc0000 << 10) | PAGE
    .fill   508, 8, 0

    # ... and of a guest in VU
    .balign 4096
vu_root:
    .dword  0
    .dword  (0x40000 << 10) | PAGE | USER, (0x80000 << 10) | PAGE | USER, (0xc0000 << 10) | PAGE | USER
    .fill   508, 8, 0

    # Second stage, of the hypervisor : 1G to 3G mapped. Sv39x4 has a root of four pages
    .balign 16384
g_root:
    .dword  0
    .dword  (0x40000 << 10) | PAGE | USER, (0x80000 << 10) | PAGE | USER
    .fill   2045, 8, 0

    .text

    # From machine mode, carry on in a mode : mpp is 3, 1 or 0 for M, S or U, mpv virtualisation
    .macro  goto mpp, mpv
    li      t0, 0x1800
    csrc    mstatus, t0
    li      t0, \mpp << 11
    csrs    mstatus, t0
    li      t0, MPV
    .if \mpv
    csrs    mstatus, t0
    .else
    csrc    mstatus, t0
    .endif
    la      t0, .Lgoto\@
    csrw    mepc, t0
    mret
.Lgoto\@:
    .endm

    # Call a routine in a mode, and come back to machine mode
    .macro  run routine, mpp, mpv
    goto    \mpp, \mpv
    jal     s2, \routine
    ecall
    .endm

    # sret from M or HS to a mode, and come back to machine mode
    .macro  sret_to spp, spv
    li      t0, SPP
    .if \spp
    csrs    sstatus, t0
    .else
    csrc    sstatus, t0
    .endif
    li      t0, SPV
    .if \spv
    csrs    hstatus, t0
    .else
    csrc    hstatus, t0
    .endif
    la      t0, .Lsret\@
    csrw    sepc, t0
    sret
.Lsret\@:
    ecall
    .endm

    # sret from VS, within the guest
    .macro  vsret spp
    goto    1, 1
    li      t0, SPP
    .if \spp
    csrs    sstatus, t0
    .else
    csrc    sstatus, t0
    .endif
    la      t0, .Lvsret\@
    csrw    sepc, t0
    sret
.Lvsret\@:
    ecall
    .endm

    # The first stage of translation of the guest
    .macro  guest root
    la      t0, \root
    srli    t0, t0, 12
    li      t1, SV39
    or      t0, t0, t1
    csrw    vsatp, t0
    .endm

    .globl  main
main:
    mv      s11, ra

    # Every mode may access all of memory
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    la      t0, s_handler
    csrw    stvec, t0
    la      t0, vs_handler
    csrw    vstvec, t0

    # ------------------------------------------------------------------
    # Each instruction in each mode. No translation
    # ------------------------------------------------------------------
    la      a0, buf
    jal     s2, sweep                   # M, accessed as VU
    li      t0, SPVP
    csrs    hstatus, t0
    jal     s2, sweep                   # M, accessed as VS
    run     sweep, 1, 0                 # HS, accessed as VS
    li      t0, SPVP
    csrc    hstatus, t0
    run     sweep, 1, 0                 # HS, accessed as VU
    run     sweep, 0, 0                 # U : illegal
    li      t0, HU
    csrs    hstatus, t0
    run     sweep, 0, 0                 # U, with hstatus.HU
    run     sweep, 1, 1                 # VS : virtual instructions
    run     sweep, 0, 1                 # VU

    # mret below machine mode, and sret and wfi in the user modes
    run     below, 1, 0
    run     below, 0, 0
    run     below, 1, 1
    run     below, 0, 1
    run     user, 0, 0
    run     user, 0, 1

    # ------------------------------------------------------------------
    # Misaligned : each offset in HS, and one in the guest
    # ------------------------------------------------------------------
    li      s3, 1
2:  la      a0, buf
    add     a0, a0, s3
    run     faults, 1, 0
    addi    s3, s3, 1
    li      t0, 8
    bne     s3, t0, 2b

    la      a0, buf + 1
    run     faults, 1, 1
    run     faults, 0, 1

    # An address with no memory
    li      a0, 0x70000000
    run     faults, 1, 0
    run     faults, 1, 1
    run     faults, 0, 1

    # ------------------------------------------------------------------
    # Both stages of translation : an address the guest has not mapped is a page fault, and one
    # the hypervisor has not is a guest page fault
    # ------------------------------------------------------------------
    la      t0, g_root
    srli    t0, t0, 12
    li      t1, SV39
    or      t0, t0, t1
    csrw    hgatp, t0

    guest   vs_root
    li      t0, SPVP
    csrs    hstatus, t0
    li      a0, 0x1000
    run     faults, 1, 0                # HS, as VS
    run     faults, 1, 1                # VS
    li      a0, 0xc0000000
    run     faults, 1, 0
    run     faults, 1, 1
    la      a0, buf
    run     faults, 1, 0                # Mapped by both
    run     faults, 1, 1

    guest   vu_root
    li      t0, SPVP
    csrc    hstatus, t0
    li      a0, 0x1000
    run     faults, 1, 0                # HS, as VU
    run     faults, 0, 1                # VU
    li      a0, 0xc0000000
    run     faults, 1, 0
    run     faults, 0, 1
    la      a0, buf
    run     faults, 0, 1

    csrw    vsatp, x0
    csrw    hgatp, x0

    # ------------------------------------------------------------------
    # Trap returns : mret to M (the rest were made above), sret from M, HS and VS
    # ------------------------------------------------------------------
    goto    3, 0

    sret_to 1, 0                        # M to HS
    sret_to 0, 0                        # M to U
    sret_to 1, 1                        # M to VS
    sret_to 0, 1                        # M to VU

    goto    1, 0
    sret_to 1, 0                        # HS to HS
    goto    1, 0
    sret_to 0, 0                        # HS to U
    goto    1, 0
    sret_to 1, 1                        # HS to VS
    goto    1, 0
    sret_to 0, 1                        # HS to VU

    vsret   1                           # VS to VS
    vsret   0                           # VS to VU

    # ------------------------------------------------------------------
    # What a hypervisor traps from VS : sret, wfi and sfence.vma
    # ------------------------------------------------------------------
    li      t0, VT
    csrs    hstatus, t0
    run     trapped, 1, 1
    li      t0, VT
    csrc    hstatus, t0

    # ------------------------------------------------------------------
    # wfi completes in M, HS and VS. An interrupt of the guest is pending, so it does not wait,
    # and is not taken : it is delegated to VS, which has not enabled it
    # ------------------------------------------------------------------
    li      t0, 2
    csrc    vsstatus, t0                # SIE of the guest, which its sret set
    li      t0, VSSIP
    csrs    hideleg, t0
    csrs    hie, t0
    csrs    hvip, t0
    wfi
    goto    1, 0
    wfi
    ecall
    goto    1, 1
    wfi
    ecall
    li      t0, VSSIP
    csrc    hvip, t0
    csrc    hie, t0
    csrc    hideleg, t0

    # ------------------------------------------------------------------
    # Environment calls : handled in M (all those above), in HS, and in VS
    # ------------------------------------------------------------------
    ecall                               # From M

    li      t0, (1 << 8) | (1 << 10)
    csrw    medeleg, t0
    goto    0, 0
    ecall                               # U, to HS
    goto    0, 1
    ecall                               # VU, to HS
    goto    1, 1
    ecall                               # VS, to HS

    li      t0, 1 << 8
    csrw    medeleg, t0
    csrw    hedeleg, t0
    goto    0, 1
    ecall                               # VU, to VS

    # VU, to VS, whose handler PMP refuses to fetch : pmp0 lets vs_unfetched be read and written,
    # not executed, and pmp1 permits the rest. The fetch traps to M before any instruction of the
    # handler, so the next instruction traced holds both traps : the call was taken to VS
    la      t0, vs_unfetched
    csrw    vstvec, t0
    srli    t0, t0, 2
    ori     t0, t0, 0x1ff
    csrw    pmpaddr0, t0
    li      t0, -1
    csrw    pmpaddr1, t0
    li      t0, 0x1f1b
    csrw    pmpcfg0, t0
    goto    0, 1
    ecall
    # Not reached : machine mode resumes in vs_unfetched, which comes back here
unfetched_back:
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0
    la      t0, vs_handler
    csrw    vstvec, t0

    csrw    medeleg, x0
    csrw    hedeleg, x0

    # ------------------------------------------------------------------
    # The cache block instructions in a guest : enabled by menvcfg, by henvcfg and, for VU, by
    # senvcfg. One which the hypervisor or the guest has not enabled is a virtual instruction
    # ------------------------------------------------------------------
    la      a0, block
    li      t0, CBO
    csrw    menvcfg, t0
    csrw    henvcfg, x0
    run     cache, 1, 1                 # VS : not enabled by henvcfg
    li      t0, CBO_FLUSH
    csrw    henvcfg, t0
    run     cache, 1, 1                 # VS : cbo.inval is a flush
    li      t0, CBO
    csrw    henvcfg, t0
    csrw    senvcfg, x0
    run     cache, 1, 1                 # VS : enabled
    run     cache, 0, 1                 # VU : not enabled by senvcfg
    li      t0, CBO_FLUSH
    csrw    senvcfg, t0
    run     cache, 0, 1                 # VU : cbo.inval is a flush
    li      t0, CBO
    csrw    senvcfg, t0
    run     cache, 0, 1                 # VU : enabled
    csrw    menvcfg, x0
    run     cache, 1, 1                 # VS : not enabled by menvcfg, which is an illegal instruction

    li      a0, 0
    mv      ra, s11
    ret

    # ------------------------------------------------------------------
    # Routines, called in each mode with jal s2. a0 is an address
    # ------------------------------------------------------------------

    .macro  accesses
    .irp    op, hlv.b, hlv.bu, hlv.h, hlv.hu, hlvx.hu, hlv.w, hlvx.wu, hlv.wu, hlv.d
    \op     a1, (a0)
    .endr
    .irp    op, hsv.b, hsv.h, hsv.w, hsv.d
    \op     a1, (a0)
    .endr
    .endm

    # Every hypervisor instruction, the fence, an instruction illegal below M and a breakpoint
sweep:
    accesses
    .irp    op, hfence.vvma, hfence.gvma
    \op     x0, x0
    \op     a0, x0
    \op     x0, a1
    \op     a0, a1
    .endr
    sfence.vma
    csrr    t1, mstatus
    csrr    t1, hstatus                 # A virtual instruction in a guest
    csrr    t1, vsstatus
    csrr    t1, hgatp
    ebreak
    jr      s2

    # Hypervisor loads and stores, and those of the mode itself
faults:
    accesses
    ld      a1, 0(a0)
    sd      a1, 0(a0)
    jr      s2

below:
    mret
    jr      s2

user:
    sret
    wfi
    jr      s2

trapped:
    sret
    wfi
    sfence.vma
    jr      s2

cache:
    cbo.clean (a0)
    cbo.flush (a0)
    cbo.inval (a0)
    cbo.zero (a0)
    jr      s2

    # ------------------------------------------------------------------
    # Trap handlers
    # ------------------------------------------------------------------

    # Machine mode : step over the instruction. An environment call returns in machine mode, as does
    # a fetch PMP refused (that of vs_unfetched)
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t6, mepc
    addi    t6, t6, 4
    csrw    mepc, t6
    csrr    t5, mcause
    li      t6, 1
    beq     t5, t6, 2f
    andi    t5, t5, -4
    li      t6, 8
    bne     t5, t6, 1f
2:  li      t5, 0x1800
    csrs    mstatus, t5
    li      t5, MPV
    csrc    mstatus, t5
1:  mret

    # HS : an environment call delegated to it. Back to machine mode, after the call
    .balign 4
s_handler:
    nop
    ecall
    csrr    t6, sepc
    addi    t6, t6, 4
    jr      t6

    # VS : an environment call delegated to it again
    .balign 4
vs_handler:
    nop
    ecall
    csrr    t6, vsepc
    addi    t6, t6, 4
    jr      t6

    # A handler of VS on a page of its own, which PMP does not let be executed below M. Machine mode
    # resumes after its first instruction, and goes back to the test
    .balign 4096
vs_unfetched:
    nop
    j       unfetched_back
    .balign 4096
