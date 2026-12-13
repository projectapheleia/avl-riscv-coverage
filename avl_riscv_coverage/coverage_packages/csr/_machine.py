"""
Machine-Level CSRs
==================

The CSRs of machine mode : identification, trap setup and handling, configuration, memory
protection and the counters. How each was accessed, and the values of its fields.

Specification
-------------

- Privileged ISA, *Machine-Level ISA* : *Machine-Level CSRs*, *Physical Memory Protection*
- Privileged ISA, *Control and Status Registers (CSRs)* : *CSR Listing* (the addresses), *CSR
  Field Specifications* (WPRI, WLRL and WARL fields)

Requires
--------

- Zicsr. A CSR or field of an extension needs the extension : the delegation CSRs and the
  supervisor fields of mstatus S, mcounteren and menvcfg U. S and U are not recorded in an elf
  file, and are given with ``--extensions``
- The commit log (spike -l --log-commits)

Coverage
--------

A covergroup for each CSR. The coverpoints which every CSR has (access, mode, write,
value_written, denied) are described in the plan of the CSR coverage; the rest are its fields. A CSR is sampled when a CSR
instruction accesses it, and when another instruction changes it : mstatus by a trap return, and
by a floating point instruction which makes the floating point state dirty.

A trap changes mstatus, mepc, mcause and mtval, but is not an instruction : what it wrote to
mstatus, mepc and mtval is covered when the handler reads it. The cause is different : it is
covered as each trap is taken to machine mode, and not by the values read and written, so that a
test which writes a cause to mcause has not covered it. The trap coverpoint of mtvec is the same :
whether mtvec was direct or vectored as each exception and interrupt was taken.

The configuration of physical memory protection is covered for each entry : the accesses of the
pmpcfg CSRs are ``CSR/Machine/pmpcfg/registers``, and each entry is a covergroup of its fields.
16 entries are covered, or the number given by the environment variable AVL_RISCV_PMP_ENTRIES
(up to 64) : the number a processor has is not something an elf file records.

The upper halves of the 64 bit CSRs (mstatush, menvcfgh, mcycleh ...) are CSRs of RV32 alone.

The sections below are generated from the definitions of the CSRs in this file.
"""

from avl_riscv_coverage import EXCEPTIONS, INTERRUPTS, TOP, Csr, add_csr_coverage, bit, cause, csr_plan, enum, number, pmp_count, vector, xlen

M = "*Machine-Level CSRs* : "
STATE = {0: "off", 1: "initial", 2: "clean", 3: "dirty"}
XL = {1: "32", 2: "64"}
HIGH = "The upper 32 bits of {}, in RV32."

MSTATUS = [
    bit("SIE", 1, "Supervisor interrupt enable.", "S"),
    bit("MIE", 3, "Machine interrupt enable."),
    bit("SPIE", 5, "Supervisor interrupt enable before the trap to supervisor mode.", "S"),
    bit("UBE", 6, "User mode is big-endian : its loads and stores, not its instructions.", "U"),
    bit("MPIE", 7, "Machine interrupt enable before the trap to machine mode. Set by mret."),
    enum("SPP", 8, 8, {0: "U", 1: "S"}, "The mode a trap to supervisor mode was taken from.", "S"),
    enum("VS", 10, 9, STATE, "The state of the vector registers : off, or how much they have changed since they were last saved.", "V"),
    enum("MPP", 12, 11, {0: ("U", "U"), 1: ("S", "S"), 3: "M"}, "The mode a trap to machine mode was taken from, and which mret returns to. mret "
         "leaves it the least privileged mode."),
    enum("FS", 14, 13, STATE, "The state of the floating point registers : off, or how much they have changed since they were last saved. dirty "
         "after a floating point instruction writes one.", ("F", "S")),
    enum("XS", 16, 15, STATE, "The state of the user mode extensions : a summary of what they keep, read-only."),
    bit("MPRV", 17, "Modify privilege : loads and stores are translated and protected as in the mode of MPP.", "U"),
    bit("SUM", 18, "Supervisor mode may access memory which user mode can.", "S"),
    bit("MXR", 19, "Make executable readable : a load from a page which can only be executed succeeds.", "S"),
    bit("TVM", 20, "Trap virtual memory : satp and sfence.vma are illegal in supervisor mode.", "S"),
    bit("TW", 21, "Timeout wait : wfi is illegal below machine mode if it does not complete in a bounded time.", "U"),
    bit("TSR", 22, "Trap sret : sret is illegal in supervisor mode.", "S"),
    enum("UXL", 33, 32, XL, "The width of user mode. RV64 only.", "U", other="reserved"),
    enum("SXL", 35, 34, XL, "The width of supervisor mode. RV64 only.", "S", other="reserved"),
    bit("SBE", 36, "Supervisor mode is big-endian. RV64 : in mstatush in RV32.", "S"),
    bit("MBE", 37, "Machine mode is big-endian. RV64 : in mstatush in RV32."),
    bit("GVA", 38, "Guest virtual address : the trap to machine mode wrote a guest virtual address to mtval. RV64 : in mstatush in RV32.", "RV64+H"),
    bit("MPV", 39, "Virtualisation was on before the trap to machine mode, and mret turns it on again unless it returns to machine mode. RV64 : in "
        "mstatush in RV32.", "RV64+H"),
    bit("SD", TOP, "The floating point or vector state is dirty : a summary of FS, VS and XS, read-only.", ("F", "V", "S")),
]

MSTATUSH = [
    bit("SBE", 4, "Supervisor mode is big-endian.", "S"),
    bit("MBE", 5, "Machine mode is big-endian."),
    bit("GVA", 6, "Guest virtual address : the trap to machine mode wrote a guest virtual address to mtval.", "H"),
    bit("MPV", 7, "Virtualisation was on before the trap to machine mode, and mret turns it on again unless it returns to machine mode.", "H"),
]

# The extensions of misa which the processor has : a bit for each letter
MISA = [bit(letter, ord(letter) - ord("A"), f"The {letter} extension is on. An extension which can be turned off by a write has been both.", letter)
        for letter in "ABCDFHIMQSUV"]
MISA += [enum("MXL", xlen() - 1, xlen() - 2, XL, "The width of machine mode : the top two bits.", other="reserved")]

TVEC = [
    enum("MODE", 1, 0, {0: "direct", 1: "vectored"}, "Every trap goes to BASE, or an interrupt goes to BASE plus four times its cause."),
    number("BASE", TOP, 2, "The address of the trap handler."),
    vector("trap", "How each trap to machine mode was vectored : the mode as the trap was taken, and whether it was an exception or an interrupt. "
           "Only an interrupt goes to a vector."),
]

EPC = [enum("alignment", 1, 0, {0: "four_bytes", 2: ("two_bytes", "C")}, "The low bits of the address : that of an instruction aligned to four bytes "
            "or, with compressed instructions, to two. Bit 0 is always zero.")]

# The interrupts, by their bit of mip and mie
PENDING = [
    bit("SSIP", 1, "Supervisor software interrupt pending.", "S"),
    bit("MSIP", 3, "Machine software interrupt pending. Read-only : set by the platform."),
    bit("STIP", 5, "Supervisor timer interrupt pending.", "S"),
    bit("MTIP", 7, "Machine timer interrupt pending. Read-only : set by the platform."),
    bit("SEIP", 9, "Supervisor external interrupt pending.", "S"),
    bit("MEIP", 11, "Machine external interrupt pending. Read-only : set by the platform."),
]
ENABLE = [
    bit("SSIE", 1, "Supervisor software interrupt enable.", "S"),
    bit("MSIE", 3, "Machine software interrupt enable."),
    bit("STIE", 5, "Supervisor timer interrupt enable.", "S"),
    bit("MTIE", 7, "Machine timer interrupt enable."),
    bit("SEIE", 9, "Supervisor external interrupt enable.", "S"),
    bit("MEIE", 11, "Machine external interrupt enable."),
]

# Every exception but the environment call from machine mode can be delegated
MEDELEG = [bit(named if isinstance(named, str) else named[0], code, "The exception is delegated : taken in supervisor mode when it is raised in supervisor "
               "or user mode.", None if isinstance(named, str) else named[1]) for code, named in EXCEPTIONS.items() if code != 11]
MIDELEG = [bit(INTERRUPTS[code][0], code, "The interrupt is delegated : taken in supervisor mode.") for code in (1, 5, 9)]

COUNTEREN = [
    bit("CY", 0, "cycle can be read in the next mode down."),
    bit("TM", 1, "time can be read in the next mode down."),
    bit("IR", 2, "instret can be read in the next mode down."),
    number("HPM", 31, 3, "Which of hpmcounter3 to hpmcounter31 can be read in the next mode down."),
]

ENVCFG = [
    bit("FIOM", 0, "Fence of I/O implies memory : in the modes below, a fence of device I/O also orders memory.", "U"),
    enum("CBIE", 5, 4, {0: "illegal", 1: "flush", 3: "invalidate"}, "What cbo.inval does in the modes below : it is illegal, it flushes or it "
         "invalidates.", ("ZICBOM", "ZICBO")),
    bit("CBCFE", 6, "cbo.clean and cbo.flush can be executed in the modes below.", ("ZICBOM", "ZICBO")),
    bit("CBZE", 7, "cbo.zero can be executed in the modes below.", ("ZICBOZ", "ZICBO")),
    bit("ADUE", 61, "The accessed and dirty bits of a page table entry are updated by hardware. RV64 : in menvcfgh in RV32.", "SVADU"),
    bit("PBMTE", 62, "Page based memory types are on. RV64 : in menvcfgh in RV32.", "SVPBMT"),
    bit("STCE", 63, "stimecmp is on, for supervisor mode. RV64 : in menvcfgh in RV32.", "SSTC"),
]

ENVCFGH = [
    bit("ADUE", 29, "The accessed and dirty bits of a page table entry are updated by hardware.", "SVADU"),
    bit("PBMTE", 30, "Page based memory types are on.", "SVPBMT"),
    bit("STCE", 31, "stimecmp is on, for supervisor mode.", "SSTC"),
]

# What mstateen0 lets the modes below access
STATEEN = [
    bit("C", 0, "Custom state.", "SMSTATEEN"),
    bit("FCSR", 1, "fcsr, where floating point is in the integer registers (Zfinx).", "SMSTATEEN"),
    bit("JVT", 2, "jvt, of the table jumps of Zcmt.", "SMSTATEEN"),
    bit("P1P13", 56, "hedelegh, of the privileged specification 1.13. RV64.", "SMSTATEEN"),
    bit("CONTEXT", 57, "scontext and hcontext, of the triggers. RV64.", "SMSTATEEN"),
    bit("IMSIC", 58, "The interrupt files of the advanced interrupt architecture. RV64.", "SMSTATEEN"),
    bit("AIA", 59, "The other state of the advanced interrupt architecture. RV64.", "SMSTATEEN"),
    bit("CSRIND", 60, "The indirect CSRs. RV64.", "SMSTATEEN"),
    bit("ENVCFG", 62, "senvcfg and henvcfg. RV64.", "SMSTATEEN"),
    bit("SE0", 63, "sstateen0 and hstateen0. RV64.", "SMSTATEEN"),
]

# The type of a trigger : the top four bits of tdata1
TRIGGER = {0: "none", 2: "mcontrol", 3: "icount", 4: "itrigger", 5: "etrigger", 6: "mcontrol6", 7: "tmexttrigger", 15: "disabled"}

PMP = [
    bit("R", 0, "The entry permits a read."),
    bit("W", 1, "The entry permits a write."),
    bit("X", 2, "The entry permits execution."),
    enum("A", 4, 3, {0: "off", 1: "tor", 2: "na4", 3: "napot"}, "How the entry matches an address : not at all, up to the top of a range, a "
         "naturally aligned region of four bytes, or one of a power of two bytes."),
    bit("L", 7, "The entry is locked : it cannot be written until reset, and applies to machine mode."),
]

# The number of PMP entries covered : 16, or as AVL_RISCV_PMP_ENTRIES gives (up to 64). It is not something an elf file records
PMP_ENTRIES = pmp_count() or 16

# The configuration : eight entries to a CSR in RV64, which has only the even CSRs, and four in RV32
PMPCFG = {0x3A0 + i: f"pmpcfg{i}" for i in (range(0, PMP_ENTRIES // 4, 2) if xlen() == 64 else range(PMP_ENTRIES // 4))}

TAKEN = "The exception or interrupt of each trap taken to the level. Not the values read and written."

# The interrupts of a guest are always delegated by machine mode (their bits of mideleg are read-only
# ones), so are never taken to it
GUEST_INTERRUPTS = (2, 6, 10, 12)

CSRS = [
    # Identification
    Csr("misa", 0x301, "The base and extensions of the processor. May read as zero, and an extension may be turned off by a write.", M + "*Machine ISA "
        "(misa) Register*", MISA),
    Csr("mvendorid", 0xF11, "The JEDEC identity of the vendor, or zero.", M + "*Machine Vendor ID (mvendorid) Register*"),
    Csr("marchid", 0xF12, "The identity of the microarchitecture, or zero.", M + "*Machine Architecture ID (marchid) Register*"),
    Csr("mimpid", 0xF13, "The version of the implementation, or zero.", M + "*Machine Implementation ID (mimpid) Register*"),
    Csr("mhartid", 0xF14, "The identity of the hart.", M + "*Hart ID (mhartid) Register*", [number("hart", TOP, 0, "The hart : one hart must be zero.")]),
    Csr("mconfigptr", 0xF15, "The address of the configuration data structure, or zero.", M + "*Machine Configuration Pointer (mconfigptr) Register*"),

    # Trap setup
    Csr("mstatus", 0x300, "The operating state of the hart : the interrupt enables, the modes and enables before a trap, the state of the floating "
        "point and vector registers, and what is permitted and trapped below machine mode.", M + "*Machine Status (mstatus and mstatush) Registers*", MSTATUS),
    Csr("mstatush", 0x310, HIGH.format("mstatus"), M + "*Machine Status (mstatus and mstatush) Registers*", MSTATUSH, requires="RV32"),
    Csr("medeleg", 0x302, "The exceptions delegated to supervisor mode.", M + "*Machine Trap Delegation (medeleg and mideleg) Registers*", MEDELEG,
        requires="S"),
    Csr("mideleg", 0x303, "The interrupts delegated to supervisor mode.", M + "*Machine Trap Delegation (medeleg and mideleg) Registers*", MIDELEG,
        requires="S"),
    Csr("mie", 0x304, "The interrupt enables.", M + "*Machine Interrupt (mip and mie) Registers*", ENABLE),
    Csr("mtvec", 0x305, "Where a trap to machine mode goes.", M + "*Machine Trap-Vector Base-Address (mtvec) Register*", TVEC),
    Csr("mcounteren", 0x306, "The counters which can be read below machine mode.", M + "*Machine Counter-Enable (mcounteren) Register*", COUNTEREN,
        requires="U"),

    # Trap handling
    Csr("mscratch", 0x340, "A register for machine mode to use : usually a pointer to its context, swapped with a register on a trap.",
        M + "*Machine Scratch (mscratch) Register*", [number("value", TOP, 0, "The value held.")], any_value=True),
    Csr("mepc", 0x341, "The address of the instruction which trapped to machine mode, and which mret returns to.",
        M + "*Machine Exception Program Counter (mepc) Register*", EPC),
    Csr("mcause", 0x342, "The cause of the last trap to machine mode.",
        M + "*Machine Cause (mcause) Register*", [cause("cause", EXCEPTIONS, [code for code in INTERRUPTS if code not in GUEST_INTERRUPTS], TAKEN)]),
    Csr("mtval", 0x343, "Information about the last trap to machine mode : the address of a memory access, the encoding of an illegal instruction, "
        "or zero.", M + "*Machine Trap Value (mtval) Register*", [number("value", TOP, 0, "The trap value : zero when the trap gives none.")]),
    Csr("mip", 0x344, "The interrupts pending.", M + "*Machine Interrupt (mip and mie) Registers*", PENDING),

    # Configuration
    Csr("menvcfg", 0x30A, "The execution environment of the modes below machine mode.", M + "*Machine Environment Configuration (menvcfg) Register*",
        ENVCFG, requires="U"),
    Csr("menvcfgh", 0x31A, HIGH.format("menvcfg"), M + "*Machine Environment Configuration (menvcfg) Register*", ENVCFGH, requires="RV32+U"),
    Csr("mstateen0", 0x30C, "The state which the modes below machine mode can access : an access of state which is not enabled is illegal.",
        "*\"Smstateen/Ssstateen\" Extensions* : *State Enable 0 Registers*", STATEEN, requires="SMSTATEEN"),
    Csr("mstateen", {0x30D + i: f"mstateen{i + 1}" for i in range(3)}, "The other state enable registers, which have no state to enable yet.",
        "*\"Smstateen/Ssstateen\" Extensions*", requires="SMSTATEEN"),
    Csr("mseccfg", 0x747, "The security configuration of machine mode.", M + "*Machine Security Configuration (mseccfg) Register*", [
        bit("MML", 0, "Machine mode lockdown : a locked entry applies to machine mode alone.", "SMEPMP"),
        bit("MMWP", 1, "Machine mode whitelist policy : machine mode is denied memory which no entry matches.", "SMEPMP"),
        bit("RLB", 2, "Rule locking bypass : locked entries can be changed.", "SMEPMP"),
        bit("USEED", 8, "User mode can access the entropy source, seed.", "ZKR+U"),
        bit("SSEED", 9, "Supervisor mode can access the entropy source, seed.", "ZKR+S"),
    ], requires=("SMEPMP", "ZKR")),

    # Memory protection
    Csr("pmpcfg", PMPCFG, f"The configuration of the physical memory protection entries, eight bits for each : the first {PMP_ENTRIES} entries.",
        "*Physical Memory Protection* : *Physical Memory Protection CSRs*", PMP, entries=xlen() // 8, entry="pmp{}cfg"),
    Csr("pmpaddr", {0x3B0 + i: f"pmpaddr{i}" for i in range(PMP_ENTRIES)},
        f"The addresses of the physical memory protection entries : the first {PMP_ENTRIES}.",
        "*Physical Memory Protection* : *Physical Memory Protection CSRs*", [number("address", TOP, 0, "The address, or the address and size of a region.")]),

    # Counters
    Csr("mcycle", 0xB00, "The number of clock cycles executed.", M + "*Hardware Performance Monitor*", any_value=True),
    Csr("minstret", 0xB02, "The number of instructions retired.", M + "*Hardware Performance Monitor*", any_value=True),
    Csr("mcycleh", 0xB80, HIGH.format("mcycle"), M + "*Hardware Performance Monitor*", requires="RV32", any_value=True),
    Csr("minstreth", 0xB82, HIGH.format("minstret"), M + "*Hardware Performance Monitor*", requires="RV32", any_value=True),
    Csr("mhpmcounterh", {0xB80 + i: f"mhpmcounter{i}h" for i in range(3, 32)}, HIGH.format("each hardware performance monitoring counter"),
        M + "*Hardware Performance Monitor*", requires="RV32"),
    Csr("mhpmcounter", {0xB00 + i: f"mhpmcounter{i}" for i in range(3, 32)}, "The hardware performance monitoring counters. One which is not "
        "implemented reads as zero.", M + "*Hardware Performance Monitor*"),
    Csr("mhpmevent", {0x320 + i: f"mhpmevent{i}" for i in range(3, 32)}, "The event each hardware performance monitoring counter counts.",
        M + "*Hardware Performance Monitor*", [number("event", TOP, 0, "The event : zero is no event.")]),
    Csr("mcountinhibit", 0x320, "The counters which are stopped.", M + "*Machine Counter-Inhibit (mcountinhibit) Register*", [
        bit("CY", 0, "mcycle does not count."),
        bit("IR", 2, "minstret does not count."),
        number("HPM", 31, 3, "Which of mhpmcounter3 to mhpmcounter31 do not count."),
    ]),

    # Triggers
    Csr("tselect", 0x7A0, "Which trigger the other trigger CSRs are those of.", '*"Sdtrig" (ISA Extension)* : *Trigger Select (tselect)*',
        [number("trigger", TOP, 0, "The trigger selected : a number which is not that of a trigger is not held.")], requires="SDTRIG"),
    Csr("tdata1", 0x7A1, "The type of the trigger selected, and what is particular to the type.", '*"Sdtrig" (ISA Extension)* : *Trigger Data 1 (tdata1)*', [
        bit("dmode", xlen() - 5, "Only debug mode can write the trigger."),
        enum("type", xlen() - 1, xlen() - 4, TRIGGER, "The type of the trigger : none if there is no trigger of the number selected.", other="reserved"),
    ], requires="SDTRIG"),
    Csr("tdata", {0x7A2: "tdata2", 0x7A3: "tdata3"}, "The data of the trigger selected : the value it matches, and what else it requires.",
        '*"Sdtrig" (ISA Extension)* : *Trigger Data 2 (tdata2)*', requires="SDTRIG"),
    Csr("tinfo", 0x7A4, "The types the trigger selected can be.", '*"Sdtrig" (ISA Extension)* : *Trigger Info (tinfo)*',
        [number("info", 15, 0, "A bit for each type the trigger can be : zero if there is no trigger of the number selected.")], requires="SDTRIG"),
]

__doc__ += csr_plan("Machine", CSRS)

add_csr_coverage("Machine", CSRS)
