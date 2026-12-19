"""
"Zfa" Extension for Additional Floating-Point Instructions
==========================================================

The instructions Zfa adds to each floating point format : constants, minimum and maximum which
do not hide a NaN, rounding to an integer without leaving the format, the conversion JavaScript
needs, moves of a value wider than an integer register, and comparisons which are quiet.

Specification
-------------

- Unprivileged ISA, *"Zfa" Extension for Additional Floating-Point Instructions* :
  *Load-Immediate Instructions*, *Minimum and Maximum Instructions*, *Round-to-Integer
  Instructions*, *Modular Convert-to-Integer Instruction*, *Move Instructions*, *Comparison
  Instructions*

Requires
--------

- Zfa and F. The double precision instructions need D, the half precision ones Zfh
- The commit log (spike -l --log-commits), except for rounding_mode

Coverage
--------

Every covergroup has the coverpoint ``exception`` (none, illegal_instruction), as the F and D
coverage : an instruction is illegal with the floating point state off (mstatus.FS), with a
reserved rounding mode, or with the dynamic rounding mode and frm not valid.

``ISA/Zfa/load_immediate/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A constant from a table of 32. Which constant is the operand of the instruction, so every entry
of the table is a bin of ``ISA/Zfa/operands/<mnemonic>``.

:Section: *Load-Immediate Instructions*
:Instructions: fli.s; D : fli.d; Zfh : fli.h; Q : fli.q

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - result_class
     - All
     - negative_normal, positive_normal, positive_infinity, quiet_nan; fli.h : and
       positive_subnormal
     - Each class of constant the table holds : -1.0, the positive values, infinity and the
       canonical NaN. Two of the smallest (2\\ :sup:`-16` and 2\\ :sup:`-15`) are subnormal in half
       precision

``ISA/Zfa/minimum_maximum/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The minimum and maximum of IEEE 754-2019 : as fmin and fmax, but the result is NaN if either
operand is.

:Section: *Minimum and Maximum Instructions*
:Instructions: fminm fmaxm, .s; D : .d; Zfh : .h; Q : .q

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - special
     - All
     - other, opposite_zeros, one_nan, both_nan
     - The cases the section defines : -0.0 is less than +0.0, and a NaN in either operand
       gives the canonical NaN. one_nan is the case which differs from fmin and fmax, which
       give the other operand
   * - fs1_class, fs2_class
     - All
     - negative_infinity ... quiet_nan; and not_nan_boxed
     - Each class of value as each source, as the F and D coverage
   * - fs1_classXfs2_class
     - All
     - Each class of fs1 with each class of fs2
     - As the F and D coverage : a NaN against each value, and the two zeros
   * - result_class
     - All
     - negative_infinity ... quiet_nan, without signaling_nan
     - Each class of result. A NaN which is given is the canonical NaN, which is quiet
   * - flags
     - All
     - none, NV
     - Invalid operation is raised by a signaling NaN, and by nothing else

``ISA/Zfa/round_to_integer/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Rounding to an integer which stays in the floating point format, so has no range to exceed.

:Section: *Round-to-Integer Instructions*
:Instructions: fround froundnx, .s; D : .d; Zfh : .h; Q : .q

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - rounding_mode, dynamic_rounding_mode
     - All
     - rne, rtz, rdn, rup, rmm, dyn, reserved; rne, rtz, rdn, rup, rmm, invalid
     - As the F and D coverage : the direction is that of the rm field
   * - value
     - All
     - integral, fractional
     - The operand is an integer already, and is unchanged, or has a fraction to round
   * - fs1_class
     - All
     - negative_infinity ... quiet_nan; and not_nan_boxed
     - Each class of operand. Zeros and infinities are unchanged, and keep their sign
   * - result_class
     - All
     - negative_infinity, negative_normal, negative_zero, positive_zero, positive_normal,
       positive_infinity, quiet_nan
     - Each class of result : an integer is not subnormal. negative_zero is also the result of
       rounding a small negative value towards zero
   * - flags
     - All
     - none, NV; froundnx : and NX
     - Invalid operation for a signaling NaN. Inexact is raised only by froundnx, when the
       result differs from the operand : it is the only difference between the two instructions

``ISA/Zfa/modular_convert/fcvtmod.w.d``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Conversion of a double to a signed word as JavaScript defines it : rounded towards zero, and a
value out of range is not saturated - the result is its low 32 bits.

:Section: *Modular Convert-to-Integer Instruction*
:Instructions: fcvtmod.w.d (D)

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - case
     - All
     - exact, inexact, modular, non_finite
     - What the conversion had to do : an integer in range, a fraction discarded, a value
       beyond the range of a word (the result is modulo 2\\ :sup:`32`, where fcvt.w.d saturates),
       or an infinity or NaN (the result is zero)
   * - fs1_class
     - All
     - negative_infinity ... quiet_nan
     - Each class of operand
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the word
   * - flags
     - All
     - none, NX, NV
     - The flags are those of fcvt.w.d : invalid operation when the value is out of range or
       not finite, inexact when a fraction is discarded

``ISA/Zfa/move/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Moves of a floating point value which is wider than an integer register : its upper half, and
a pair of integer registers into it.

:Section: *Move Instructions*
:Instructions: RV32 with D : fmvh.x.d fmvp.d.x; RV64 with Q : fmvh.x.q fmvp.q.x

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - result
     - fmvh.x.d
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The upper half of the value : its sign, exponent and the top of its fraction
   * - fs1_class
     - fmvh.x.d
     - negative_infinity ... quiet_nan
     - Each class of value. The bits are moved unchanged, whatever they are
   * - result_class
     - fmvp.d.x
     - negative_infinity ... quiet_nan
     - Each class of value made from the pair. No value is made canonical
   * - registers
     - fmvp.d.x
     - different, same
     - Both halves come from the same register

``ISA/Zfa/comparison/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Less than, and less than or equal, as quiet comparisons : flt and fle raise invalid operation
for any NaN, these only for a signaling NaN.

:Section: *Comparison Instructions*
:Instructions: fleq fltq, .s; D : .d; Zfh : .h; Q : .q

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - operands
     - All
     - ordered, quiet_nan, signaling_nan
     - Whether the operands can be compared. quiet_nan (and no signaling NaN) is the case
       which differs from flt and fle : the result is false and no flag is raised
   * - result
     - All
     - false, true
     - The outcome of the comparison
   * - fs1_class, fs2_class
     - All
     - negative_infinity ... quiet_nan; and not_nan_boxed
     - Each class of value as each source
   * - fs1_classXfs2_class
     - All
     - Each class of fs1 with each class of fs2
     - As the F and D coverage : each value against a quiet and a signaling NaN, and against
       each other value
   * - flags
     - All
     - none, NV
     - Invalid operation is raised by a signaling NaN, and by nothing else

The log shows fflags after an instruction, so only a flag which was clear before the instruction
can be seen to be raised by it. A test covering flags must clear fflags first.
"""

import struct

from avl_riscv_coverage import COVERPACKAGES, FP_CLASSES, FP_PRECISIONS, ISA, FloatingPointCoverPackage, describe, extension_name, flen, fp_class

FLEN = flen()

SECTIONS = {
    "load_immediate": ("fli",),
    "minimum_maximum": ("fminm", "fmaxm"),
    "round_to_integer": ("fround", "froundnx"),
    "modular_convert": ("fcvtmod",),
    "move": ("fmvh", "fmvp"),
    "comparison": ("fleq", "fltq"),
}

NX, NV = 1 << 0, 1 << 4

_UNPACK_ = {16: "<e", 32: "<f", 64: "<d"}


def number(bits : int | None, width : int) -> float | None:
    """The value of a floating point register, as a number (which may be an infinity or a NaN). None if it is not known or not NaN boxed"""
    if bits is None or (FLEN > width and bits >> width != (1 << (FLEN - width)) - 1):
        return None
    return struct.unpack(_UNPACK_[width], (bits & ((1 << width) - 1)).to_bytes(width // 8, "little"))[0]


def finite(value : float) -> bool:
    return value == value and abs(value) != float("inf")


class Additional(FloatingPointCoverPackage):

    def __init__(self) -> None:
        mnemonics = [k for k, v in ISA.items() if extension_name(v.extension) == "Zfa" and self.section(k) is not None]
        super().__init__("Zfa", sorted(mnemonics, key=lambda k: list(SECTIONS).index(self.section(k))))

    @staticmethod
    def section(mnemonic):
        op = mnemonic.split(".")[0]
        return next((s for s, ops in SECTIONS.items() if op in ops), None)

    def path(self, mnemonic):
        return f"ISA/Zfa/{self.section(mnemonic)}/{mnemonic}"

    def build(self, mnemonic, enc, cg):
        # fli.s : one format. fcvtmod.w.d / fmvh.x.d / fmvp.d.x : destination then source
        op, *formats = mnemonic.split(".")
        width = FP_PRECISIONS[formats[0] if formats[0] in FP_PRECISIONS else formats[-1]]

        self.exception(cg, ["illegal_instruction"])

        if op == "fli":
            self.result_class(cg, width, ["negative_normal"] + (["positive_subnormal"] if width == 16 else []) + ["positive_normal", "positive_infinity", "quiet_nan"])

        if op in ("fminm", "fmaxm"):
            self.special(cg, width)
            self.operand_classes(cg, enc, width, cross=True)
            self.result_class(cg, width, [c for c in FP_CLASSES if c != "signaling_nan"])
            self.raised(cg, NV)

        if op in ("fround", "froundnx"):
            def value(t):
                v = number(t.src.get("fs1", None), width)
                return None if v is None or not finite(v) else "integral" if v == int(v) else "fractional"

            self.rounding(cg, enc)
            self.point(cg, "value", ["integral", "fractional"], value)
            self.operand_classes(cg, enc, width)
            self.result_class(cg, width, [c for c in FP_CLASSES if "subnormal" not in c and c != "signaling_nan"])
            self.raised(cg, NV | (NX if op == "froundnx" else 0))

        if op == "fcvtmod":
            def case(t):
                v = number(t.src.get("fs1", None), width)
                if v is None:
                    return None
                if not finite(v):
                    return "non_finite"
                if not -(1 << 31) <= int(v) < 1 << 31:
                    return "modular"
                return "exact" if v == int(v) else "inexact"

            self.point(cg, "case", ["exact", "inexact", "modular", "non_finite"], case)
            self.operand_classes(cg, enc, width)
            self.value(cg, "result", 32, lambda t: t.dst.get("rd", None))
            self.raised(cg, NV | NX)

        if op == "fmvh":
            # The upper half of a double in RV32, or of a quad in RV64
            self.value(cg, "result", width // 2, lambda t: t.dst.get("rd", None))
            self.operand_classes(cg, enc, width)

        if op == "fmvp":
            self.result_class(cg, width)
            self.registers(cg, enc, ["rs1", "rs2"])

        if op in ("fleq", "fltq"):
            def operands(t):
                classes = [fp_class(t.src.get(name, None), width, FLEN) for name in ("fs1", "fs2")]
                if None in classes:
                    return None
                if "signaling_nan" in classes:
                    return "signaling_nan"
                return "quiet_nan" if "quiet_nan" in classes or "not_nan_boxed" in classes else "ordered"

            self.point(cg, "operands", ["ordered", "quiet_nan", "signaling_nan"], operands)
            self.point(cg, "result", ["false", "true"], lambda t: None if "rd" not in t.dst else "true" if t.dst["rd"] else "false")
            self.operand_classes(cg, enc, width, cross=True)
            self.raised(cg, NV)


if FLEN is not None and any(extension_name(v.extension) == "Zfa" for v in ISA.values()):
    COVERPACKAGES.append(Additional())
    describe("ISA/Zfa", "Additional floating point instructions, for each format the processor has : constants, minimum and maximum which give NaN for a NaN, rounding to an "
                        "integer, the modular conversion to a word, moves of the halves of a wide value, and quiet comparisons. The instructions executed, their operands, "
                        "and what each does.")
