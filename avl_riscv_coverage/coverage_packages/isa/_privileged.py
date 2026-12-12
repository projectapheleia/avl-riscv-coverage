"""
Privileged Instructions and Exceptions (Machine, S)
===================================================

The privileged instructions and the exceptions an instruction can raise, in each privilege mode.
Only what can be told from an instruction and the mode it was executed in is covered : the state
of the CSRs, interrupts and address translation are not.

Specification
-------------

- Privileged ISA, *Machine-Level ISA* : *Machine-Mode Privileged Instructions* (*Environment
  Call and Breakpoint*, *Trap-Return Instructions*, *Wait for Interrupt*), *Privilege and Global
  Interrupt-Enable Stack in mstatus Register*, *Virtualization Support in mstatus Register*,
  *Machine Cause (mcause) Register*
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

S and U are modes of the processor only if given with ``--extensions``. Bins for a mode the
processor does not have are not created.
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, CoverPackage, InstructionCoverPackage, modes

MODES = modes()

MEMORY = ["address_misaligned", "access_fault"] + (["page_fault"] if "S" in MODES else [])
ECALL = {"machine_ecall": "ecall", "supervisor_ecall": "ecall", "virtual_supervisor_ecall": "ecall", "user_ecall": "ecall"}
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


for package in (TrapReturn, WaitForInterrupt, MemoryManagementFence, Exceptions):
    COVERPACKAGES.append(package())
