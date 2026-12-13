"""
Privileged Instructions and Exceptions (Machine, S)
===================================================

The privileged instructions, the exceptions an instruction can raise and why an instruction was
illegal, in each privilege mode.
Only what can be told from an instruction and the mode it was executed in is covered : the state
of the CSRs, interrupts and address translation are not.

Specification
-------------

- Privileged ISA, *Machine-Level ISA* : *Machine-Mode Privileged Instructions* (*Environment
  Call and Breakpoint*, *Trap-Return Instructions*, *Wait for Interrupt*), *Privilege and Global
  Interrupt-Enable Stack in mstatus Register*, *Virtualization Support in mstatus Register*,
  *Extension Context Status in mstatus Register*, *Machine Cause (mcause) Register*, *Machine
  Trap Value (mtval) Register*
- Privileged ISA, *Control and Status Registers (CSRs)* : *CSR Address Mapping Conventions*
- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Base Instruction Formats* (the
  encodings of all zeros and of all ones are illegal)
- Privileged ISA, *Supervisor-Level ISA* : *Supervisor Instructions* (*Supervisor Memory-
  Management Fence Instruction*)

Requires
--------

- Any ISA. Machine is the machine-level ISA, which every processor has; S is the supervisor
  extension, with ``--extensions S``
- The commit log (spike -l --log-commits) for everything but scope

Coverage
--------

``ISA/Machine/trap_return/mret``, ``ISA/S/trap_return/sret``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Return from a trap : the mode it is executed in, the mode it returns to, and where it is
illegal.

:Section: *Trap-Return Instructions*; *Privilege and Global Interrupt-Enable Stack in mstatus
 Register*
:Instructions: mret; S : sret

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - All
     - M, S, U
     - The privilege mode the instruction was executed in, including those it is illegal in
   * - transition
     - All
     - M_to_M, M_to_S, M_to_U (mret); M_to_S, M_to_U, S_to_S, S_to_U (sret)
     - Each pair of the mode executed in and the mode returned to, which is the previous
       privilege held in xPP. The mode returned to is that of the next instruction
   * - exception
     - All
     - none, illegal_instruction
     - mret is illegal below M and sret in U. sret is also illegal in S when mstatus.TSR is set
       (*Virtualization Support in mstatus Register*)

``ISA/Machine/wait_for_interrupt/wfi``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Wait for interrupt : executed in each mode, and where it is illegal.

:Section: *Wait for Interrupt*
:Instructions: wfi

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - wfi
     - M, S, U
     - The privilege mode the instruction was executed in
   * - exception
     - wfi
     - none, illegal_instruction
     - Below M with mstatus.TW set, wfi is illegal if it does not complete within a bounded
       time. In U it may be illegal whatever TW is, when S is implemented

``ISA/S/memory_management_fence/sfence.vma``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The address translation fence : what it flushes, the mode it is executed in, and where it is
illegal.

:Section: *Supervisor Memory-Management Fence Instruction*
:Instructions: sfence.vma (S)

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - sfence.vma
     - M, S, U
     - The privilege mode the instruction was executed in
   * - scope
     - sfence.vma
     - all, address, address_space, address_in_address_space
     - What is flushed, from whether rs1 (a virtual address) and rs2 (an address space) are x0 :
       the four behaviours the section lists
   * - exception
     - sfence.vma
     - none, illegal_instruction
     - Illegal in U, and in S when mstatus.TVM is set

``ISA/Machine/exceptions``
~~~~~~~~~~~~~~~~~~~~~~~~~~

Every synchronous exception an instruction can raise, by the privilege mode of the instruction
which raised it.

:Section: *Machine Cause (mcause) Register*
:Instructions: Every instruction which traps

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - M, S, U
     - A coverpoint for each mode
     - illegal_instruction, breakpoint, ecall, load_address_misaligned, load_access_fault,
       load_page_fault, store_address_misaligned, store_access_fault, store_page_fault
     - Each synchronous exception of the table of exception codes has been raised by an
       instruction executed in the mode. ecall is the environment call of the mode. The page
       faults only with S

An exception fetching an instruction (instruction address misaligned, access fault, page fault)
has no instruction, and is not covered.

``ISA/Machine/illegal``
~~~~~~~~~~~~~~~~~~~~~~~

Why an instruction which raised an illegal instruction exception was illegal, by the privilege
mode it was executed in, and the trap value it left.

:Section: *Machine Cause (mcause) Register*; *Machine Trap Value (mtval) Register*; *Base
 Instruction Formats*; *CSR Address Mapping Conventions*; *Extension Context Status in mstatus
 Register*
:Instructions: Every instruction which raises an illegal instruction exception

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - M, S, U
     - A coverpoint for each mode
     - all_zeros, all_ones, not_an_instruction, reserved_encoding, csr_privilege (below M),
       csr_read_only, csr_not_present, csr_state, system (below M), floating_point (with F),
       vector (with V), other
     - The first which is true of the instruction. all_zeros, all_ones : the two encodings
       defined to be illegal. not_an_instruction : any other encoding which is not an
       instruction of the processor - one which is reserved, or of an extension it does not
       have. reserved_encoding : an instruction with a field which is reserved (a compressed
       immediate of zero, a rounding mode). csr_privilege, csr_read_only : a CSR instruction
       refused by the address of the CSR, as ``ISA/Zicsr``. csr_not_present : it named an
       address which is not of a CSR of the processor. csr_state : it named a CSR which the
       state of the processor does not let the mode access (mstatus.TVM, mcounteren, the
       floating point or vector state off). system : a privileged instruction the mode is not
       permitted (mret, sret, wfi, sfence.vma). floating_point, vector : an instruction whose
       state is off (mstatus.FS, VS) or not valid (frm, vtype). other : any other instruction,
       which its state does not enable (a cache block operation, a jump through the table of
       Zcmt)
   * - trap_value
     - All
     - encoding, zero, other
     - What was written to the trap value CSR of the mode the trap was taken to : the encoding
       of the instruction, or zero. Any other value is not one the specification permits

A CSR is of the processor if it has coverage (``CSR``). Without the CSR coverage packages
csr_not_present and csr_state cannot be told apart, and neither is hit. An instruction of an
extension which is not given, though the processor has it, is not_an_instruction where it
traps.

S and U are modes of the processor only if given with ``--extensions``. Bins for a mode the
processor does not have are not created.
"""

import avl
from avl_riscv_coverage import (
    COVERPACKAGES,
    CSR_INSTRUCTIONS,
    CSRS,
    EXTENSIONS,
    ISA,
    CoverPackage,
    InstructionCoverPackage,
    NamedCoverPackage,
    Trace,
    instruction_type,
    modes,
)

MODES = modes()

MEMORY = ["address_misaligned", "access_fault"] + (["page_fault"] if "S" in MODES else [])
ECALL = {"machine_ecall": "ecall", "supervisor_ecall": "ecall", "virtual_supervisor_ecall": "ecall", "user_ecall": "ecall"}
PRIVILEGE = {"U": 0, "S": 1, "M": 3}
EXCEPTIONS = ["illegal_instruction", "breakpoint", "ecall"] + [f"{access}_{cause}" for access in ("load", "store") for cause in MEMORY]


class TrapReturn(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("trap_return", ["mret", "sret"])

    def build(self, mnemonic, enc, cg):
        # Completes in M, and for sret in S. Returns to a mode no more privileged
        sources = [m for m in MODES if m == "M" or (m == "S" and mnemonic == "sret")]
        targets = [m for m in MODES if m != "M" or mnemonic == "mret"]
        transitions = [f"{a}_to_{b}" for a in sources for b in targets if MODES.index(a) <= MODES.index(b)]

        self.point(cg, "mode", MODES, lambda t: t.mode)
        self.point(cg, "transition", transitions,
                   lambda t: f"{t.mode}_to_{t.next.mode}" if t.committed and t.next is not None else None)
        self.exception(cg, ["illegal_instruction"])


class WaitForInterrupt(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("wait_for_interrupt", ["wfi"])

    def build(self, mnemonic, enc, cg):
        self.point(cg, "mode", MODES, lambda t: t.mode)
        self.exception(cg, ["illegal_instruction"])


class MemoryManagementFence(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("memory_management_fence", ["sfence.vma"])

    def build(self, mnemonic, enc, cg):
        self.point(cg, "mode", MODES, lambda t: t.mode)
        self.point(cg, "scope", ["all", "address", "address_space", "address_in_address_space"],
                   lambda t: ("all", "address", "address_space", "address_in_address_space")[(t.instr.operands["rs1"] != 0) + 2 * (t.instr.operands["rs2"] != 0)])
        self.exception(cg, ["illegal_instruction"])


class Exceptions(CoverPackage):

    def __init__(self) -> None:
        super().__init__("Exceptions")

        self.index = None
        self.cps = {}

        cg = avl.Covergroup("ISA/Machine/exceptions", None)
        for mode in MODES:
            self.cps[mode] = cg.add_coverpoint(mode, lambda: self.index)
            for i, name in enumerate(EXCEPTIONS):
                self.cps[mode].add_bin(name, i)

    def sample(self, trace) -> None:
        cp = self.cps.get(trace.mode, None)
        if cp is not None and trace.trap is not None:
            trap = ECALL.get(trace.trap, trace.trap)
            if trap in EXCEPTIONS:
                self.index = EXCEPTIONS.index(trap)
                cp.sample()


class Illegal(NamedCoverPackage):

    GROUP = "ISA/Machine/illegal"

    def __init__(self) -> None:
        super().__init__("Illegal Instructions")

        types = {instruction_type(enc) for enc in ISA.values()}
        floating_point = any(t.startswith("float_") for t in types)
        vector = "vector" in types

        # An instruction which is neither floating point nor vector has state of its own only with these, the
        # cache block operations only below machine mode
        table = "ZCMT" in EXTENSIONS
        cache_block = any(e.startswith("ZICBO") for e in EXTENSIONS)

        def reasons(mode : str) -> list[str]:
            below = mode != "M"
            return ["all_zeros", "all_ones", "not_an_instruction", "reserved_encoding"] + \
                   (["csr_privilege"] if below else []) + ["csr_read_only", "csr_not_present"] + \
                   (["csr_state"] if below or floating_point or vector else []) + \
                   (["system"] if below else []) + \
                   (["floating_point"] if floating_point else []) + \
                   (["vector"] if vector else []) + \
                   (["other"] if table or (below and cache_block) else [])

        self.group(self.GROUP, {mode: reasons(mode) for mode in MODES} | {"trap_value": ["encoding", "zero", "other"]})

        # Why each instruction was illegal, but for its mode : it is executed many times
        self.reasons = {}

    @staticmethod
    def reason(trace : Trace) -> str | None:
        """
        Why an instruction was illegal

        :param trace: Trace element of an instruction which raised an illegal instruction exception
        :return: Name of the bin, None if it cannot be told
        """
        instr = trace.instr
        enc = instr.encoding

        if enc.mnemonic is None:
            if instr.encoding_bytes == 0:
                return "all_zeros"
            return "all_ones" if instr.encoding_bytes == 0xffffffff else "not_an_instruction"

        if any(not enc.operands[name].is_legal(value) for name, value in instr.operands.items()):
            return "reserved_encoding"

        if enc.mnemonic in CSR_INSTRUCTIONS:
            csr = instr.operands["csr"]
            if trace.mode is not None and PRIVILEGE[trace.mode] < (csr >> 8) & 3:
                return "csr_privilege"
            if (csr >> 10) & 3 == 3 and (enc.mnemonic.startswith("csrrw") or instr.operands.get("rs1", instr.operands.get("zimm5", 0)) != 0):
                return "csr_read_only"
            # Which CSRs the processor has is known from the CSR coverage
            return None if not CSRS else "csr_state" if csr in CSRS else "csr_not_present"

        kind = instruction_type(enc)
        return "floating_point" if kind.startswith("float_") else kind if kind in ("system", "vector") else "other"

    def sample(self, trace : Trace) -> None:
        if trace.trap != "illegal_instruction":
            return

        key = (trace.instr, trace.mode)
        if key not in self.reasons:
            self.reasons[key] = self.reason(trace)

        value = None if trace.tval is None else "encoding" if trace.tval == trace.instr.encoding_bytes else "zero" if trace.tval == 0 else "other"
        self.hit(self.GROUP, **{trace.mode: self.reasons[key]} if trace.mode in MODES else {}, trap_value=value)


for package in (TrapReturn, WaitForInterrupt, MemoryManagementFence, Exceptions, Illegal):
    COVERPACKAGES.append(package())
