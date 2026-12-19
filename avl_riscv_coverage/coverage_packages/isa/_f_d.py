"""
"F" and "D" Extensions for Floating-Point
=========================================

The rounding modes, operand classes, results and exception flags of every floating point
instruction. D repeats the sections of F for double precision, Q for quad precision and Zfh for
half precision : they are covered the same way.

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
- Unprivileged ISA, *"Q" Extension for Quad-Precision Floating-Point* : the same sections
- Unprivileged ISA, *"Zfinx", "Zdinx", "Zhinx", "Zhinxmin" Extensions for Floating-Point in Integer
  Registers* : the same instructions, on the integer registers
- Unprivileged ISA, *"Zfh" and "Zfhmin" Extensions for Half-Precision Floating-Point* : the same
  sections, and *"Zfhmin" Standard Extension for Minimal Half-Precision Floating-Point*

Requires
--------

- F, and D for the ``ISA/D`` covergroups, Q for ``ISA/Q``
- Zfinx, Zdinx, Zhinxmin or Zhinx in place of F, D, Zfhmin or Zfh, for the instructions on the
  integer registers : ``ISA/Zfinx`` ...
- Zfh for half precision. Zfhmin is the part of it which only loads, stores, moves and converts
  half precision values : those instructions are ``ISA/Zfhmin``, with or without the rest of Zfh
  (``ISA/Zfh``)
- The commit log (spike -l --log-commits), except for rounding_mode

Coverage
--------

``ISA/F/<section>/<mnemonic>``, ``ISA/D/<section>/<mnemonic>``, ``ISA/Q/<section>/<mnemonic>``, ``ISA/Zfh/<section>/<mnemonic>``, ``ISA/Zfhmin/<section>/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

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
     - rne, rtz, rdn, rup, rmm, dyn, reserved
     - *Floating-Point Control and Status Register* : each static rounding mode of the rm field,
       and the dynamic rounding mode. reserved : the encodings 5 and 6 of the field, with which
       the instruction must raise an illegal instruction exception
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
       comparison and min / max NV, conversion to an integer NV NX, conversion to a narrower
       format NV OF UF NX, and of an integer to half precision OF NX : it has integers beyond
       its range
   * - fs1_class, fs2_class, fs3_class
     - All but fmv, loads and stores
     - negative_infinity, negative_normal, negative_subnormal, negative_zero, positive_zero,
       positive_subnormal, positive_normal, positive_infinity, signaling_nan, quiet_nan; and
       not_nan_boxed
     - *NaN Generation and Propagation*, *Subnormal Arithmetic* : each class of value as each
       source. not_nan_boxed, for a source narrower than the registers : *NaN Boxing of Narrower
       Values* - a value whose upper bits are not all ones must be treated as the canonical NaN
   * - fs1_classXfs2_class; fs1_classXfs3_class, fs2_classXfs3_class
     - fadd fsub fmul fdiv fmin fmax feq flt fle; and the fused multiply-adds, which cross
       each pair of their three sources
     - Each class of one source with each class of the other, "<class of the first>, <class
       of the second>" : 100 bins, or 121 with not_nan_boxed
     - *NaN Generation and Propagation*, *Subnormal Arithmetic* : the result of these
       instructions depends on the classes of the sources together - 0 x inf and inf - inf are
       invalid, x / 0 divides by zero, a subnormal is the smaller or larger, a NaN against each
       value. A fused multiply-add is crossed by pairs, not as a cube of 1,000 bins : fs1 and
       fs2 give the product, and each with fs3 the sum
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
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max (signed); zero, one, other, max_minus_one, max
       (unsigned)
     - *Conversion and Move Instructions* : the integer result. Its extremes are the results the
       table of out-of-range conversions defines. min_plus_one and max_minus_one, odd and of one bit
       less than the integer, are only from a format with that many bits of significand : a double
       converted to a word, and a quad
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
     - flw fsw fld fsd flq fsq flh fsh
     - aligned, offset_1 ... offset_<size - 1>
     - *Load and Store Instructions* : as the integer loads and stores
   * - exception
     - flw fsw fld fsd flq fsq flh fsh
     - none, illegal_instruction, address_misaligned, access_fault, page_fault
     - As the integer loads and stores; and illegal as every other instruction is
   * - exception
     - All but loads and stores
     - none, illegal_instruction
     - *Machine Status (mstatus and mstatush) Registers* : with the floating point state off
       (mstatus.FS) every instruction of the extension is illegal. So is one with a reserved
       rounding mode, or with the dynamic rounding mode and frm not valid

The log shows fflags after an instruction, so only a flag which was clear before the instruction
can be seen to be raised by it. A test covering flags must clear fflags first.

``ISA/Zfinx/<section>/<mnemonic>``, ``ISA/Zdinx/<section>/<mnemonic>``, ``ISA/Zhinxmin/<section>/<mnemonic>``, ``ISA/Zhinx/<section>/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The floating point instructions on the integer registers : with Zfinx, Zdinx, Zhinxmin or Zhinx the
same instructions take their operands from the integer registers, and are covered the same way,
with the coverpoints above. They have no loads, stores or
moves, and a value is not NaN boxed, so a source has no not_nan_boxed bin. mstatus.FS is zero and
does not apply : only an instruction with a rounding mode has the exception coverpoint. In RV32 a
double of Zdinx is a pair of registers, which the trace does not give as one value : the classes of
its sources and result, signs and special are not covered there.
"""

from avl_riscv_coverage import (
    COVERPACKAGES,
    FP_CLASSES,
    FP_PRECISIONS,
    ISA,
    SIGNED_CLASSES,
    UNSIGNED_CLASSES,
    FloatingPointCoverPackage,
    describe,
    extension_name,
    flen,
    modes,
    value_class,
    xlen,
)

FLEN = flen()

INTEGER = {"w": (32, True), "wu": (32, False), "l": (64, True), "lu": (64, False)}

MEMORY = {"flh": 2, "fsh": 2, "flw": 4, "fsw": 4, "fld": 8, "fsd": 8, "flq": 16, "fsq": 16}

# Bits of the significand of each format : an integer with no more is converted exactly
SIGNIFICAND = {"h": 11, "s": 24, "d": 53, "q": 113}

# Section of the chapter each instruction is defined in. Any other is a conversion or move
SECTIONS = {
    "load_store": ("flh", "fsh", "flw", "fsw", "fld", "fsd", "flq", "fsq"),
    "computational": ("fadd", "fsub", "fmul", "fdiv", "fsqrt", "fmin", "fmax", "fmadd", "fmsub", "fnmadd", "fnmsub"),
    "compare": ("feq", "flt", "fle"),
    "classify": ("fclass",),
}

# Instructions whose sources are crossed by class : the result depends on the class of each
CROSSED = ("fadd", "fsub", "fmul", "fdiv", "fmin", "fmax", "fmadd", "fmsub", "fnmadd", "fnmsub", "feq", "flt", "fle")

# The extensions covered, in the order of the report : those of the integer registers last
EXTENSIONS = ["F", "D", "Q", "Zfhmin", "Zfh", "Zfinx", "Zdinx", "Zhinxmin", "Zhinx"]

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
            # Exact when every integer is representable. Half precision has integers beyond its range
            return (NX if INTEGER[src][0] > SIGNIFICAND[dst] else 0) | (OF if dst == "h" else 0)
        return NV | OF | UF | NX if FP_PRECISIONS[dst] < FP_PRECISIONS[src] else NV
    return 0


class FloatingPoint(FloatingPointCoverPackage):

    def __init__(self, extension : str) -> None:
        # Sections in the order of the specification
        order = list(SECTIONS) + ["conversion_move"]
        order.insert(2, order.pop())
        super().__init__(extension, sorted((k for k, v in ISA.items() if extension_name(v.extension) == extension), key=lambda k: order.index(self.section(k))))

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
            self.exception(cg, ["illegal_instruction", "address_misaligned", "access_fault"] + (["page_fault"] if "S" in modes() else []))
            return

        # fadd.s : one format. fcvt.d.s / fmv.x.w : destination then source
        op, *formats = mnemonic.split(".")
        dst, src = (formats[0], formats[-1])
        src_width = FP_PRECISIONS.get(src, 32 if src == "w" else None)
        dst_width = FP_PRECISIONS.get(dst, 32 if dst == "w" else None)

        self.rounding(cg, enc)

        # On the integer registers (Zfinx ...) a value is not NaN boxed. A double of Zdinx in RV32 is a
        # pair of registers, which the trace does not give as one value : its classes are not known
        inx = all(o.kind == "x" for o in enc.operands.values() if o.name[:2] in ("fs", "fd"))
        paired = inx and xlen() == 32 and "d" in formats

        # fmv moves bits, whatever they are
        if op != "fmv" and not paired:
            self.operand_classes(cg, enc, src_width, op in CROSSED)
            if "fd" in enc.operands:
                self.result_class(cg, dst_width)

        self.raised(cg, can_raise(mnemonic))
        # On the integer registers there is no floating point state to be off : only a rounding mode makes an instruction illegal
        if not inx or "rm" in enc.operands:
            self.exception(cg, ["illegal_instruction"])

        if op in ("fsgnj", "fsgnjn", "fsgnjx") and not paired:
            def signs(t):
                if "fs1" not in t.src or "fs2" not in t.src:
                    return None
                a, b = t.src["fs1"] >> (src_width - 1) & 1, t.src["fs2"] >> (src_width - 1) & 1
                return f"{'negative' if a else 'positive'}_{'negative' if b else 'positive'}"

            self.point(cg, "signs", ["positive_positive", "positive_negative", "negative_positive", "negative_negative"], signs)

        if op in ("fmin", "fmax") and not paired:
            self.special(cg, src_width, boxed=not inx)

        if op == "fcvt" and dst in INTEGER:
            # A converted integer is a value of the source format. One from an extreme, odd and of width - 1
            # bits, needs that many bits of significand : a double has them for a word, a quad for either
            width, signed = INTEGER[dst]
            near = SIGNIFICAND[src] >= width - 1
            classes = [c for c in (SIGNED_CLASSES if signed else UNSIGNED_CLASSES) if near or c not in ("min_plus_one", "max_minus_one")]
            self.point(cg, "result", classes, lambda t: value_class(t.dst.get("rd", None), width, signed))

        if op in ("feq", "flt", "fle"):
            self.point(cg, "result", ["false", "true"], lambda t: None if "rd" not in t.dst else "true" if t.dst["rd"] else "false")

        if op == "fclass":
            self.point(cg, "class", FP_CLASSES, lambda t: None if t.dst.get("rd", 0) == 0 else FP_CLASSES[t.dst["rd"].bit_length() - 1])


# The RV64 conversions of an extension are part of it
for extension in EXTENSIONS:
    if (FLEN is not None or extension.endswith("inx") or extension == "Zhinxmin") and any(extension_name(v.extension) == extension for v in ISA.values()):
        COVERPACKAGES.append(FloatingPoint(extension))
        if extension == "Zfhmin":
            describe("ISA/Zfhmin", "The part of Zfh which every processor with half precision has : loads, stores, moves, and conversions to and from the other formats. "
                                   "The instructions executed, their operands, and what each does.")
        elif extension == "Zfh":
            describe("ISA/Zfh", "Half precision floating point : arithmetic, comparison and classification, and conversions to and from integers. The instructions which only move "
                                "and convert half precision values are Zfhmin. The instructions executed, their operands, and what each does.")
