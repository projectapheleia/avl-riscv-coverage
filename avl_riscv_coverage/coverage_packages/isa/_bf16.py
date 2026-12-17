"""
"Zfbfmin", "Zvfbfmin" and "Zvfbfwma" Extensions for BFloat16
============================================================

The conversions between BFloat16 and single precision, scalar and vector, and the widening
multiply-add of BFloat16 values. BFloat16 has the 8 bits of exponent of single precision and 7 bits
of fraction : it has the range of single precision and much less precision.

Specification
-------------

- Unprivileged ISA, *"BF16" Extensions for BFloat16-precision Floating-Point* : *Zfbfmin*,
  *Zvfbfmin*, *Zvfbfwma*
- Unprivileged ISA, *"F" Extension for Single-Precision Floating-Point* : *NaN Generation and
  Propagation*, *NaN Boxing of Narrower Values*, which BFloat16 follows

Requires
--------

- Zfbfmin, Zvfbfmin or Zvfbfwma for their covergroups
- The commit log (spike -l --log-commits), except for rounding_mode, sew, lmul and mask

Coverage
--------

``ISA/Zfbfmin/conversion/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A conversion between BFloat16 and single precision. The BFloat16 value is in the lower 16 bits of a
floating point register, NaN boxed.

:Section: *Zfbfmin*
:Instructions: fcvt.bf16.s fcvt.s.bf16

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
     - As the F and D coverage. fcvt.s.bf16 is exact, but its rm field is still decoded
   * - fs1_class
     - All
     - negative_infinity ... quiet_nan, and not_nan_boxed
     - Each class of the source : single precision for fcvt.bf16.s, BFloat16 for fcvt.s.bf16
   * - result_class
     - All
     - negative_infinity ... positive_infinity, quiet_nan
     - Each class of the result. A NaN is made canonical, so a signaling NaN is never a result
   * - flags
     - All
     - none, NV, OF, UF, NX (fcvt.bf16.s); none, NV (fcvt.s.bf16)
     - Narrowing raises each : invalid for a signaling NaN, overflow past the largest
       BFloat16, underflow for a tiny inexact result, inexact. Widening is exact, and raises
       invalid for a signaling NaN only
   * - exception
     - All
     - none, illegal_instruction
     - Illegal with the floating point state off, a reserved rounding mode, or the dynamic mode
       and frm not valid

``ISA/Zvfbfmin/conversion/<mnemonic>``, ``ISA/Zvfbfwma/multiply_add/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The vector conversions, and the widening multiply-add of BFloat16 elements into single precision.
Only SEW of 16 is legal : the BFloat16 elements.

:Section: *Zvfbfmin*, *Zvfbfwma*
:Instructions: vfncvtbf16.f.f.w vfwcvtbf16.f.f.v; vfwmaccbf16.vv vfwmaccbf16.vf

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew
     - All
     - 16, other
     - The width of an element. Any other is illegal
   * - lmul, vl, tail, mask, inactive
     - All
     - As the vector coverage
     - The configuration the instruction executed with, and how it is masked. A widening
       instruction has no LMUL of 8
   * - rounding_mode
     - vfncvtbf16.f.f.w vfwmaccbf16
     - rne, rtz, rdn, rup, rmm, invalid
     - The rounding mode in frm. With one which is not valid the instruction is illegal
   * - vs2_classes, vs1_classes, fs1_class
     - The sources
     - negative_infinity ... quiet_nan; and not_nan_boxed for fs1
     - Each class among the active elements of each source : single precision for the
       narrowing conversion, BFloat16 otherwise
   * - result_classes
     - All
     - negative_infinity ... positive_infinity, quiet_nan
     - Each class among the elements written
   * - flags
     - All
     - none, NV, OF, UF, NX (vfncvtbf16.f.f.w, vfwmaccbf16); none, NV (vfwcvtbf16.f.f.v)
     - As the scalar conversions; the multiply-add rounds once
   * - exception
     - All
     - none, illegal_instruction
     - Illegal with a SEW other than 16, an LMUL the widening does not allow, or frm not valid
"""


from avl_riscv_coverage import (
    COVERPACKAGES,
    FP_CLASSES,
    FP_FLAGS,
    ISA,
    ROUNDING_MODES,
    FloatingPointCoverPackage,
    VectorCoverPackage,
    extension_name,
    flen,
    fp_class,
    vector_type,
)

NX, UF, OF, DZ, NV = (1 << i for i in range(5))
NO_SNAN = [c for c in FP_CLASSES if c != "signaling_nan"]
# A widening instruction has a destination of twice the group : no LMUL of 8, nor a fraction an element of 16 bits cannot fill
WIDENING_LMULS = ["mf4", "mf2", "m1", "m2", "m4"]


def bf16(value, width):
    return fp_class(value, 16, bfloat=True)


def single(value, width):
    return fp_class(value, 32)


class Conversion(FloatingPointCoverPackage):

    def __init__(self) -> None:
        super().__init__("conversion", ["fcvt.bf16.s", "fcvt.s.bf16"])

    def build(self, mnemonic, enc, cg):
        narrowing = mnemonic == "fcvt.bf16.s"
        registers = flen()
        self.rounding(cg, enc)
        self.point(cg, "fs1_class", FP_CLASSES + ["not_nan_boxed"] if registers > (32 if narrowing else 16) else FP_CLASSES,
                   lambda t: fp_class(t.src.get("fs1", None), 32, registers) if narrowing else fp_class(t.src.get("fs1", None), 16, registers, bfloat=True))
        self.point(cg, "result_class", NO_SNAN,
                   lambda t: fp_class(t.dst.get("fd", None), 16, bfloat=True) if narrowing else fp_class(t.dst.get("fd", None), 32))
        self.raised(cg, NV | OF | UF | NX if narrowing else NV)
        self.exception(cg, ["illegal_instruction"])


class Vector(VectorCoverPackage):

    def __init__(self, name, mnemonics) -> None:
        super().__init__(name, mnemonics)

    def path(self, mnemonic):
        return f"ISA/{extension_name(ISA[mnemonic].extension)}/{self.name}/{mnemonic}"

    def build(self, mnemonic, enc, cg):
        def configured(fn):
            def sampled(t):
                vt = vector_type(t)
                return None if vt is None or vt.vill else fn(t, vt)
            return sampled

        self.point(cg, "sew", ["16", "other"], configured(lambda t, vt: "16" if vt.sew == 16 else "other"))
        self.setting(cg, None, WIDENING_LMULS)
        self.masking(cg, enc)

        narrowing = mnemonic.startswith("vfncvt")
        if not mnemonic.startswith("vfwcvt"):
            self.point(cg, "rounding_mode", ROUNDING_MODES + ["invalid"], lambda t: None if t.frm is None else ROUNDING_MODES[t.frm] if t.frm < 5 else "invalid")

        legal = configured(lambda t, vt: vt.sew == 16)
        if narrowing:
            self.each(cg, "vs2_classes", FP_CLASSES, "vs2", lambda vt: 32, lambda v, w: single(v, w))
        else:
            self.each(cg, "vs2_classes", FP_CLASSES, "vs2", lambda vt: 16, lambda v, w: bf16(v, w))
        if "vs1" in enc.operands:
            self.each(cg, "vs1_classes", FP_CLASSES, "vs1", lambda vt: 16, lambda v, w: bf16(v, w))
        if "fs1" in enc.operands:
            registers = flen()
            self.point(cg, "fs1_class", FP_CLASSES + ["not_nan_boxed"],
                       lambda t: fp_class(t.src.get("fs1", None), 16, registers, bfloat=True) if legal(t) else None)

        if narrowing:
            self.each(cg, "result_classes", NO_SNAN, "vd", lambda vt: 16, lambda v, w: bf16(v, w), result=True)
        else:
            self.each(cg, "result_classes", NO_SNAN, "vd", lambda vt: 32, lambda v, w: single(v, w), result=True)

        mask = NV if mnemonic.startswith("vfwcvt") else NV | OF | UF | NX
        self.flags(cg, "flags", [f if mask >> i & 1 else None for i, f in enumerate(FP_FLAGS)], lambda t: t.fflags if t.committed else None)
        self.exception(cg, ["illegal_instruction"])


for package in (Conversion(), Vector("conversion", ["vfncvtbf16.f.f.w", "vfwcvtbf16.f.f.v"]), Vector("multiply_add", ["vfwmaccbf16.vv", "vfwmaccbf16.vf"])):
    COVERPACKAGES.append(package)

