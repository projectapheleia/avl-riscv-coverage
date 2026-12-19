"""
"Zvbb" and "Zvbc" Extensions for Vector Bit-manipulation
========================================================

The vector bit manipulation instructions : and-not, the reversals of bits and bytes, the counts of
leading and trailing zeros and of ones, the rotates, the widening shift, and the carry-less multiply,
with the configuration they execute with and the values of their elements.

Specification
-------------

- *RISC-V Cryptography Extensions Volume II: Vector Instructions* : *Zvbb* (*Vector Basic
  Bit-manipulation*), *Zvbc* (*Vector Carryless Multiplication*), and the pages of each instruction
- Unprivileged ISA, *"V" Standard Extension for Vector Operations* : *Configuration-Setting
  Instructions*, *Vector Masking*, which the instructions follow

Requires
--------

- Zvbb or Zvbc for their covergroups. and-not, the reversals of bits in a byte and of bytes, and the
  rotates are also in Zvkb, which Zvbb includes
- The commit log (spike -l --log-commits), except for sew, lmul and mask

Coverage
--------

``ISA/Zvbb/<section>/<mnemonic>``, ``ISA/Zvbc/carry_less_multiply/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Section: *Zvbb*, *Zvbc*
:Instructions: logical : vandn.vv vandn.vx; reverse : vbrev.v vbrev8.v vrev8.v; count : vclz.v
 vctz.v vcpop.v; rotate : vrol.vv vrol.vx vror.vv vror.vx vror.vi; widening_shift : vwsll.vv
 vwsll.vx vwsll.vi; carry_less_multiply (Zvbc) : vclmul.vv vclmul.vx vclmulh.vv vclmulh.vx

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew
     - All
     - 8, 16, 32, 64; 8, 16, 32 for vwsll (twice SEW must fit); 64 for Zvbc
     - Each width of an element the instruction is legal with. The carry-less multiply is
       defined for 64 bits alone
   * - lmul, vl, tail, mask, inactive
     - All
     - As the vector coverage
     - The configuration the instruction executed with, and how it is masked. vwsll has no
       LMUL of 8, and the carry-less multiply no fractional LMUL
   * - vs2_elements, vs1_elements, rs1_value
     - The sources which are values
     - min, min_plus_one, minus_one, zero, one, max_minus_one, max
     - The extreme elements of each source, signed at SEW. The scalar of a .vx is sign extended
       where a register is narrower than SEW (RV32, SEW 64), so its extremes are those at XLEN
   * - result_elements
     - logical, reverse; carry_less_multiply
     - min, min_plus_one, minus_one, zero, one, max_minus_one, max; zero, non_zero
     - The extreme elements written. A carry-less product is zero or not : its extremes are
       not what the instruction singles out
   * - counts
     - count
     - zero, one, middle, sew_minus_one, sew
     - The counts written : of leading or trailing zeros, or of ones. sew is that of an element
       of all zeros (vclz, vctz) or of all ones (vcpop)
   * - amounts
     - rotate (.vv), widening_shift (.vv)
     - zero, one, middle, top, beyond
     - The amount of each element : top is SEW - 1 for a rotate and 2 SEW - 1 for vwsll, and
       beyond an amount past it, of which only the low bits are used
   * - amount
     - rotate and widening_shift, .vx and .vi
     - zero, one, middle, top, beyond
     - The same, of the scalar or immediate amount
   * - exception
     - All
     - none, illegal_instruction
     - Illegal with a SEW the instruction does not allow, or an LMUL vwsll does not
"""

from avl_riscv_coverage import COVERPACKAGES, ISA, VectorCoverPackage, extension_name, value_class, vector_type, xlen

EXTREMES = ["min", "min_plus_one", "minus_one", "zero", "one", "max_minus_one", "max"]
COUNTS = ["zero", "one", "middle", "sew_minus_one", "sew"]
AMOUNTS = ["zero", "one", "middle", "top", "beyond"]

SECTIONS = {
    "logical": ("vandn",),
    "reverse": ("vbrev", "vbrev8", "vrev8"),
    "count": ("vclz", "vctz", "vcpop"),
    "rotate": ("vrol", "vror"),
    "widening_shift": ("vwsll",),
    "carry_less_multiply": ("vclmul", "vclmulh"),
}


def section(mnemonic : str) -> str | None:
    op = mnemonic.split(".")[0]
    return next((s for s, ops in SECTIONS.items() if op in ops), None)


def extreme(value : int, width : int) -> str | None:
    c = value_class(value, width, True)
    return c if c in EXTREMES else None


def count(value : int, width : int) -> str:
    return "zero" if value == 0 else "one" if value == 1 else "sew" if value == width else "sew_minus_one" if value == width - 1 else "middle"


def amount(value : int | None, top : int) -> str | None:
    """Class of a shift or rotate amount against its largest, top"""
    if value is None:
        return None
    return "zero" if value == 0 else "one" if value == 1 else "beyond" if value > top else "top" if value == top else "middle"


class BitManipulation(VectorCoverPackage):

    def __init__(self, name : str) -> None:
        super().__init__(name, [k for k, v in ISA.items() if section(k) == name and extension_name(v.extension) in ("Zvbb", "Zvbc", "Zvkn", "Zvks")])

    def build(self, mnemonic, enc, cg):
        wide = self.name == "widening_shift"
        widths = [64] if self.name == "carry_less_multiply" else [8, 16, 32] if wide else [8, 16, 32, 64]
        # SEW over LMUL may not exceed ELEN (64) : an element of 64 bits has no fractional LMUL
        lmuls = (["m1", "m2", "m4", "m8"] if widths == [64] else ["mf8", "mf4", "mf2", "m1", "m2", "m4", "m8"])
        if wide:
            lmuls.remove("m8")
        self.setting(cg, widths, lmuls)
        self.masking(cg, enc)

        def configured(fn):
            def sampled(t):
                vt = vector_type(t)
                return None if vt is None or vt.vill else fn(t, vt)
            return sampled

        def top(vt):
            return (2 * vt.sew if wide else vt.sew) - 1

        shifts = self.name in ("rotate", "widening_shift")
        self.each(cg, "vs2_elements", EXTREMES, "vs2", lambda vt: vt.sew, extreme)
        if "vs1" in enc.operands:
            if shifts:
                # Only the low bits of the amount are used : log2 of SEW, or of 2 SEW for vwsll
                self.each(cg, "amounts", AMOUNTS, "vs1", lambda vt: vt.sew, lambda v, w: amount(v, 2 * w - 1 if wide else w - 1))
            else:
                self.each(cg, "vs1_elements", EXTREMES, "vs1", lambda vt: vt.sew, extreme)
        if "rs1" in enc.operands:
            if shifts:
                self.point(cg, "amount", AMOUNTS, configured(lambda t, vt: amount(t.src.get("rs1", None) if t.instr.operands["rs1"] else 0, top(vt))))
            else:
                # A register narrower than SEW (RV32, SEW 64) is sign extended : its extremes are those at its own width, as for V
                self.point(cg, "rs1_value", EXTREMES, configured(lambda t, vt: extreme(t.src.get("rs1", 0) if t.instr.operands["rs1"] else 0, min(vt.sew, xlen()))))
        immediate = next((n for n in enc.operands if n.startswith("zimm")), None)
        if immediate is not None:
            self.point(cg, "amount", AMOUNTS, configured(lambda t, vt: amount(t.instr.operands[immediate], top(vt))))

        if self.name == "count":
            self.each(cg, "counts", COUNTS, "vd", lambda vt: vt.sew, count, result=True)
        elif self.name == "carry_less_multiply":
            self.each(cg, "result_elements", ["zero", "non_zero"], "vd", lambda vt: vt.sew, lambda v, w: "non_zero" if v else "zero", result=True)
        elif not shifts:
            self.each(cg, "result_elements", EXTREMES, "vd", lambda vt: vt.sew, extreme, result=True)
        self.exception(cg, ["illegal_instruction"])


for name in SECTIONS:
    COVERPACKAGES.append(BitManipulation(name))
