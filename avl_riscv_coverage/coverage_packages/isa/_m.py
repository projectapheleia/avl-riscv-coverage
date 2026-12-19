"""
"M" Extension for Integer Multiplication and Division
=====================================================

The operand values which make multiplication and division interesting : signs, extremes, and the
division cases the specification defines a result for.

Specification
-------------

- Unprivileged ISA, *"M" Extension for Integer Multiplication and Division* : *Multiplication
  Operations*, *Division Operations*

Requires
--------

- M. With only Zmmul, the multiplication covergroups alone
- The commit log (spike -l --log-commits), except for registers

Coverage
--------

``ISA/M/multiplication/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Multiplication : the signs and extremes of the operands, as each instruction treats them, and
whether the product fits the result.

:Section: *Multiplication Operations*
:Instructions: mul mulh mulhsu mulhu; RV64 : mulw

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also a source, or a value is multiplied by itself. The specification
       recommends the sequence mulh, mul with rd different from both sources
   * - rs1_value, rs2_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max (signed operand); zero, one, other,
       max (unsigned operand)
     - The extreme and special values of each operand, signed or unsigned as the instruction
       treats it : mulhsu is signed x unsigned
   * - signs
     - mul mulh mulhsu mulw
     - none, rs1, rs2, rs1_rs2 (two signed operands); none, rs1 (mulhsu)
     - Which signed operands are negative
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the result
   * - product
     - mul mulw
     - fits, truncated
     - The product is held by the result, or its upper bits are lost

``ISA/M/division/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Division and remainder : division by zero and signed overflow, which give defined results and
not exceptions, and the signs which decide rounding.

:Section: *Division Operations*
:Instructions: div divu rem remu; RV64 : divw divuw remw remuw

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also a source, or a value is divided by itself
   * - rs1_value, rs2_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max (signed); zero, one, other, max_minus_one, max
       (unsigned)
     - The extreme and special values of the dividend and divisor
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max (signed); zero, one, other, max_minus_one, max
       (unsigned)
     - The extreme and special values of the quotient or remainder
   * - case
     - All
     - normal, divide_by_zero, overflow
     - Each row of the table of the semantics of division by zero and division overflow. Neither
       raises an exception : the results are defined. overflow (the most negative value divided
       by -1) only for the signed instructions
   * - signs
     - div rem divw remw
     - positive_positive, positive_negative, negative_positive, negative_negative
     - The signs of dividend and divisor. The quotient rounds towards zero, and the remainder
       has the sign of the dividend
   * - remainder
     - All
     - zero, non_zero
     - The division is exact, or leaves a remainder
"""

from avl_riscv_coverage import COVERPACKAGES, InstructionCoverPackage, sext, xlen, zext

XLEN = xlen()

# Signed operands of each instruction : (rs1, rs2)
MULTIPLY = {"mul": (True, True), "mulh": (True, True), "mulhsu": (True, False), "mulhu": (False, False), "mulw": (True, True)}
DIVIDE = {"div": True, "divu": False, "rem": True, "remu": False, "divw": True, "divuw": False, "remw": True, "remuw": False}


def sources(t, width, signed1, signed2):
    """Source values of an instruction, at the width and signedness of the operation"""
    if "rs1" not in t.src or "rs2" not in t.src:
        return None, None
    return (sext if signed1 else zext)(t.src["rs1"], width), (sext if signed2 else zext)(t.src["rs2"], width)


class Multiplication(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("multiplication", MULTIPLY)

    def build(self, mnemonic, enc, cg):
        width = 32 if mnemonic.endswith("w") else XLEN
        signed = MULTIPLY[mnemonic]

        self.registers(cg, enc, ["rd", "rs1", "rs2"])
        self.value(cg, "rs1_value", width, lambda t: t.src.get("rs1", None), signed[0])
        self.value(cg, "rs2_value", width, lambda t: t.src.get("rs2", None), signed[1])
        self.value(cg, "result", width, lambda t: t.dst.get("rd", None))

        def signs(t):
            a, b = sources(t, width, *signed)
            if a is None:
                return None
            return "_".join(n for n, s, v in (("rs1", signed[0], a), ("rs2", signed[1], b)) if s and v < 0) or "none"

        names = [n for n, s in zip(("rs1", "rs2"), signed, strict=True) if s]
        if names:
            self.point(cg, "signs", ["none"] + names + (["rs1_rs2"] if len(names) == 2 else []), signs)

        if mnemonic in ("mul", "mulw"):
            def product(t):
                a, b = sources(t, width, True, True)
                return None if a is None else "fits" if -(1 << (width - 1)) <= a * b < 1 << (width - 1) else "truncated"

            self.point(cg, "product", ["fits", "truncated"], product)


class Division(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("division", DIVIDE)

    def build(self, mnemonic, enc, cg):
        width = 32 if mnemonic.endswith("w") else XLEN
        signed = DIVIDE[mnemonic]

        self.registers(cg, enc, ["rd", "rs1", "rs2"])
        self.value(cg, "rs1_value", width, lambda t: t.src.get("rs1", None), signed)
        self.value(cg, "rs2_value", width, lambda t: t.src.get("rs2", None), signed)
        self.value(cg, "result", width, lambda t: t.dst.get("rd", None), signed)

        def case(t):
            a, b = sources(t, width, signed, signed)
            if a is None:
                return None
            if b == 0:
                return "divide_by_zero"
            return "overflow" if signed and a == -(1 << (width - 1)) and b == -1 else "normal"

        self.point(cg, "case", ["normal", "divide_by_zero"] + (["overflow"] if signed else []), case)

        if signed:
            def signs(t):
                a, b = sources(t, width, True, True)
                if a is None or a == 0 or b == 0:
                    return None
                return f"{'negative' if a < 0 else 'positive'}_{'negative' if b < 0 else 'positive'}"

            self.point(cg, "signs", ["positive_positive", "positive_negative", "negative_positive", "negative_negative"], signs)

        def remainder(t):
            a, b = sources(t, width, signed, signed)
            return None if a is None or b == 0 else "zero" if abs(a) % abs(b) == 0 else "non_zero"

        self.point(cg, "remainder", ["zero", "non_zero"], remainder)


for package in (Multiplication, Division):
    COVERPACKAGES.append(package())
