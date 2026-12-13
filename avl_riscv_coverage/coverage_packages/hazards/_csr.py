"""
CSR Hazards
===========

An instruction depends on a CSR which the instruction executed before it wrote : read by a CSR
instruction, or used without being named - the rounding mode of a floating point instruction, the
flags it raises, the state a trap return restores.

Specification
-------------

- Unprivileged ISA, *"Zicsr" Extension for Control and Status Register (CSR) Instructions* :
  *CSR Instructions* (when an instruction reads and when it writes the CSR)
- Unprivileged ISA, *"F" Extension for Single-Precision Floating-Point* : *Floating-Point Control
  and Status Register* (frm and fflags are fields of fcsr; the dynamic rounding mode)
- Privileged ISA, *Machine-Level ISA* : *Machine Status (mstatus and mstatush) Registers*,
  *Machine Exception Program Counter (mepc) Register*, *Trap-Return Instructions*
- Privileged ISA, *Supervisor-Level ISA* : sstatus, sie and sip are views of mstatus, mie and mip

Requires
--------

- Zicsr. The floating point coverpoints need F, and the bins for sret need S
- The commit log (spike -l --log-commits) : a dependency is only counted if the write changed
  the CSR, which the instruction log does not say

Coverage
--------

``Hazards/csr/read_after_write``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

An instruction uses a CSR which the instruction before it wrote. A CSR is often written late in
a pipeline and used early : the write must be seen, by forwarding it or by letting it finish
first.

:Section: *CSR Instructions*, *Floating-Point Control and Status Register*, *Trap-Return
          Instructions*
:Instructions: The CSR instructions; the floating point instructions; mret, sret

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - csr_instruction
     - A CSR instruction after a CSR instruction
     - csrrw, csrrs, csrrc, csrrwi, csrrsi, csrrci
     - The instruction which reads the CSR the instruction before wrote. Only an instruction
       which reads is counted (not csrrw or csrrwi with rd zero), and only after one which
       changed the value of a CSR
   * - csr
     - A CSR instruction after a CSR instruction
     - same, view
     - The CSR read is the one written, or is another view of it : fcsr and its fields frm and
       fflags; mstatus and sstatus, mie and sie, mip and sip
   * - rounding_mode
     - Processors with F
     - float_computational, float_divide, float_convert
     - A floating point instruction with the dynamic rounding mode, by type, immediately after
       frm or fcsr is written : it must round with the new mode
   * - flags
     - Processors with F
     - float_computational, float_divide, float_compare, float_convert
     - A read of fflags or fcsr immediately after a floating point instruction which raised a
       flag that was not already set, by its type : the flag must be in the value read
   * - trap_return
     - mret, sret
     - mret_mepc, mret_mstatus; with S : sret_sepc, sret_sstatus
     - A trap return immediately after the CSR it returns to (mepc, sepc) or takes the mode from
       (mstatus, sstatus) is written with a new value. A write of mstatus is also one of sstatus

Limits
------

- **Distance.** Only the instruction executed immediately before is considered.
- **Other CSRs used without being named.** A write of satp, of the PMP CSRs or of the enables in
  mstatus changes how the next instruction is fetched and executed. These are not covered : they
  belong with the coverage of those CSRs.
- **Changes of value.** As for the registers, a write of the value a CSR already holds is not
  counted. Which CSR changed is not compared with the one read : a write of fcsr which changes
  only the flags is still counted before an instruction which uses the rounding mode.
- **Across a discontinuity.** A CSR written before a branch, jump or trap and read after it is not
  covered.
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, ISA, CoverPackage, Trace, describe, instruction_type

CSR_INSTRUCTIONS = ("csrrw", "csrrs", "csrrc", "csrrwi", "csrrsi", "csrrci")

FFLAGS, FRM, FCSR = 0x001, 0x002, 0x003
SSTATUS, SEPC = 0x100, 0x141
MSTATUS, MEPC = 0x300, 0x341

# CSRs which are views of another : the supervisor views of the machine CSRs, and the fields of fcsr
VIEWS = [{FCSR, FFLAGS}, {FCSR, FRM}, {MSTATUS, SSTATUS}, {0x304, 0x104}, {0x344, 0x144}]

ROUNDING = ("float_computational", "float_divide", "float_convert")
FLAGS = ("float_computational", "float_divide", "float_compare", "float_convert")
DYNAMIC = 7

# Trap return -> bin of each CSR it uses
RETURNS = {
    "mret": {MEPC: "mret_mepc", MSTATUS: "mret_mstatus"},
    "sret": {SEPC: "sret_sepc", SSTATUS: "sret_sstatus", MSTATUS: "sret_sstatus"},
}


def written(trace : Trace) -> int | None:
    """
    Address of the CSR a CSR instruction writes a new value to

    :param trace: Trace element
    :return: Address, None if the instruction does not change a CSR
    """
    mnemonic, operands = trace.instr.encoding.mnemonic, trace.instr.operands
    if mnemonic not in CSR_INSTRUCTIONS or not trace.csr_changes:
        return None
    if mnemonic in ("csrrs", "csrrc") and operands["rs1"] == 0:
        return None
    if mnemonic in ("csrrsi", "csrrci") and operands["zimm5"] == 0:
        return None
    return operands["csr"]


def read(trace : Trace) -> int | None:
    """
    Address of the CSR a CSR instruction reads

    :param trace: Trace element
    :return: Address, None if the instruction does not read a CSR
    """
    mnemonic, operands = trace.instr.encoding.mnemonic, trace.instr.operands
    if mnemonic not in CSR_INSTRUCTIONS or (mnemonic in ("csrrw", "csrrwi") and operands["rd"] == 0):
        return None
    return operands["csr"]


class Csr(CoverPackage):

    def __init__(self) -> None:
        super().__init__("CSR Hazards")

        self.value = None
        self.cps = {}

        instructions = [k for k in CSR_INSTRUCTIONS if k in ISA]
        if not instructions:
            return

        types = {instruction_type(enc) for enc in ISA.values()}

        describe("Hazards/csr", "An instruction depends on a CSR which the instruction executed before it wrote : read by a CSR instruction, or used without being named.")

        cg = avl.Covergroup("Hazards/csr/read_after_write", None)
        describe(cg.name, "An instruction uses a CSR which the instruction executed before it wrote. The write must be seen : forwarded, or finished first.")

        self.point(cg, "csr_instruction", instructions)
        self.point(cg, "csr", ["same", "view"])
        if any("rm" in enc.operands for enc in ISA.values()):
            self.point(cg, "rounding_mode", [t for t in ROUNDING if t in types])
            self.point(cg, "flags", [t for t in FLAGS if t in types])
        self.point(cg, "trap_return", list(dict.fromkeys(b for k, bins in RETURNS.items() if k in ISA for b in bins.values())))

    def point(self, cg : avl.Covergroup, name : str, bins : list[str]) -> None:
        """Add a coverpoint with a bin for each of a list of names"""
        if bins:
            cp = cg.add_coverpoint(name, lambda: self.value)
            for i, b in enumerate(bins):
                cp.add_bin(b, i)
            self.cps[name] = (cp, bins)

    def hit(self, name : str, b : str | None) -> None:
        """Hit a bin of a coverpoint, if it has it"""
        cp, bins = self.cps.get(name, (None, []))
        if b in bins:
            self.value = bins.index(b)
            cp.sample()

    def sample(self, trace : Trace) -> None:
        if not self.cps or trace.prev is None or trace.prev.committed is False:
            return

        mnemonic, operands = trace.instr.encoding.mnemonic, trace.instr.operands
        before, after = written(trace.prev), read(trace)

        if before is not None:
            # Read by a CSR instruction
            if after is not None and (before == after or {before, after} in VIEWS):
                self.hit("csr_instruction", mnemonic)
                self.hit("csr", "same" if before == after else "view")

            # The rounding mode of a floating point instruction
            if before in (FRM, FCSR) and operands.get("rm", None) == DYNAMIC:
                self.hit("rounding_mode", instruction_type(trace.instr.encoding))

            # The state a trap return restores
            self.hit("trap_return", RETURNS.get(mnemonic, {}).get(before, None))

        # The flags of a floating point instruction
        if after in (FFLAGS, FCSR) and "fflags" in (trace.prev.csr_changes or ()):
            self.hit("flags", instruction_type(trace.prev.instr.encoding))


COVERPACKAGES.append(Csr())
