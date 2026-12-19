"""
"Zicond" Extension for Integer Conditional Operations
=====================================================

A value is passed or replaced by zero, by whether a condition is zero : the two halves of a
conditional select without a branch.

Specification
-------------

- Unprivileged ISA, *"Zicond" Extension for Integer Conditional Operations* : *Instructions
  (in alphabetical order)*, *Usage examples*

Requires
--------

- Zicond
- The commit log (spike -l --log-commits), except for registers

Coverage
--------

``ISA/Zicond/conditional_zero/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The condition, which is the whole of rs2 compared with zero, and what it did to the value.

:Section: *Instructions (in alphabetical order)*
:Instructions: czero.eqz czero.nez

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - condition
     - All
     - zero, non_zero
     - rs2 : czero.eqz gives zero when it is zero, czero.nez when it is not
   * - rs2_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the condition. Every bit of it is tested : min has only
       the top bit set, one only the lowest
   * - result
     - All
     - zeroed, passed_zero, passed
     - What became of the value : replaced by zero, passed when it was zero itself - which the
       result alone does not tell from zeroed - or passed
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the value
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also the value or the condition, or the value is its own condition :
       then czero.nez always gives zero and czero.eqz always passes the value

The instructions are required to take the same time whatever the condition, when Zkt is also
implemented. Time is not in the trace, and is not covered.
"""

from avl_riscv_coverage import COVERPACKAGES, InstructionCoverPackage, xlen

XLEN = xlen()


class ConditionalZero(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("conditional_zero", ["czero.eqz", "czero.nez"])

    def build(self, mnemonic, enc, cg):
        def result(t):
            if "rs1" not in t.src or "rs2" not in t.src:
                return None
            if (t.src["rs2"] == 0) == (mnemonic == "czero.eqz"):
                return "zeroed"
            return "passed" if t.src["rs1"] else "passed_zero"

        self.point(cg, "condition", ["zero", "non_zero"], lambda t: None if "rs2" not in t.src else "non_zero" if t.src["rs2"] else "zero")
        self.value(cg, "rs2_value", XLEN, lambda t: t.src.get("rs2", None))
        self.point(cg, "result", ["zeroed", "passed_zero", "passed"], result)
        self.value(cg, "rs1_value", XLEN, lambda t: t.src.get("rs1", None))
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


COVERPACKAGES.append(ConditionalZero())
