"""
"F" and "D" Extensions for Floating-Point
=========================================

The rounding modes, operand classes, results and exception flags of every floating point
instruction. D repeats the sections of F for double precision, and is covered the same way.

Specification
-------------

- Unprivileged ISA, *"F" Extension for Single-Precision Floating-Point* : *Floating-Point
  Control and Status Register*, *NaN Generation and Propagation*, *Subnormal Arithmetic*,
  *Single-Precision Load and Store Instructions*, *Single-Precision Floating-Point Computational
  Instructions*, *Single-Precision Floating-Point Conversion and Move Instructions*, *Single-
  Precision Floating-Point Compare Instructions*, *Single-Precision Floating-Point Classify
  Instruction*
- Unprivileged ISA, *"D" Extension for Double-Precision Floating-Point* : the same sections, and
  *NaN Boxing of Narrower Values*

Requires
--------

- F, and D for the ``ISA/D`` covergroups
- The commit log (spike -l --log-commits), except for rounding_mode

Coverage
--------

``ISA/F/<section>/<mnemonic>``, ``ISA/D/<section>/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A floating point instruction : its rounding mode, the class of each operand and of the result
(zero, subnormal, infinity, NaN ...), and the exception flags it raises.

:Section: As each coverpoint
:Instructions: Every instruction of the extension, grouped by the section which defines it :
 load_store, computational, conversion_move, compare, classify. An instruction has the
 coverpoints which apply to it

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - rounding_mode
     - Instructions with a rounding mode
     - rne, rtz, rdn, rup, rmm, dyn
     - *Floating-Point Control and Status Register* : each static rounding mode of the rm field,
       and the dynamic rounding mode
   * - dynamic_rounding_mode
     - Instructions with a rounding mode
     - rne, rtz, rdn, rup, rmm, invalid
     - With dyn, each rounding mode held in frm. With an invalid one the instruction must raise
       an illegal instruction exception
   * - flags
     - Instructions which can raise a flag
     - none, and those of NX, UF, OF, DZ, NV the instruction can raise
     - *Floating-Point Control and Status Register* : each accrued exception has been raised by
       the instruction. Arithmetic can raise NV OF UF NX, division also DZ, square root NV NX,
       comparison and min / max NV, conversion to an integer NV NX
   * - fs1_class, fs2_class, fs3_class
     - All but fmv, loads and stores
     - negative_infinity, negative_normal, negative_subnormal, negative_zero, positive_zero,
       positive_subnormal, positive_normal, positive_infinity, signaling_nan, quiet_nan; and
       not_nan_boxed
     - *NaN Generation and Propagation*, *Subnormal Arithmetic* : each class of value as each
       source. not_nan_boxed, for a single-precision source when the registers are wider : *NaN
       Boxing of Narrower Values* - a value whose upper bits are not all ones must be treated as
       the canonical NaN
   * - result_class
     - Instructions with a floating point result, but fmv
     - negative_infinity, negative_normal, negative_subnormal, negative_zero, positive_zero,
       positive_subnormal, positive_normal, positive_infinity, signaling_nan, quiet_nan
     - Each class of result the instruction can produce. Not every class is reachable by every
       instruction
   * - signs
     - fsgnj fsgnjn fsgnjx
     - positive_positive, positive_negative, negative_positive, negative_negative
     - *Conversion and Move Instructions* : the sign of each source of the sign injection
       instructions
   * - special
     - fmin fmax
     - other, opposite_zeros, one_nan, both_nan
     - *Computational Instructions* : the cases the section defines - -0.0 is less than +0.0,
       one NaN gives the other operand, two give the canonical NaN
   * - result
     - fcvt to an integer
     - min, negative, minus_one, zero, one, positive, max (signed); zero, one, other, max
       (unsigned)
     - *Conversion and Move Instructions* : the integer result. Its extremes are the results the
       table of out-of-range conversions defines
   * - result
     - feq flt fle
     - false, true
     - *Compare Instructions* : the outcome of the comparison
   * - class
     - fclass
     - negative_infinity, negative_normal, negative_subnormal, negative_zero, positive_zero,
       positive_subnormal, positive_normal, positive_infinity, signaling_nan, quiet_nan
     - *Classify Instruction* : each bit of the result
   * - alignment
     - flw fsw fld fsd
     - aligned, offset_1 ... offset_<size - 1>
     - *Load and Store Instructions* : as the integer loads and stores
   * - exception
     - flw fsw fld fsd
     - none, address_misaligned, access_fault, page_fault
     - As the integer loads and stores

The log shows fflags after an instruction, so only a flag which was clear before the instruction
can be seen to be raised by it. A test covering flags must clear fflags first.
"""

from avl_riscv_coverage import (
    COVERPACKAGES,
    FP_CLASSES,
    FP_FLAGS,
    ISA,
    ROUNDING_MODES,
    InstructionCoverPackage,
    extension_name,
    flen,
    fp_class,
    modes,
    xlen,
)

FLEN = flen()

# Precision named in a mnemonic
PRECISION = {"s": 32, "d": 64}
INTEGER = {"w": (32, True), "wu": (32, False), "l": (64, True), "lu": (64, False)}

MEMORY = {"flw": 4, "fsw": 4, "fld": 8, "fsd": 8}

# Section of the chapter each instruction is defined in. Any other is a conversion or move
SECTIONS = {
    "load_store": ("flw", "fsw", "fld", "fsd"),
    "computational": ("fadd", "fsub", "fmul", "fdiv", "fsqrt", "fmin", "fmax", "fmadd", "fmsub", "fnmadd", "fnmsub"),
    "compare": ("feq", "flt", "fle"),
    "classify": ("fclass",),
}

NX, UF, OF, DZ, NV = (1 << i for i in range(5))

def can_raise(mnemonic : str) -> int:
    """
    Accrued exception flags an instruction can set

    :param mnemonic: Instruction
    :return: Mask of fflags
    """
    op, *formats = mnemonic.split(".")
    if op in ("fadd", "fsub", "fmul", "fmadd", "fmsub", "fnmadd", "fnmsub"):
        return NV | OF | UF | NX
    if op == "fdiv":
        return NV | DZ | OF | UF | NX
    if op == "fsqrt":
        return NV | NX
    if op in ("fmin", "fmax", "feq", "flt", "fle"):
        return NV
    if op == "fcvt":
        dst, src = formats
        if dst in INTEGER:
            return NV | NX
        if src in INTEGER:
            # Exact when every integer is representable
            return NX if INTEGER[src][0] > (24 if dst == "s" else 53) else 0
        return NV | OF | UF | NX if (dst, src) == ("s", "d") else NV
    return 0


class FloatingPoint(InstructionCoverPackage):

    def __init__(self, extension : str) -> None:
        # Sections in the order of the specification
        order = list(SECTIONS) + ["conversion_move"]
        order.insert(2, order.pop())
        super().__init__(extension, sorted((k for k, v in ISA.items() if v.extension == extension), key=lambda k: order.index(self.section(k))))

    @staticmethod
    def section(mnemonic):
        op = mnemonic.split(".")[0]
        return next((s for s, ops in SECTIONS.items() if op in ops), "conversion_move")

    def path(self, mnemonic):
        # Grouped by the section of the specification
        return f"ISA/{extension_name(ISA[mnemonic].extension)}/{self.section(mnemonic)}/{mnemonic}"

    def build(self, mnemonic, enc, cg):
        if mnemonic in MEMORY:
            size = MEMORY[mnemonic]
            self.alignment(cg, size)
            self.exception(cg, ["address_misaligned", "access_fault"] + (["page_fault"] if "S" in modes() else []))
            return

        # fadd.s : one format. fcvt.d.s / fmv.x.w : destination then source
        op, *formats = mnemonic.split(".")
        dst, src = (formats[0], formats[-1])
        src_width = PRECISION.get(src, 32 if src == "w" else None)
        dst_width = PRECISION.get(dst, 32 if dst == "w" else None)

        if "rm" in enc.operands:
            self.point(cg, "rounding_mode", ROUNDING_MODES + ["dyn"], lambda t: "dyn" if t.instr.operands["rm"] == 7 else ROUNDING_MODES[t.instr.operands["rm"]])
            self.point(cg, "dynamic_rounding_mode", ROUNDING_MODES + ["invalid"],
                       lambda t: None if t.instr.operands["rm"] != 7 or t.frm is None else ROUNDING_MODES[t.frm] if t.frm < 5 else "invalid")

        # fmv moves bits, whatever they are
        if op != "fmv":
            for name in ("fs1", "fs2", "fs3"):
                if name in enc.operands:
                    self.point(cg, f"{name}_class", FP_CLASSES + (["not_nan_boxed"] if FLEN > src_width else []),
                               lambda t, name=name: fp_class(t.src.get(name, None), src_width, FLEN))
            if "fd" in enc.operands:
                self.point(cg, "result_class", FP_CLASSES, lambda t: fp_class(t.dst.get("fd", None), dst_width))

        if can_raise(mnemonic):
            mask = can_raise(mnemonic)
            self.flags(cg, "flags", [f if mask >> i & 1 else None for i, f in enumerate(FP_FLAGS)], lambda t: t.fflags)

        if op in ("fsgnj", "fsgnjn", "fsgnjx"):
            def signs(t):
                if "fs1" not in t.src or "fs2" not in t.src:
                    return None
                a, b = t.src["fs1"] >> (src_width - 1) & 1, t.src["fs2"] >> (src_width - 1) & 1
                return f"{'negative' if a else 'positive'}_{'negative' if b else 'positive'}"

            self.point(cg, "signs", ["positive_positive", "positive_negative", "negative_positive", "negative_negative"], signs)

        if op in ("fmin", "fmax"):
            def special(t):
                a, b = fp_class(t.src.get("fs1", None), src_width, FLEN), fp_class(t.src.get("fs2", None), src_width, FLEN)
                if a is None or b is None:
                    return None
                nans = sum(1 for c in (a, b) if c.endswith("nan") or c == "not_nan_boxed")
                if nans:
                    return "one_nan" if nans == 1 else "both_nan"
                return "opposite_zeros" if {a, b} == {"negative_zero", "positive_zero"} else "other"

            self.point(cg, "special", ["other", "opposite_zeros", "one_nan", "both_nan"], special)

        if op == "fcvt" and dst in INTEGER:
            width, signed = INTEGER[dst]
            self.value(cg, "result", width, lambda t: t.dst.get("rd", None), signed)

        if op in ("feq", "flt", "fle"):
            self.point(cg, "result", ["false", "true"], lambda t: None if "rd" not in t.dst else "true" if t.dst["rd"] else "false")

        if op == "fclass":
            self.point(cg, "class", FP_CLASSES, lambda t: None if t.dst.get("rd", 0) == 0 else FP_CLASSES[t.dst["rd"].bit_length() - 1])


# The RV64 conversions of an extension are part of it
for extension in ("F", "D"):
    if FLEN is not None and xlen() and any(v.extension == extension for v in ISA.values()):
        COVERPACKAGES.append(FloatingPoint(extension))
