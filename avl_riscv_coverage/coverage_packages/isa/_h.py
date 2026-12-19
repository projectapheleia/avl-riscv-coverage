"""
Hypervisor Instructions and Virtualisation (H)
==============================================

The instructions of the hypervisor extension, and the privileged instructions and exceptions
where virtualisation changes what they do. With H there are five modes : M, HS (supervisor mode,
now the hypervisor), U, and the two modes of a guest, VS and VU, in which virtualisation is on.

The coverage of the base ISA names a mode M, S or U : it does not tell HS from VS, or U from VU.
The coverage here does.

Specification
-------------

- Privileged ISA, *"H" Extension for Hypervisor Support* : *Privilege Modes*, *Hypervisor
  Instructions* (*Hypervisor Virtual-Machine Load and Store Instructions*, *Hypervisor Memory-
  Management Fence Instructions*), *Machine-Level CSRs* (*Machine Status (mstatus and mstatush)
  Registers*), *Hypervisor Status (hstatus) Register*, *Traps* (*Trap Cause Codes*, *Trap Entry*,
  *Trap Return*)

Requires
--------

- H, which an elf file does not record : ``--extensions H`` (with S)
- The commit log (spike -l --log-commits). Virtualisation is not in the log : it is followed from
  the traps, their delegation, and the trap returns

Coverage
--------

``ISA/H/hypervisor_load_store/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Loads and stores made as a guest would make them, from a mode in which virtualisation is off.

:Section: *Hypervisor Virtual-Machine Load and Store Instructions*
:Instructions: hlv.b hlv.bu hlv.h hlv.hu hlv.w hlvx.hu hlvx.wu hsv.b hsv.h hsv.w; RV64 : hlv.wu
 hlv.d hsv.d

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - All
     - M, HS, U, VS, VU
     - The mode the instruction was executed in, including those it traps in
   * - accessed_as
     - All
     - VS, VU
     - The mode the access is made as, hstatus.SPVP, of an instruction which reached its access
   * - user_access
     - All
     - enabled, disabled
     - hstatus.HU, of an instruction executed in U : it is illegal there unless HU is set
   * - alignment
     - All but bytes
     - aligned, offset_1 ... offset_<size - 1>
     - The offset of the address from a multiple of the size of the access
   * - exception
     - All
     - none, illegal_instruction, virtual_instruction, address_misaligned, access_fault,
       page_fault, guest_page_fault
     - Illegal in U without hstatus.HU; a virtual instruction in VS and VU; and the exceptions of
       the access, a page fault of the translation of the guest and a guest page fault of that
       of the hypervisor. A byte is never misaligned

``ISA/H/hypervisor_fence/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The fences of the two stages of address translation of a guest.

:Section: *Hypervisor Memory-Management Fence Instructions*
:Instructions: hfence.vvma hfence.gvma

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - All
     - M, HS, U, VS, VU
     - The mode the instruction was executed in
   * - scope
     - All
     - all, address, address_space, address_in_address_space
     - What is flushed, from whether rs1 (an address) and rs2 (an address space, or for
       hfence.gvma a virtual machine) are x0
   * - exception
     - All
     - none, illegal_instruction, virtual_instruction
     - Illegal in U, and hfence.gvma in HS when mstatus.TVM is set; a virtual instruction in VS
       and VU

``ISA/H/trap_return/mret``, ``ISA/H/trap_return/sret``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Return from a trap, to a mode with virtualisation on or off.

:Section: *Trap Return*; *Hypervisor Status (hstatus) Register*
:Instructions: mret sret

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - All
     - M, HS, U, VS, VU
     - The mode the instruction was executed in
   * - transition
     - All
     - M_to_M, M_to_HS, M_to_U, M_to_VS, M_to_VU (mret); M_to_HS, M_to_U, M_to_VS, M_to_VU,
       HS_to_HS, HS_to_U, HS_to_VS, HS_to_VU, VS_to_VS, VS_to_VU (sret)
     - Each pair of the mode executed in and the mode returned to. Virtualisation is as
       mstatus.MPV gave for mret and hstatus.SPV for sret; an sret in VS stays in the guest. The
       mode returned to is that of the next instruction, if no trap was taken before it
   * - exception
     - All
     - none, illegal_instruction; sret : virtual_instruction
     - sret is a virtual instruction in VU, and in VS when hstatus.VTSR is set

``ISA/H/wait_for_interrupt/wfi``, ``ISA/H/memory_management_fence/sfence.vma``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The privileged instructions a hypervisor can trap from its guest.

:Section: *Hypervisor Status (hstatus) Register*; *Trap Cause Codes*
:Instructions: wfi sfence.vma

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - All
     - M, HS, U, VS, VU
     - The mode the instruction was executed in
   * - exception
     - All
     - none, illegal_instruction, virtual_instruction
     - A virtual instruction in VU, and in VS when hstatus.VTW (wfi) or hstatus.VTVM
       (sfence.vma) is set. Illegal as without H

``ISA/H/environment_call/ecall``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The environment call of each mode, and the mode which handles it.

:Section: *Trap Cause Codes*; *Trap Entry*
:Instructions: ecall

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - ecall
     - M, HS, U, VS, VU
     - The mode the call was made from
   * - taken_to
     - ecall
     - M, HS, VS
     - The mode the trap was taken to : M, HS where medeleg delegates it, and VS where hedeleg
       delegates it again. Only a call from VU can reach VS

``ISA/H/exceptions``
~~~~~~~~~~~~~~~~~~~~

Every synchronous exception an instruction which was fetched can raise in a guest.

:Section: *Trap Cause Codes*
:Instructions: Every instruction which traps with virtualisation on

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - VS, VU
     - A coverpoint for each mode
     - illegal_instruction, virtual_instruction, breakpoint, ecall, and for a load and a store
       address_misaligned, access_fault, page_fault, guest_page_fault
     - Each synchronous exception has been raised by an instruction executed in the mode. An
       exception fetching an instruction has no instruction, and is not covered

Limits
~~~~~~

- The translation of an access made with virtualisation on, in two stages, is covered by the memory
  coverage (``Memory/Translation/two_stage``) : the stage of each page fault and guest page fault,
  and what hlvx makes of a page which can be executed but not read
- Interrupts of a guest are followed, to keep the mode right, and covered only in the CSRs
- The base coverage (``ISA/<extension>/instructions``, ``ISA/Machine/exceptions``) counts VS as S
  and VU as U
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, EXTENSIONS, ISA, CoverPackage, InstructionCoverPackage, access_size, describe

H_MODES = ["M", "HS", "U", "VS", "VU"]

LOAD_STORE = [m for m in ISA if m.startswith(("hlv", "hsv"))]
FENCES = ["hfence.vvma", "hfence.gvma"]
SCOPES = ["all", "address", "address_space", "address_in_address_space"]

ECALL = {"machine_ecall": "ecall", "supervisor_ecall": "ecall", "virtual_supervisor_ecall": "ecall", "user_ecall": "ecall"}
MEMORY = ["address_misaligned", "access_fault", "page_fault", "guest_page_fault"]
EXCEPTIONS = ["illegal_instruction", "virtual_instruction", "breakpoint", "ecall"] + [f"{access}_{cause}" for access in ("load", "store") for cause in MEMORY]


def world(t) -> str | None:
    """The mode of an instruction, of the five of the hypervisor extension. None if it is not known"""
    if t is None or t.mode is None or (t.mode != "M" and t.virtual is None):
        return None
    if t.mode == "M":
        return "M"
    if t.virtual:
        return "VS" if t.mode == "S" else "VU"
    return "HS" if t.mode == "S" else "U"


def scope(t) -> str:
    """What a fence flushes"""
    return SCOPES[(t.instr.operands["rs1"] != 0) + 2 * (t.instr.operands["rs2"] != 0)]


class Hypervisor(InstructionCoverPackage):
    """Coverage of an instruction beneath ISA/H, whichever extension the instruction is of"""

    def path(self, mnemonic):
        return f"ISA/H/{self.name}/{mnemonic}"

    def mode(self, cg):
        self.point(cg, "mode", H_MODES, world)


class LoadStore(Hypervisor):

    def __init__(self) -> None:
        super().__init__("hypervisor_load_store", LOAD_STORE)

    def build(self, mnemonic, enc, cg):
        size = access_size(mnemonic)

        def reached(t):
            """The instruction got as far as its access"""
            return t.committed or (t.trap is not None and t.trap.startswith(("load_", "store_")))

        self.mode(cg)
        self.point(cg, "accessed_as", ["VS", "VU"],
                   lambda t: None if not reached(t) or "hstatus" not in t.state else "VS" if t.state["hstatus"] >> 8 & 1 else "VU")
        self.point(cg, "user_access", ["enabled", "disabled"],
                   lambda t: None if world(t) != "U" else "enabled" if t.state.get("hstatus", 0) >> 9 & 1 else "disabled")
        if size > 1:
            self.alignment(cg, size)
        # A byte is never misaligned
        self.exception(cg, ["illegal_instruction", "virtual_instruction"] + MEMORY[size == 1:])


class Fence(Hypervisor):

    def __init__(self) -> None:
        super().__init__("hypervisor_fence", FENCES)

    def build(self, mnemonic, enc, cg):
        self.mode(cg)
        self.point(cg, "scope", SCOPES, scope)
        self.exception(cg, ["illegal_instruction", "virtual_instruction"])


class TrapReturn(Hypervisor):

    def __init__(self) -> None:
        super().__init__("trap_return", ["mret", "sret"])

    def build(self, mnemonic, enc, cg):
        if mnemonic == "mret":
            transitions = [f"M_to_{m}" for m in H_MODES]
        else:
            transitions = [f"{a}_to_{b}" for a in ("M", "HS") for b in H_MODES[1:]] + ["VS_to_VS", "VS_to_VU"]

        self.mode(cg)
        self.point(cg, "transition", transitions,
                   lambda t: None if not t.committed or world(t) is None or world(t.next) is None or t.next.traps else f"{world(t)}_to_{world(t.next)}")
        self.exception(cg, ["illegal_instruction"] + (["virtual_instruction"] if mnemonic == "sret" else []))


class Trapped(Hypervisor):
    """An instruction a hypervisor can trap from its guest"""

    def build(self, mnemonic, enc, cg):
        self.mode(cg)
        self.exception(cg, ["illegal_instruction", "virtual_instruction"])


class EnvironmentCall(Hypervisor):

    def __init__(self) -> None:
        super().__init__("environment_call", ["ecall"])

    def build(self, mnemonic, enc, cg):
        def taken_to(t):
            # The trap is the first held by the next instruction : a later one (the fetch of the handler) is another trap's
            if t.trap not in ECALL or t.next is None or not t.next.traps:
                return None
            return {"S": "HS"}.get(t.next.traps[0][2], t.next.traps[0][2])

        self.mode(cg)
        self.point(cg, "taken_to", ["M", "HS", "VS"], taken_to)


class Exceptions(CoverPackage):

    def __init__(self) -> None:
        super().__init__("GuestExceptions")

        self.index = None
        self.cps = {}

        cg = avl.Covergroup("ISA/H/exceptions", None)
        for mode in ("VS", "VU"):
            self.cps[mode] = cg.add_coverpoint(mode, lambda: self.index)
            for i, name in enumerate(EXCEPTIONS):
                self.cps[mode].add_bin(name, i)

    def sample(self, trace) -> None:
        cp = self.cps.get(world(trace), None)
        if cp is not None and trace.trap is not None:
            trap = ECALL.get(trace.trap, trace.trap)
            if trap in EXCEPTIONS:
                self.index = EXCEPTIONS.index(trap)
                cp.sample()


if "H" in EXTENSIONS:
    for package in (LoadStore(), Fence(), TrapReturn(), Trapped("wait_for_interrupt", ["wfi"]),
                    Trapped("memory_management_fence", ["sfence.vma"]), EnvironmentCall(), Exceptions()):
        COVERPACKAGES.append(package)

    describe("ISA/H/hypervisor_load_store", "Loads and stores made as a guest would make them : the mode executed in, the mode accessed as, and each exception.")
    describe("ISA/H/hypervisor_fence", "The fences of the two stages of address translation of a guest : what is flushed, the mode, and where it traps.")
    describe("ISA/H/trap_return", "Return from a trap : each pair of the mode executed in and the mode returned to, with virtualisation on or off.")
    describe("ISA/H/wait_for_interrupt", "Wait for interrupt in each of the five modes, and where a hypervisor traps it.")
    describe("ISA/H/memory_management_fence", "The address translation fence in each of the five modes, and where a hypervisor traps it.")
    describe("ISA/H/environment_call", "The environment call of each of the five modes, and the mode which handles it.")
    describe("ISA/H/exceptions", "Every synchronous exception an instruction can raise in a guest, in VS and in VU.")
