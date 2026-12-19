# CSRs : a directed test of the CSR coverage plan
#
#   main          (M)  sweep the CSRs of every level, write the fields a sweep cannot reach, take
#                      three interrupts and each exception, then go to user and to supervisor mode
#   s_code        (S)  sweep the supervisor and unprivileged CSRs, take an interrupt, then go to
#                      user mode
#   u_code        (U)  the unprivileged CSRs, three exceptions delegated to supervisor mode, then
#                      an environment call which returns to machine mode
#   m_vectors, s_vectors   the vectors of mtvec and stvec, when they are vectored : all go to the
#                      one handler
#   trap_handler  (M)  read the cause, address and value of the trap, and skip the instruction. An
#                      interrupt is not skipped : every interrupt is disabled
#   s_trap        (S)  the same, for a trap delegated to supervisor mode
#
# A sweep reads a CSR, writes it with all ones and with zero, sets and clears every bit, and puts
# back what it held. That gives every field which can be written both of its values, and shows
# which bits a write does not change.

# The hardware performance monitoring counters
#define NUMBERED 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31

    .macro  sweep csr
    csrr    s6, \csr                            # Read
    li      t1, -1
    csrrw   t2, \csr, t1                        # Write all ones, reading what it held
    csrrc   t2, \csr, t1                        # Clear every bit, reading what all ones became
    csrrs   t2, \csr, t1                        # Set every bit
    csrrwi  t2, \csr, 0                         # Write zero
    csrrsi  t2, \csr, 1                         # Set and clear bit 0
    csrrci  t2, \csr, 1
    csrw    \csr, s6                            # Put back
    .endm

    # Take the interrupts of a mask in machine mode, where one is pending. The handler clears mie
    .macro  m_interrupt mask
    li      t0, \mask
    csrs    mie, t0
    csrsi   mstatus, 8                          # mstatus.MIE : the interrupt is taken after this
    csrci   mstatus, 8
    .endm

    .data
    .balign 8
scratch:
    .dword  0
doubles:
    .double 1.0, 3.0, 0.0
    .double 1.7976931348623157e308              # The largest : its square overflows
    .double 2.2250738585072014e-308             # The smallest normal : its square underflows

    .text
    .globl  main
main:
    mv      s11, ra
    la      s0, scratch

    # One PMP region, all of memory : read, write and execute, for the modes below
    li      t0, -1
    csrw    pmpaddr0, t0
    li      t0, 0x1f
    csrw    pmpcfg0, t0

    #-----------------------------------------------------------------------------------------
    # Unprivileged : the floating point CSRs, and the flags each instruction raises
    #-----------------------------------------------------------------------------------------
    sweep   fflags
    sweep   frm
    sweep   fcsr

    .irp    mode, 0, 1, 2, 3, 4, 5              # Each rounding mode, and one which is reserved
    csrwi   frm, \mode
    .endr
    csrwi   frm, 0

    la      t0, doubles
    fld     fa0, 0(t0)                          # 1.0
    fld     fa1, 8(t0)                          # 3.0
    fld     fa2, 16(t0)                         # 0.0
    fld     fa3, 24(t0)
    fld     fa4, 32(t0)
    csrwi   fflags, 0
    fdiv.d  fa5, fa0, fa1                       # Inexact
    csrwi   fflags, 0
    fdiv.d  fa5, fa0, fa2                       # Divide by zero
    csrwi   fflags, 0
    fdiv.d  fa5, fa2, fa2                       # Invalid
    csrwi   fflags, 0
    fmul.d  fa5, fa3, fa3                       # Overflow
    csrwi   fflags, 0
    fmul.d  fa5, fa4, fa4                       # Underflow
    csrr    t2, fcsr
    csrwi   fflags, 0

    # The counters
    .irp    csr, cycle, time, instret
    csrr    t2, \csr
    .endr
    .irp    n, NUMBERED
    csrr    t2, hpmcounter\n
    .endr

    #-----------------------------------------------------------------------------------------
    # Machine : identification, which can only be read
    #-----------------------------------------------------------------------------------------
    .irp    csr, misa, mvendorid, marchid, mimpid, mhartid, mconfigptr
    csrr    t2, \csr
    .endr

    #-----------------------------------------------------------------------------------------
    # Machine : every CSR which can be written. No interrupt is taken : mstatus.MIE is only set
    # while mie is zero, and an interrupt is only made pending or enabled while it is clear
    #-----------------------------------------------------------------------------------------
    .irp    csr, misa, mstatus, medeleg, mideleg, mie, mip, mtvec, mcounteren, mscratch, mepc, mcause, mtval, menvcfg, mcountinhibit
    sweep   \csr
    .endr
    .irp    csr, mcycle, minstret, mhpmcounter3, mhpmevent3
    sweep   \csr
    .endr

    # csrrs and csrrc read the CSR even with rd of x0, which discards the value; with rs1 of x0 they
    # do not write it. csrrw with rd of x0 (the csrw of a sweep) does not read it
    csrrs   zero, mscratch, zero
    csrrc   zero, mscratch, zero
    .irp    n, NUMBERED
    csrr    t2, mhpmcounter\n
    csrr    t2, mhpmevent\n
    .endr

    # The state of the floating point registers : a sweep gives off and dirty
    li      t0, 0x6000
    csrc    mstatus, t0
    li      t0, 0x2000                          # Initial
    csrs    mstatus, t0
    li      t0, 0x6000
    csrs    mstatus, t0                         # Dirty
    li      t0, 0x2000
    csrc    mstatus, t0                         # Clean
    csrs    mstatus, t0

    # The addresses of the entries which are off, then the configuration : an entry of each kind,
    # the second locked. The first entry matches everything, so the others change nothing
    .irp    n, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
    sweep   pmpaddr\n
    .endr
    # Every entry, as each kind of region with each permission. An entry which is not locked does
    # not apply to machine mode. Then all ones : every entry is locked, the first still all of memory
    .irp    csr, pmpcfg0, pmpcfg2
    li      t0, 0x0808080808080808              # Top of range
    csrw    \csr, t0
    li      t0, 0x1111111111111111              # Four bytes, read
    csrw    \csr, t0
    li      t0, 0x1f1f1f1f1f1f1f1f              # Power of two, read, write and execute
    csrw    \csr, t0
    csrr    t2, \csr
    csrw    \csr, zero
    .endr
    li      t0, 0x1f
    csrw    pmpcfg0, t0
    li      t0, -1
    csrrs   t2, pmpcfg2, t0
    csrrs   t2, pmpcfg0, t0
    csrrc   t2, pmpcfg0, t0                     # Locked : nothing is cleared
    csrr    t2, pmpcfg2

    #-----------------------------------------------------------------------------------------
    # Interrupts, to machine mode : none is delegated. The supervisor software interrupt is made
    # pending in mip, the machine software and timer interrupts by the CLINT of spike
    #-----------------------------------------------------------------------------------------
    li      s1, 0x2000000                       # msip
    li      s2, 0x2004000                       # mtimecmp
    li      t0, -1
    sd      t0, 0(s2)                           # The time is never reached : no timer interrupt
    csrr    t2, mip

    csrsi   mip, 2
    m_interrupt 0x2                             # Supervisor software
    csrci   mip, 2

    li      t0, 1
    sw      t0, 0(s1)
    csrr    t2, mip
    m_interrupt 0x8                             # Machine software
    sw      zero, 0(s1)

    sd      zero, 0(s2)                         # The time has been reached
    csrr    t2, mip
    m_interrupt 0x80                            # Machine timer
    li      t0, -1
    sd      t0, 0(s2)

    # The same interrupt, and an exception, with mtvec vectored
    csrr    s3, mtvec
    la      t0, m_vectors + 1
    csrw    mtvec, t0
    csrsi   mip, 2
    m_interrupt 0x2
    csrci   mip, 2
    ecall
    csrw    mtvec, s3

    #-----------------------------------------------------------------------------------------
    # Supervisor CSRs, from machine mode. Each address translation scheme : it is not used in
    # machine mode. The supervisor interrupts are delegated, or sie and sip have no bit which can
    # be written : one delegated is never taken in machine mode
    #-----------------------------------------------------------------------------------------
    li      t0, 0x222
    csrw    mideleg, t0
    .irp    csr, sstatus, sie, sip, stvec, scounteren, senvcfg, sscratch, sepc, scause, stval, satp
    sweep   \csr
    .endr

    .irp    mode, 8, 9, 10                      # Sv39, Sv48, Sv57
    li      t0, \mode
    slli    t0, t0, 60
    csrw    satp, t0
    .endr
    li      t0, 0xffff
    slli    t0, t0, 44                          # Every bit of the address space, with no translation
    csrw    satp, t0
    csrr    t2, satp
    li      t0, 1
    slli    t0, t0, 44                          # ... and one
    csrw    satp, t0
    csrw    satp, zero

    #-----------------------------------------------------------------------------------------
    # Each exception which machine mode can raise for itself. The handler reads mcause, mepc and
    # mtval, and skips the instruction
    #-----------------------------------------------------------------------------------------
    li      t3, 0x40000000                      # An address with no memory
    .4byte  0xffffffff                          # Illegal instruction
    ecall                                       # Environment call from machine mode
    lw      t2, 1(s0)                           # Load address misaligned
    lw      t2, 0(t3)                           # Load access fault
    sw      t2, 1(s0)                           # Store address misaligned
    sw      t2, 0(t3)                           # Store access fault
    jalr    t3                                  # Instruction access fault : the handler returns here

    # Accesses which are illegal : a write of a read-only CSR, and the floating point CSRs with
    # the floating point state off
    .irp    csr, mvendorid, marchid, mimpid, mhartid, mconfigptr, cycle, time, instret, hpmcounter3
    csrw    \csr, t3
    .endr
    li      s3, 0x6000
    csrc    mstatus, s3
    csrr    t2, fflags
    csrr    t2, frm
    csrr    t2, fcsr
    csrs    mstatus, s3

    # A breakpoint at an address which is not a multiple of four : mepc has bit 1 set
    .option push
    .option rvc
    .balign 4
    c.nop
    c.ebreak
    .option pop

    #-----------------------------------------------------------------------------------------
    # To user mode, for an environment call which is not delegated : it returns to machine mode
    #-----------------------------------------------------------------------------------------
    la      s10, 1f
    li      t0, 0x1800
    csrc    mstatus, t0                         # mstatus.MPP = user
    la      t0, u_call
    csrw    mepc, t0
    mret
1:

    #-----------------------------------------------------------------------------------------
    # To supervisor mode. Breakpoints, illegal instructions and environment calls from user mode
    # are delegated. The counters cannot be read below machine mode and satp is trapped, until
    # supervisor mode asks otherwise
    #-----------------------------------------------------------------------------------------
    la      s10, done                           # Where the last environment call returns to
    li      t0, 0x10c
    csrw    medeleg, t0
    csrw    mcounteren, zero
    li      t0, 0x100000                        # mstatus.TVM
    csrs    mstatus, t0

    li      t0, 0x1800
    csrc    mstatus, t0
    li      t0, 0x0800                          # mstatus.MPP = supervisor
    csrs    mstatus, t0
    la      t0, s_code
    csrw    mepc, t0
    mret

done:
    csrr    t2, mstatus                         # MPP is machine : the handler set it to return here
    csrw    medeleg, zero
    mv      ra, s11
    li      a0, 0
    ret

    #-----------------------------------------------------------------------------------------
    # Supervisor mode
    #-----------------------------------------------------------------------------------------
s_code:
    la      t0, s_trap
    csrw    stvec, t0

    # Accesses which are illegal, each skipped by the handler : a machine CSR, satp while it is
    # trapped, and the counters while they are not enabled. Then machine mode is asked to allow them
    .irp    csr, misa, mvendorid, marchid, mimpid, mhartid, mconfigptr, mstatus, medeleg, mideleg, mie, mtvec, mcounteren, mscratch, mepc
    csrr    t2, \csr
    .endr
    .irp    csr, mcause, mtval, mip, menvcfg, pmpcfg0, pmpaddr0, mcycle, minstret, mhpmcounter3, mhpmevent3, mcountinhibit
    csrr    t2, \csr
    .endr
    csrr    t2, satp
    .irp    csr, cycle, time, instret, hpmcounter3
    csrr    t2, \csr
    .endr
    li      a7, 2
    ecall
    li      a7, 0

    .irp    csr, sstatus, sie, sip, scounteren, senvcfg, sscratch, sepc, scause, stval
    sweep   \csr
    .endr
    li      t0, 0x6000                          # The state of the floating point registers
    csrc    sstatus, t0
    li      t0, 0x2000                          # Initial
    csrs    sstatus, t0
    li      t0, 0x4000                          # Clean
    csrw    sstatus, t0
    li      t0, 0x6000
    csrs    sstatus, t0                         # Dirty

    csrr    t2, stvec
    csrr    t2, satp
    csrw    satp, zero

    sweep   fflags
    sweep   frm
    sweep   fcsr
    .irp    csr, cycle, time, instret, hpmcounter3, hpmcounter31
    csrr    t2, \csr
    .endr

    li      t0, -1
    csrw    scounteren, t0

    # The supervisor software interrupt, which is delegated. The handler clears sie. Then again,
    # and an exception, with stvec vectored
    csrsi   sip, 2
    csrr    t2, sip
    csrsi   sie, 2
    csrsi   sstatus, 2                          # sstatus.SIE : the interrupt is taken after this
    csrci   sstatus, 2

    la      t0, s_vectors + 1
    csrw    stvec, t0
    csrsi   sie, 2
    csrsi   sstatus, 2
    csrci   sstatus, 2
    csrci   sip, 2
    csrr    t2, mstatus                         # Illegal
    la      t0, s_trap
    csrw    stvec, t0

    # To user mode : sstatus.SPP = user
    li      t0, 0x100
    csrc    sstatus, t0
    la      t0, u_code
    csrw    sepc, t0
    sret

    #-----------------------------------------------------------------------------------------
    # User mode
    #-----------------------------------------------------------------------------------------
u_code:
    sweep   fflags
    sweep   frm
    sweep   fcsr
    .irp    csr, cycle, time, instret, hpmcounter3, hpmcounter31
    csrr    t2, \csr
    .endr

    ebreak                                      # Breakpoint, to supervisor mode
    csrr    t2, mstatus                         # Illegal in user mode, to supervisor mode
    .irp    csr, sstatus, sie, sip, stvec, scounteren, senvcfg, sscratch, sepc, scause, stval, satp
    csrr    t2, \csr
    .endr
    li      a7, 0
    ecall                                       # Environment call from user mode, to supervisor mode
u_call:
    li      a7, 1
    ecall                                       # ... which with a7 = 1 calls machine mode, which returns to s10
1:  j       1b

    #-----------------------------------------------------------------------------------------
    # Trap to machine mode. Replaces the handler of crt0.S
    #-----------------------------------------------------------------------------------------
    .globl  trap_handler
    .balign 4
trap_handler:
    csrr    t4, mcause
    csrr    t5, mepc
    csrr    t6, mtval
    bltz    t4, 4f                              # An interrupt

    li      t0, 1                               # Instruction access fault : return to the caller
    beq     t4, t0, 3f

    addi    t0, t4, -8                          # Environment call from user (8) or supervisor (9) mode
    li      t1, 1
    bgtu    t0, t1, 1f
    beq     a7, t1, 5f
    li      t1, 2
    bne     a7, t1, 1f
    li      t0, 0x100000                        # ... with a7 = 2 : satp is not trapped, the counters are enabled
    csrc    mstatus, t0
    li      t0, -1
    csrw    mcounteren, t0

1:  lhu     t0, 0(t5)                           # Skip the instruction : two bytes, or four
    andi    t0, t0, 3
    addi    t5, t5, 2
    li      t1, 3
    bne     t0, t1, 2f
    addi    t5, t5, 2
2:  csrw    mepc, t5
    mret

3:  csrw    mepc, ra
    mret

4:  csrw    mie, zero
    mret

5:  li      t0, 0x1800                          # ... with a7 = 1 : to machine mode, at s10
    csrs    mstatus, t0
    csrw    mepc, s10
    mret

    # The vectors of mtvec and stvec : exceptions to the first, an interrupt to that of its cause
    .option push
    .option norvc
    .balign 4
m_vectors:
    .rept   12
    j       trap_handler
    .endr
    .balign 4
s_vectors:
    .rept   12
    j       s_trap
    .endr
    .option pop

    #-----------------------------------------------------------------------------------------
    # Trap to supervisor mode
    #-----------------------------------------------------------------------------------------
    .balign 4
s_trap:
    csrr    t4, scause
    csrr    t5, sepc
    csrr    t6, stval
    bltz    t4, 3f                              # An interrupt

    li      t0, 8                               # Environment call from user mode, with a7 = 1
    bne     t4, t0, 1f
    li      t1, 1
    bne     a7, t1, 1f
    ecall                                       # Environment call from supervisor mode : does not return

1:  lhu     t0, 0(t5)
    andi    t0, t0, 3
    addi    t5, t5, 2
    li      t1, 3
    bne     t0, t1, 2f
    addi    t5, t5, 2
2:  csrw    sepc, t5
    sret

3:  csrw    sie, zero
    sret
