"""
Operands
========

Every operand of every instruction has taken each of its values. This is coverage of the
encoding - the registers and immediates an instruction names - not of the values the registers
hold, which is the coverage of each extension.

Specification
-------------

- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Base Instruction Formats*,
  *Immediate Encoding Variants*
- Unprivileged ISA, *"C" Extension for Compressed Instructions* : *Compressed Instruction
  Formats*
- The instruction formats of every other extension of the processor

Requires
--------

- Any ISA
- The instruction log (spike -l)

Coverage
--------

``ISA/<extension>/operands/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The encoding of the instruction : every register it can name in each position, and the values of
its immediates. Not the values the registers hold.

:Section: Instruction formats
:Instructions: Every instruction of the ISA which has an operand

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - <register operand>
     - rd, rs1, rs2, fd, fs1, vd ...
     - A bin for each register the operand can select, named after the register (zero, ra ... /
       ft0 ... / v0 ...)
     - Every register has been used in every position. An operand which can select only some
       registers (those of the compressed instructions) has bins only for those
   * - <immediate>, up to 64 values
     - Shift amounts, rounding modes, most compressed immediates
     - A bin for each value
     - Every value has been used
   * - <signed immediate>
     - imm12, bimm12, jimm20 ...
     - min, negative, zero, positive, max
     - The extremes and the sign of the immediate
   * - <unsigned immediate>
     - imm20, zimm ...
     - min, mid, max
     - The extremes of the immediate
   * - csr
     - The CSR instructions
     - read_write and read_only, for each privilege level of the address
     - The fields of a CSR address (*CSR Address Mapping Conventions*)

Only values the specification defines have a bin, and a field it reserves (rd and rs1 of fence)
has no coverpoint. The bins are those of :any:`add_operand_bins`, which can be used in any
package.
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, ISA, CoverPackage, Trace, add_operand_bins, describe, extension_name, has_value_bins

REGISTERS = {"x": "integer", "f": "floating point", "v": "vector"}


class Operands(CoverPackage):

    def __init__(self) -> None:
        super().__init__("Operands")

        self.operands = {}
        self.cgs = {}
        # Coverpoints of each instruction, each with the bin of each value where every value has one of its own
        self.points = {}

        for k, v in ISA.items():
            operands = [o for o in v.operands.values() if not o.reserved]
            if len(operands) == 0:
                continue

            self.cgs[k] = avl.Covergroup(f"ISA/{extension_name(v.extension)}/operands/{k}", None)
            for o in operands:
                cp = self.cgs[k].add_coverpoint(o.name, lambda name=o.name: self.operands[name])
                add_operand_bins(cp, o)
                each = {value: cp.get_child(o.value_name(value)) for value in o.values()} if has_value_bins(o) else None
                self.points.setdefault(k, []).append((o.name, cp, each))
                describe(self.cgs[k].name, self.about(o), coverpoint=o.name)

    @staticmethod
    def about(o) -> str:
        """
        Description of the coverpoint of an operand

        :param o: Operand
        :return: Description
        """
        if o.kind in REGISTERS:
            role = {"src": "a source", "dst": "the destination", "both": "both a source and the destination"}.get(o.role, "an operand")
            return f"The {REGISTERS[o.kind]} register named by the {o.name} field, {role} of the instruction : every register it can name."
        if o.kind == "csr":
            return "The address of the CSR : read / write and read only CSRs, of each privilege level."
        scaled = f", in multiples of {o.scale}" if o.scale > 1 else ""
        return f"The {'signed' if o.signed else 'unsigned'} immediate {o.name}{scaled} : each value if there are few, otherwise its extremes and the values between."

    def sample(self, trace : Trace) -> None:
        self.operands = trace.instr.operands
        for name, cp, each in self.points.get(trace.instr.encoding.mnemonic, []):
            value = self.operands[name]
            if each is None:
                cp.sample()
            elif value in each:
                # Only the bin of the value can be hit, so it alone is sampled : sampling the coverpoint would check every bin
                each[value].sample(value)

COVERPACKAGES.append(Operands())
