"""
Supervisor-Level CSRs
=====================

The CSRs of supervisor mode : trap setup and handling, configuration and address translation.
How each was accessed, and the values of its fields.

Specification
-------------

- Privileged ISA, *Supervisor-Level ISA* : *Supervisor CSRs*
- Privileged ISA, *Control and Status Registers (CSRs)* : *CSR Listing* (the addresses)

Requires
--------

- S, which is not recorded in an elf file and is given with ``--extensions S``
- The commit log (spike -l --log-commits)

Coverage
--------

A covergroup for each CSR. The coverpoints which every CSR has (access, mode, write,
value_written, denied) are described in the plan of the CSR coverage; the rest are its fields. A CSR is sampled when a CSR
instruction accesses it, and when another instruction changes it.

sstatus, sie and sip are views of mstatus, mie and mip : the same bits, of which supervisor mode
sees some. They are covered as CSRs of their own, by the accesses made through their own
addresses. spike logs a write of sstatus or sip as one of mstatus or mip, so they have no write
coverpoint.

The cause of scause is covered as each trap is taken to supervisor mode - one which is delegated -
and not by the values read and written. The trap coverpoint of stvec is the same : whether stvec
was direct or vectored as each exception and interrupt was taken.

The sections below are generated from the definitions of the CSRs in this file.
"""

from avl_riscv_coverage import EXCEPTIONS, TOP, Csr, add_csr_coverage, bit, cause, csr_plan, enum, number, vector

S = "*Supervisor CSRs* : "
STATE = {0: "off", 1: "initial", 2: "clean", 3: "dirty"}

SSTATUS = [
    bit("SIE", 1, "Supervisor interrupt enable."),
    bit("SPIE", 5, "Supervisor interrupt enable before the trap to supervisor mode. Set by sret."),
    bit("UBE", 6, "User mode is big-endian : its loads and stores, not its instructions."),
    enum("SPP", 8, 8, {0: "U", 1: "S"}, "The mode a trap to supervisor mode was taken from, and which sret returns to. sret leaves it user mode."),
    enum("VS", 10, 9, STATE, "The state of the vector registers.", "V"),
    enum("FS", 14, 13, STATE, "The state of the floating point registers : off, or how much they have changed since they were last saved."),
    enum("XS", 16, 15, STATE, "The state of the user mode extensions : a summary of what they keep, read-only."),
    bit("SUM", 18, "Supervisor mode may access memory which user mode can."),
    bit("MXR", 19, "Make executable readable : a load from a page which can only be executed succeeds."),
    enum("UXL", 33, 32, {1: "32", 2: "64"}, "The width of user mode. RV64 only.", other="reserved"),
    bit("SD", TOP, "The floating point or vector state is dirty : a summary of FS, VS and XS, read-only."),
]

TVEC = [
    enum("MODE", 1, 0, {0: "direct", 1: "vectored"}, "Every trap goes to BASE, or an interrupt goes to BASE plus four times its cause."),
    number("BASE", TOP, 2, "The address of the trap handler."),
    vector("trap", "How each trap to supervisor mode was vectored : the mode as the trap was taken, and whether it was an exception or an "
           "interrupt. Only an interrupt goes to a vector."),
]

EPC = [enum("alignment", 1, 0, {0: "four_bytes", 2: ("two_bytes", "C")}, "The low bits of the address : that of an instruction aligned to four bytes "
            "or, with compressed instructions, to two. Bit 0 is always zero.")]

# The exceptions and interrupts which can be taken in supervisor mode : those which can be delegated
DELEGATED = [code for code in EXCEPTIONS if code != 11]

SATP = [
    enum("MODE", 63, 60, {0: "bare", 8: "sv39", 9: "sv48", 10: "sv57"}, "The address translation scheme : none, or the number of bits of a virtual "
         "address. A write of a scheme the processor does not have changes nothing.", "RV64"),
    number("ASID", 59, 44, "The address space. All ones is written to find how many bits of it the processor has : none, if it stays zero.", "RV64",
           ones=True),
    number("PPN", 43, 0, "The physical page of the root page table.", "RV64"),
    enum("MODE", 31, 31, {0: "bare", 1: "sv32"}, "The address translation scheme : none, or Sv32.", "RV32"),
    number("ASID", 30, 22, "The address space. All ones is written to find how many bits of it the processor has : none, if it stays zero.", "RV32",
           ones=True),
    number("PPN", 21, 0, "The physical page of the root page table.", "RV32"),
]

TAKEN = "The exception or interrupt of each trap taken to the level. Not the values read and written."

CSRS = [
    # Trap setup
    Csr("sstatus", 0x100, "The operating state of the hart as supervisor mode sees it : a view of mstatus.", S + "*Supervisor Status (sstatus) Register*",
        SSTATUS, requires="S", view="mstatus"),
    Csr("sie", 0x104, "The supervisor interrupt enables : a view of mie.", S + "*Supervisor Interrupt (sip and sie) Registers*", [
        bit("SSIE", 1, "Supervisor software interrupt enable."),
        bit("STIE", 5, "Supervisor timer interrupt enable."),
        bit("SEIE", 9, "Supervisor external interrupt enable."),
    ], requires="S", view="mie"),
    Csr("stvec", 0x105, "Where a trap to supervisor mode goes.", S + "*Supervisor Trap Vector Base Address (stvec) Register*", TVEC, requires="S"),
    Csr("scounteren", 0x106, "The counters which can be read in user mode.", S + "*Supervisor Counter-Enable (scounteren) Register*", [
        bit("CY", 0, "cycle can be read in user mode."),
        bit("TM", 1, "time can be read in user mode."),
        bit("IR", 2, "instret can be read in user mode."),
        number("HPM", 31, 3, "Which of hpmcounter3 to hpmcounter31 can be read in user mode."),
    ], requires="S"),

    # Configuration
    Csr("senvcfg", 0x10A, "The execution environment of user mode.", S + "*Supervisor Environment Configuration (senvcfg) Register*", [
        bit("FIOM", 0, "Fence of I/O implies memory : in user mode, a fence of device I/O also orders memory."),
        enum("CBIE", 5, 4, {0: "illegal", 1: "flush", 3: "invalidate"}, "What cbo.inval does in user mode : it is illegal, it flushes or it invalidates.",
             ("ZICBOM", "ZICBO")),
        bit("CBCFE", 6, "cbo.clean and cbo.flush can be executed in user mode.", ("ZICBOM", "ZICBO")),
        bit("CBZE", 7, "cbo.zero can be executed in user mode.", ("ZICBOZ", "ZICBO")),
    ], requires="S"),

    # Trap handling
    Csr("sscratch", 0x140, "A register for supervisor mode to use : usually a pointer to its context, swapped with a register on a trap.",
        S + "*Supervisor Scratch (sscratch) Register*", [number("value", TOP, 0, "The value held.")], any_value=True, requires="S"),
    Csr("sepc", 0x141, "The address of the instruction which trapped to supervisor mode, and which sret returns to.",
        S + "*Supervisor Exception Program Counter (sepc) Register*", EPC, requires="S"),
    Csr("scause", 0x142, "The cause of the last trap to supervisor mode.",
        S + "*Supervisor Cause (scause) Register*", [cause("cause", DELEGATED, (1, 2, 5, 6, 9, 10, 12), TAKEN)], requires="S"),
    Csr("stval", 0x143, "Information about the last trap to supervisor mode : the address of a memory access, the encoding of an illegal "
        "instruction, or zero.", S + "*Supervisor Trap Value (stval) Register*", [number("value", TOP, 0, "The trap value : zero when the trap gives none.")],
        requires="S"),
    Csr("sip", 0x144, "The supervisor interrupts pending : a view of mip.", S + "*Supervisor Interrupt (sip and sie) Registers*", [
        bit("SSIP", 1, "Supervisor software interrupt pending."),
        bit("STIP", 5, "Supervisor timer interrupt pending."),
        bit("SEIP", 9, "Supervisor external interrupt pending. Read-only."),
    ], requires="S", view="mip"),

    # Address translation
    Csr("satp", 0x180, "Address translation and protection : the scheme, the address space and the root page table.",
        S + "*Supervisor Address Translation and Protection (satp) Register*", SATP, requires="S",
        denied=("tvm", "In supervisor mode with mstatus.TVM set.")),

    # Extensions
    Csr("stimecmp", 0x14D, "The time at which the supervisor timer interrupt is made pending.", '*"Sstc" Extension for Supervisor-mode Timer Interrupts*',
        [number("time", TOP, 0, "The time.")], requires="SSTC", any_value=True,
        denied=("not_enabled", "Below machine mode with menvcfg.STCE or mcounteren.TM clear.")),
    Csr("stimecmph", 0x15D, "The upper 32 bits of stimecmp, in RV32.", '*"Sstc" Extension for Supervisor-mode Timer Interrupts*', requires="RV32+SSTC",
        any_value=True, denied=("not_enabled", "Below machine mode with menvcfg.STCE or mcounteren.TM clear.")),
    Csr("sstateen0", 0x10C, "The state which user mode can access : an access of state which is not enabled is illegal.",
        '*"Smstateen/Ssstateen" Extensions* : *State Enable 0 Registers*', [
            bit("C", 0, "Custom state."),
            bit("FCSR", 1, "fcsr, where floating point is in the integer registers (Zfinx)."),
            bit("JVT", 2, "jvt, of the table jumps of Zcmt."),
        ], requires=("SSSTATEEN", "SMSTATEEN"), denied=("not_enabled", "In supervisor mode with mstateen0.SE0 clear.")),
]

__doc__ += csr_plan("Supervisor", CSRS)

add_csr_coverage("Supervisor", CSRS)
