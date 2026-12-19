"""
Hypervisor and Virtual Supervisor CSRs
======================================

The CSRs of the hypervisor extension : those with which a hypervisor controls a guest, and the
virtual supervisor CSRs, which are what the guest finds at the addresses of the supervisor CSRs.
How each was accessed, and the values of its fields.

Specification
-------------

- Privileged ISA, *"H" Extension for Hypervisor Support* : *Hypervisor and Virtual Supervisor
  CSRs*
- Privileged ISA, *Control and Status Registers (CSRs)* : *CSR Listing* (the addresses)

Requires
--------

- H
- The commit log (spike -l --log-commits)

Coverage
--------

A covergroup for each CSR. The coverpoints which every CSR has (access, mode, write,
value_written, denied) are described in the plan of the CSR coverage; the rest are its fields. A
CSR is sampled when a CSR instruction accesses it, and when another instruction changes it.

A CSR instruction which names one of these CSRs in a virtual mode raises a virtual instruction
exception, not an illegal instruction : the virtual bin of denied.

The virtual supervisor CSRs are covered by the accesses made at their own addresses, by a
hypervisor. The accesses a guest makes at the addresses of the supervisor CSRs reach them too,
and are logged as theirs : they are covered as changes of the virtual supervisor CSR, and not as
accesses of the supervisor CSR.

A trap changes hstatus, and vsstatus where it is taken in the guest, but is not an instruction :
what it wrote is covered when the CSR is next read. The cause coverpoint of vscause is hit by each
trap taken to VS mode, as those of mcause and scause are by the traps taken to their levels.

Supervisor mode is the hypervisor, HS, when virtualisation is off : it has the privilege of these
CSRs, and is a bin of their mode coverpoint.

The sections below are generated from the definitions of the CSRs in this file.
"""

from avl_riscv_coverage import EXCEPTIONS, INTERRUPTS, TOP, Csr, add_csr_coverage, bit, cause, csr_plan, enum, number

H = "*Hypervisor and Virtual Supervisor CSRs* : "
STATE = {0: "off", 1: "initial", 2: "clean", 3: "dirty"}
HIGH = "The upper 32 bits of {}, in RV32."
VIRTUAL = ("virtual", "In a virtual mode : a virtual instruction exception.")

HSTATUS = [
    bit("VSBE", 5, "The virtual supervisor mode is big-endian."),
    bit("GVA", 6, "Guest virtual address : the trap to the hypervisor wrote a guest virtual address to stval."),
    bit("SPV", 7, "Virtualisation was on before the trap to the hypervisor, and sret turns it on again."),
    bit("SPVP", 8, "The mode virtualisation was on in before the trap, VS if set : the privilege of the hypervisor loads and stores."),
    bit("HU", 9, "The hypervisor loads and stores can be executed in user mode."),
    number("VGEIN", 17, 12, "The guest external interrupt which is the external interrupt of the virtual supervisor : zero is none."),
    bit("VTVM", 20, "Trap virtual memory : satp and sfence.vma raise a virtual instruction exception in VS mode."),
    bit("VTW", 21, "Timeout wait : wfi raises a virtual instruction exception in VS mode if it does not complete in a bounded time."),
    bit("VTSR", 22, "Trap sret : sret raises a virtual instruction exception in VS mode."),
    enum("VSXL", 33, 32, {1: "32", 2: "64"}, "The width of the virtual supervisor mode. RV64 only.", "RV64"),
]

# The exceptions a hypervisor can delegate to its guest : not those which only it can handle
HEDELEG = [bit(named if isinstance(named, str) else named[0], code, "The exception is delegated again : taken in VS mode when it is raised with "
               "virtualisation on.") for code, named in EXCEPTIONS.items() if code in (0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 13, 15)]
HIDELEG = [bit(INTERRUPTS[code][0], code, "The interrupt is delegated again : taken in VS mode.") for code in (2, 6, 10)]

VS_ENABLE = [
    bit("VSSIE", 2, "Virtual supervisor software interrupt enable."),
    bit("VSTIE", 6, "Virtual supervisor timer interrupt enable."),
    bit("VSEIE", 10, "Virtual supervisor external interrupt enable."),
]
VS_PENDING = [
    bit("VSSIP", 2, "Virtual supervisor software interrupt pending."),
    bit("VSTIP", 6, "Virtual supervisor timer interrupt pending."),
    bit("VSEIP", 10, "Virtual supervisor external interrupt pending."),
]

HGATP = [
    enum("MODE", 63, 60, {0: "bare", 8: "sv39x4", 9: "sv48x4", 10: "sv57x4"}, "The translation of guest physical addresses : none, or the number "
         "of bits of one. A WARL field : a write of a scheme the processor does not have is legalised, not ignored as in satp.", "RV64"),
    number("VMID", 57, 44, "The virtual machine. All ones is written to find how many bits of it the processor has.", "RV64", ones=True),
    number("PPN", 43, 0, "The physical page of the root page table, which is 16KiB.", "RV64"),
    enum("MODE", 31, 31, {0: "bare", 1: "sv32x4"}, "The translation of guest physical addresses : none, or Sv32x4.", "RV32"),
    number("VMID", 28, 22, "The virtual machine. All ones is written to find how many bits of it the processor has.", "RV32", ones=True),
    number("PPN", 21, 0, "The physical page of the root page table, which is 16KiB.", "RV32"),
]

VSSTATUS = [
    bit("SIE", 1, "Supervisor interrupt enable, of the guest."),
    bit("SPIE", 5, "Supervisor interrupt enable before the trap to VS mode."),
    bit("UBE", 6, "VU mode is big-endian."),
    enum("SPP", 8, 8, {0: "U", 1: "S"}, "The mode a trap to VS mode was taken from, and which its sret returns to."),
    enum("VS", 10, 9, STATE, "The state of the vector registers, as the guest sees it.", "V"),
    enum("FS", 14, 13, STATE, "The state of the floating point registers, as the guest sees it.", "F"),
    bit("SUM", 18, "VS mode may access memory which VU mode can."),
    bit("MXR", 19, "Make executable readable, for the first stage of translation."),
    enum("UXL", 33, 32, {1: "32", 2: "64"}, "The width of VU mode. RV64 only.", "RV64"),
    bit("SD", TOP, "The floating point or vector state is dirty, as the guest sees it.", ("F", "V")),
]

VSATP = [
    enum("MODE", 63, 60, {0: "bare", 8: "sv39", 9: "sv48", 10: "sv57"}, "The first stage of translation, of the guest : none, or the number of "
         "bits of a guest virtual address.", "RV64"),
    number("ASID", 59, 44, "The address space of the guest.", "RV64", ones=True),
    number("PPN", 43, 0, "The guest physical page of the root page table.", "RV64"),
    enum("MODE", 31, 31, {0: "bare", 1: "sv32"}, "The first stage of translation, of the guest : none, or Sv32.", "RV32"),
    number("ASID", 30, 22, "The address space of the guest.", "RV32", ones=True),
    number("PPN", 21, 0, "The guest physical page of the root page table.", "RV32"),
]

CSRS = [
    # Hypervisor trap setup
    Csr("hstatus", 0x600, "The state of the hypervisor : what virtualisation was before a trap, and what is trapped in the guest.",
        H + "*Hypervisor Status (hstatus) Register*", HSTATUS, requires="H", denied=VIRTUAL),
    Csr("hedeleg", 0x602, "The exceptions the hypervisor delegates to its guest.", H + "*Hypervisor Trap Delegation (hedeleg and hideleg) Registers*",
        HEDELEG, requires="H", denied=VIRTUAL),
    Csr("hideleg", 0x603, "The interrupts the hypervisor delegates to its guest.", H + "*Hypervisor Trap Delegation (hedeleg and hideleg) Registers*",
        HIDELEG, requires="H", denied=VIRTUAL),
    Csr("hie", 0x604, "The interrupt enables of the hypervisor : those of the virtual supervisor, and the guest external interrupts.",
        H + "*Hypervisor Interrupt (hvip, hip, and hie) Registers*", VS_ENABLE + [bit("SGEIE", 12, "Supervisor guest external interrupt enable.")],
        requires="H", denied=VIRTUAL),
    Csr("hcounteren", 0x606, "The counters which can be read by the guest.", H + "*Hypervisor Counter-Enable (hcounteren) Register*", [
        bit("CY", 0, "cycle can be read by the guest."),
        bit("TM", 1, "time can be read by the guest."),
        bit("IR", 2, "instret can be read by the guest."),
        number("HPM", 31, 3, "Which of hpmcounter3 to hpmcounter31 can be read by the guest."),
    ], requires="H", denied=VIRTUAL),
    Csr("hgeie", 0x607, "The guest external interrupt enables.", H + "*Hypervisor Guest External Interrupt Registers (hgeip and hgeie)*",
        [number("enables", TOP, 1, "The enables : none where the processor has no guest external interrupts.")], requires="H", denied=VIRTUAL),

    # Configuration
    Csr("henvcfg", 0x60A, "The execution environment of the guest.", H + "*Hypervisor Environment Configuration Register (henvcfg)*", [
        bit("FIOM", 0, "Fence of I/O implies memory, with virtualisation on."),
        enum("CBIE", 5, 4, {0: "illegal", 1: "flush", 3: "invalidate"}, "What cbo.inval does in the guest.", ("ZICBOM", "ZICBO")),
        bit("CBCFE", 6, "cbo.clean and cbo.flush can be executed in the guest.", ("ZICBOM", "ZICBO")),
        bit("CBZE", 7, "cbo.zero can be executed in the guest.", ("ZICBOZ", "ZICBO")),
    ], requires="H", denied=VIRTUAL),
    Csr("henvcfgh", 0x61A, HIGH.format("henvcfg"), H + "*Hypervisor Environment Configuration Register (henvcfg)*", requires="RV32+H", denied=VIRTUAL),

    # Trap handling
    Csr("htval", 0x643, "The guest physical address of a guest page fault taken to the hypervisor, shifted right by two bits; otherwise zero.",
        H + "*Hypervisor Trap Value (htval) Register*", [number("value", TOP, 0, "The value : zero when the trap gives none.")], requires="H",
        denied=VIRTUAL),
    Csr("hip", 0x644, "The interrupts pending for the hypervisor.", H + "*Hypervisor Interrupt (hvip, hip, and hie) Registers*",
        VS_PENDING + [bit("SGEIP", 12, "Supervisor guest external interrupt pending. Read-only.")], requires="H", denied=VIRTUAL),
    Csr("hvip", 0x645, "The virtual interrupts : what the hypervisor makes pending for its guest.", H + "*Hypervisor Interrupt (hvip, hip, and hie) "
        "Registers*", VS_PENDING, requires="H", denied=VIRTUAL),
    Csr("htinst", 0x64A, "The instruction which trapped to the hypervisor, transformed, or zero.", H + "*Hypervisor Trap Instruction (htinst) Register*",
        [number("value", TOP, 0, "The value : zero when the trap gives none.")], requires="H", denied=VIRTUAL),
    Csr("hgeip", 0xE12, "The guest external interrupts pending.", H + "*Hypervisor Guest External Interrupt Registers (hgeip and hgeie)*",
        requires="H", denied=VIRTUAL),

    # Translation and timing
    Csr("hgatp", 0x680, "Guest address translation and protection : the second stage of translation, of guest physical addresses.",
        H + "*Hypervisor Guest Address Translation and Protection (hgatp) Register*", HGATP, requires="H",
        denied=("tvm_or_virtual", "In HS mode with mstatus.TVM set, or in a virtual mode.")),
    Csr("htimedelta", 0x605, "What is added to time to give the time the guest reads.", H + "*Hypervisor Time Delta (htimedelta) Register*",
        [number("delta", TOP, 0, "The difference.")], requires="H", any_value=True, denied=VIRTUAL),
    Csr("htimedeltah", 0x615, HIGH.format("htimedelta"), H + "*Hypervisor Time Delta (htimedelta) Register*", requires="RV32+H", any_value=True,
        denied=VIRTUAL),

    # Virtual supervisor
    Csr("vsstatus", 0x200, "The sstatus of the guest.", H + "*Virtual Supervisor Status (vsstatus) Register*", VSSTATUS, requires="H", denied=VIRTUAL),
    Csr("vsie", 0x204, "The sie of the guest.", H + "*Virtual Supervisor Interrupt (vsip and vsie) Registers*", [
        bit("SSIE", 1, "Supervisor software interrupt enable, of the guest."),
        bit("STIE", 5, "Supervisor timer interrupt enable, of the guest."),
        bit("SEIE", 9, "Supervisor external interrupt enable, of the guest."),
    ], requires="H", denied=VIRTUAL),
    Csr("vstvec", 0x205, "The stvec of the guest : where a trap to VS mode goes.", H + "*Virtual Supervisor Trap Vector Base Address (vstvec) Register*", [
        enum("MODE", 1, 0, {0: "direct", 1: "vectored"}, "Every trap goes to BASE, or an interrupt goes to BASE plus four times its cause."),
        number("BASE", TOP, 2, "The address of the trap handler of the guest."),
    ], requires="H", denied=VIRTUAL),
    Csr("vsscratch", 0x240, "The sscratch of the guest.", H + "*Virtual Supervisor Scratch (vsscratch) Register*",
        [number("value", TOP, 0, "The value held.")], requires="H", any_value=True, denied=VIRTUAL),
    Csr("vsepc", 0x241, "The sepc of the guest.", H + "*Virtual Supervisor Exception Program Counter (vsepc) Register*",
        [enum("alignment", 1, 0, {0: "four_bytes", 2: ("two_bytes", "C")}, "The low bits of the address.")], requires="H", denied=VIRTUAL),
    Csr("vscause", 0x242, "The scause of the guest.", H + "*Virtual Supervisor Cause (vscause) Register*",
        [cause("cause", [code for code in EXCEPTIONS if code not in (9, 10, 11, 20, 21, 22, 23)], (1, 5, 9),
               "The exception or interrupt of each trap taken to VS mode : those hedeleg and hideleg delegate. Not the values read and written.")],
        requires="H", denied=VIRTUAL),
    Csr("vstval", 0x243, "The stval of the guest.", H + "*Virtual Supervisor Trap Value (vstval) Register*",
        [number("value", TOP, 0, "The trap value : zero when the trap gives none.")], requires="H", denied=VIRTUAL),
    Csr("vsip", 0x244, "The sip of the guest.", H + "*Virtual Supervisor Interrupt (vsip and vsie) Registers*", [
        bit("SSIP", 1, "Supervisor software interrupt pending, for the guest."),
        bit("STIP", 5, "Supervisor timer interrupt pending, for the guest."),
        bit("SEIP", 9, "Supervisor external interrupt pending, for the guest."),
    ], requires="H", denied=VIRTUAL),
    Csr("vsatp", 0x280, "The satp of the guest : the first stage of translation.",
        H + "*Virtual Supervisor Address Translation and Protection (vsatp) Register*", VSATP, requires="H", denied=VIRTUAL),
]

__doc__ += csr_plan("Hypervisor", CSRS)

add_csr_coverage("Hypervisor", CSRS)
