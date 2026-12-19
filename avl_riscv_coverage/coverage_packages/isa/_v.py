"""
"V" Extension for Vector Operations
===================================

The vector instructions. What a vector instruction does depends on state it does not name : the
width of an element and the size of a register group (vtype), the number of elements (vl), the
mask in v0 and the policy for what is not written. Every instruction is covered with each, and
then with the values of the elements it works on - the elements of the body which the mask
leaves active - as the scalar instructions are covered with the values of their registers.

Specification
-------------

- Unprivileged ISA, *"V" Standard Extension for Vector Operations* : *Configuration-Setting
  Instructions*, *Vector Loads and Stores*, *Vector Arithmetic Instruction Formats*, *Vector
  Integer Arithmetic Instructions*, *Vector Fixed-Point Arithmetic Instructions*, *Vector
  Floating-Point Instructions*, *Vector Reduction Operations*, *Vector Mask Instructions*,
  *Vector Permutation Instructions*, *Exception Handling*

Requires
--------

- V, or one of its embedded subsets : Zve32x, Zve32f, Zve64x, Zve64f, Zve64d. A subset has
  elements of up to 32 or 64 bits and the floating point formats its name gives; V has
  elements of 64 bits and the formats of F and D. A subset has no vmulh, vmulhu, vmulhsu or
  vsmul of 64 bit elements. Zvfh adds half precision
- The commit log (spike -l --log-commits), which gives the vector registers. The width of a
  vector register (VLEN) is that of the first the log shows written

A sample hits a bin of an *elements* coverpoint for each class of element the instruction
worked on, so one instruction on a vector of every special value hits every bin.

Coverage
--------

``ISA/V/configuration/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The instructions which set vtype and vl : what was asked for, and what was given.

:Section: *Configuration-Setting Instructions*
:Instructions: vsetvli vsetivli vsetvl

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew
     - All
     - 8, 16, 32, 64, reserved
     - The element width asked for. The four widest encodings are reserved
   * - lmul
     - All
     - mf8, mf4, mf2, m1, m2, m4, m8, reserved
     - The register group multiplier asked for
   * - tail, inactive
     - All
     - undisturbed, agnostic
     - The policies asked for
   * - request
     - All
     - zero, below_vlmax, equal_vlmax, above_vlmax; with a register also maximum, keep
     - The application vector length against the most the type holds. With no rs1 register the
       most is asked for (maximum), or vl is kept as it is when there is also no destination
       (keep)
   * - outcome
     - All
     - set, vill
     - The type was taken, or is not one the processor has : vill is set, and vl is zero
   * - vl
     - All
     - zero, one, partial, vlmax
     - The vector length given
   * - reserved_bits
     - vsetvl
     - clear, set
     - A bit of the register above the fields of vtype is set : the type is not supported

``ISA/V/load_store/<mnemonic>``, ``ISA/V/segment_load_store/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Loads and stores of vectors : unit-stride, strided and indexed, fault-only-first, whole
registers and masks; and those of segments, which move several fields of each element to
or from as many register groups. Each element is an access, and any can raise an exception.

:Section: *Vector Loads and Stores*, *Exception Handling*
:Instructions: vle<eew>.v vse<eew>.v vlse<eew>.v vsse<eew>.v vluxei<eew>.v vloxei<eew>.v
 vsuxei<eew>.v vsoxei<eew>.v vle<eew>ff.v vlm.v vsm.v vl<n>re<eew>.v vs<n>r.v; and with
 seg<nf> those of two to eight fields

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - emul
     - Unit-stride and strided
     - mf8 to m8, those the width of the instruction allows
     - The size of the register group, which is that of the data : the element width is that
       of the instruction, not of vtype. A segment needs that many groups for each field
   * - sew, lmul
     - Indexed
     - 8, 16, 32, 64; mf8 to m8, those which leave a group for each field of a segment
     - The width and group of the data : the width of the instruction is that of the index
   * - vl, tail
     - All but whole registers
     - zero, one, partial, vlmax; undisturbed, agnostic
     - The number of elements moved, and the policy for the rest of a load. The load of a mask
       has no tail : it is always agnostic
   * - mask, inactive
     - Instructions which can be masked
     - unmasked, all_set, mixed, all_clear; undisturbed, agnostic
     - An inactive element is not accessed, and can raise no exception
   * - vstart
     - All but whole registers
     - zero, non_zero
     - The instruction resumed part way through, as after a trap
   * - base
     - Elements wider than a byte, and indexed
     - aligned, misaligned
     - The address in rs1 is a multiple of the size of an element
   * - stride
     - Strided
     - negative, x0, zero, positive
     - The stride in rs2. x0 : rs2 is x0, a stride of zero with which the elements may be
       accessed fewer times than there are elements. zero : another register holding zero, with
       which each element must be accessed
   * - index_elements
     - Indexed
     - zero, non_zero
     - The offsets used
   * - trimmed
     - Fault-only-first
     - no, yes
     - An element after the first could not be loaded, and vl was reduced in place of a trap
   * - exception
     - All
     - none, illegal_instruction, address_misaligned, access_fault, page_fault (with S)
     - The instruction is illegal with the configuration, or an element raised an exception. A
       whole register is moved whatever the configuration, and is illegal only with the vector
       state off (mstatus.VS) or a register which is not the first of its group
   * - faulting_element
     - All but whole registers and masks
     - first, later
     - Where an exception of an access was raised : vstart is left at that element

``ISA/V/integer_arithmetic/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Integer arithmetic : addition and subtraction, with carry, widening and narrowing; logic,
shifts, comparisons, minimum and maximum, multiplication and division, multiply-add, merge,
move and extension.

:Section: *Vector Integer Arithmetic Instructions*
:Instructions: vadd vsub vrsub vwadd[u] vwsub[u] vzext vsext vadc vmadc vsbc vmsbc vand vor
 vxor vsll vsrl vsra vnsrl vnsra vmseq vmsne vmslt[u] vmsle[u] vmsgt[u] vmin[u] vmax[u] vmul
 vmulh[u] vmulhsu vdiv[u] vrem[u] vwmul[u] vwmulsu vmacc vnmsac vmadd vnmsub vwmacc[u]
 vwmaccsu vwmaccus vmerge vmv.v, in each of their forms

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew, lmul
     - All
     - 8, 16, 32, 64; mf8 to m8 : those the instruction is legal with
     - A widening or narrowing instruction has no element of 64 bits and no group of eight
       registers; an extension needs a source of at least 8 bits
   * - vl, tail
     - All
     - zero, one, partial, vlmax; undisturbed, agnostic
     - The number of elements, and the policy for the rest. A comparison writes a mask, which
       has no tail policy
   * - mask, inactive
     - Instructions which can be masked
     - unmasked, all_set, mixed, all_clear; undisturbed, agnostic
     - The mask of the body
   * - vs2_elements, vs1_elements
     - Instructions with the operand
     - min, min_plus_one, minus_one, zero, one, max_minus_one, max
     - The extreme and special values among the elements worked on, at the width of the
       operand : twice SEW for the wide source of a .w form, a fraction of it for an extension
   * - rs1_value
     - Instructions with a scalar
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The scalar, at the width of an element
   * - carry_in
     - vadc vsbc vmadc vmsbc with a carry
     - clear, set
     - The carry or borrow of the elements, which is v0
   * - selected
     - vmerge
     - vs2, other
     - Which source the mask chose for the elements
   * - result_elements
     - All
     - negative, zero, positive; or clear, set for a mask
     - The results written : a comparison, carry or borrow writes a bit for each element
   * - exception
     - All
     - none, illegal_instruction
     - The instruction is illegal with the configuration : vill is set, the width or group
       is not one the instruction allows, or vstart is not zero where that is not supported

``ISA/V/fixed_point/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Fixed point arithmetic : saturating addition and subtraction, averaging, fractional
multiplication, scaling shifts and narrowing clips.

:Section: *Vector Fixed-Point Arithmetic Instructions*
:Instructions: vsadd[u] vssub[u] vaadd[u] vasub[u] vsmul vssrl vssra vnclip[u]

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - rounding_mode
     - Averaging, vsmul, shifts and clips
     - rnu, rne, rdn, rod
     - The fixed point rounding mode, vxrm. Only once the trace has seen vxrm or vcsr written :
       their values from reset are not specified
   * - saturated
     - vsadd[u] vssub[u] vsmul vnclip[u]
     - no, yes
     - A result did not fit, and vxsat was set. no only where the trace has shown vxsat
       written : one which does not log it cannot tell no from a write it did not see
   * - sew, lmul, vl, tail
     - All
     - As integer arithmetic
     - The configuration
   * - mask, inactive
     - All
     - unmasked, all_set, mixed, all_clear; undisturbed, agnostic
     - The mask of the body
   * - vs2_elements, vs1_elements
     - Instructions with the operand
     - min, min_plus_one, minus_one, zero, one, max_minus_one, max
     - The extreme and special values among the elements worked on
   * - rs1_value
     - Instructions with a scalar
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The scalar, at the width of an element
   * - result_elements
     - All
     - negative, zero, positive
     - The signs among the results written
   * - exception
     - All
     - none, illegal_instruction
     - As integer arithmetic

``ISA/V/floating_point/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Floating point arithmetic, element by element : as the scalar instructions, with the
rounding mode always that of frm.

:Section: *Vector Floating-Point Instructions*
:Instructions: vfadd vfsub vfrsub vfwadd vfwsub vfmul vfdiv vfrdiv vfwmul vfmacc vfnmacc
 vfmsac vfnmsac vfmadd vfnmadd vfmsub vfnmsub vfwmacc vfwnmacc vfwmsac vfwnmsac vfsqrt
 vfrsqrt7 vfrec7 vfmin vfmax vfsgnj vfsgnjn vfsgnjx vmfeq vmfne vmflt vmfle vmfgt vmfge
 vfclass vfmerge vfmv.v.f vfcvt vfwcvt vfncvt, in each of their forms

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew, lmul
     - All
     - The widths which are a format the processor has; mf8 to m8
     - A widening or narrowing instruction needs both formats
   * - vl, tail, mask, inactive
     - All
     - As integer arithmetic
     - The configuration and the mask of the body
   * - rounding_mode
     - Instructions which round
     - rne, rtz, rdn, rup, rmm, invalid
     - The rounding mode in frm. With one which is not valid the instruction is illegal
   * - vs2_classes, vs1_classes
     - Instructions with the operand
     - The ten classes of a floating point value
     - The classes among the elements worked on. An integer source of a conversion has
       vs2_elements, as integer arithmetic
   * - fs1_class
     - Instructions with a scalar
     - The ten classes, and not_nan_boxed
     - The scalar. One narrower than the register must be NaN boxed
   * - result_classes
     - Instructions with a floating point result
     - The classes the instruction can give
     - The classes among the results written. An integer result has result_elements, and a
       comparison writes a mask
   * - vs2_elements
     - Conversions from an integer
     - min, min_plus_one, minus_one, zero, one, max_minus_one, max
     - The extreme and special values among the integers converted
   * - result_elements
     - Conversions to an integer, comparisons
     - negative, zero, positive
     - The signs among the integers written
   * - flags
     - Instructions which can raise one
     - none, NX, UF, OF, DZ, NV : those the instruction can raise
     - The accrued exception flags newly set. A widening sum or product of two values of the
       narrower format cannot overflow; one with an operand of the wider format can
   * - exception
     - All
     - none, illegal_instruction
     - As integer arithmetic, and a width which is not a floating point format

``ISA/V/reduction/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Reductions : the elements of a vector and a scalar, element 0 of vs1, reduced to a scalar.

:Section: *Vector Reduction Operations*
:Instructions: vredsum vredand vredor vredxor vredmin[u] vredmax[u] vwredsum[u] vfredosum
 vfredusum vfredmin vfredmax vfwredosum vfwredusum

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew, lmul, vl, mask
     - All
     - As the arithmetic the reduction is of
     - The configuration. With no elements nothing is written. A widening reduction is legal
       with a group of eight : its wide operands are each one register
   * - active
     - All
     - none, one, several
     - The number of elements reduced. With none, the result is the scalar
   * - scalar, result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max; or the ten floating point classes
     - The scalar the reduction starts from, and the result, at the width of the result. The
       result of an unordered sum has no signaling_nan : it may add zeros, which quiet one
   * - vs2_elements, vs2_classes
     - Integer; floating point
     - min, min_plus_one, minus_one, zero, one, max_minus_one, max; the ten floating point classes
     - The elements reduced
   * - flags
     - Floating point
     - none, and those the reduction can raise
     - The accrued exception flags newly set
   * - exception
     - All
     - none, illegal_instruction
     - As the arithmetic

``ISA/V/mask/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~

Instructions on masks : logic, the count and position of the bits set, and the vectors made
from a mask.

:Section: *Vector Mask Instructions*
:Instructions: vmand vmnand vmandn vmxor vmor vmnor vmorn vmxnor vcpop.m vfirst.m vmsbf.m
 vmsif.m vmsof.m viota.m vid.v

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - vl
     - All
     - zero, one, partial, vlmax
     - The number of bits worked on
   * - sew, lmul, tail
     - viota.m vid.v
     - 8, 16, 32, 64; mf8 to m8; undisturbed, agnostic
     - The elements written
   * - mask, inactive
     - Instructions which can be masked
     - unmasked, all_set, mixed, all_clear; undisturbed, agnostic
     - The mask of the body, and for those which write a result for each element the policy for
       the elements it leaves out
   * - result
     - The logical instructions
     - all_clear, mixed, all_set
     - The bits written
   * - registers
     - The logical instructions
     - all_different, vd_vs2, vd_vs1, vs2_vs1, all_same
     - The registers are the same : vmxor of a register with itself clears it
   * - count
     - vcpop.m
     - zero, one, several, all
     - The number of active bits set
   * - found
     - vfirst.m vmsbf.m vmsif.m vmsof.m
     - none, first, middle, last
     - Where the first active bit set is
   * - source
     - viota.m
     - all_clear, mixed, all_set
     - The mask which is counted
   * - exception
     - All
     - none, illegal_instruction
     - As the arithmetic

``ISA/V/permutation/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Instructions which move elements : to and from a scalar, slides, gathers, compress and the
moves of whole registers.

:Section: *Vector Permutation Instructions*
:Instructions: vmv.x.s vmv.s.x vfmv.f.s vfmv.s.f vslideup vslidedown vslide1up vslide1down
 vfslide1up vfslide1down vrgather vrgatherei16 vcompress vmv<n>r.v

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew, lmul, vl, tail, mask, inactive
     - All but the moves of whole registers
     - As the arithmetic
     - The configuration. A move to or from a scalar has sew alone, and for a move from one
       whether vl is zero : then nothing is written
   * - value, class
     - vmv.x.s; vfmv.f.s
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max; the floating point classes
     - The element moved to a scalar
   * - rs1_value, fs1_class
     - vmv.s.x vslide1up.vx vslide1down.vx; vfmv.s.f vfslide1up.vf vfslide1down.vf
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max; the floating point classes, and
       not_nan_boxed
     - The scalar moved in
   * - offset
     - vslideup vslidedown
     - zero, one, within, vl_or_more
     - The distance of the slide against vl : at vl or beyond, a slide up writes nothing
   * - index
     - vrgather vrgatherei16
     - first, in_range, out_of_range
     - The indices used : one at or beyond vlmax gives zero
   * - selected
     - vcompress
     - none, some, all
     - The elements the mask selects
   * - registers
     - vmv<n>r.v
     - different, same
     - A register group moved to itself
   * - exception
     - All
     - none, illegal_instruction
     - As the arithmetic

Limits
------

- The values of tail and inactive elements are not checked : which policy applied is covered,
  not what an agnostic policy wrote
- A register group overlapping its mask or a source in a way the specification reserves is not
  covered as such : an implementation may raise an illegal instruction, which is covered
- A fault part way through an instruction is seen only for loads and stores, which is where
  vstart is left non zero
- An embedded subset named together with V is ignored : a compiler records every subset in the
  elf file of a program for V, so the processor is taken to have all of V
"""

import re
from fractions import Fraction

from avl_riscv_coverage import (
    COVERPACKAGES,
    EXTENSIONS,
    FP_CLASSES,
    FP_FLAGS,
    ISA,
    ROUNDING_MODES,
    SIGNED_CLASSES,
    VECTOR_LMULS,
    VECTOR_SEWS,
    VectorCoverPackage,
    VectorType,
    describe,
    flen,
    fp_class,
    modes,
    value_class,
    vector_active,
    vector_elements,
    vector_type,
    xlen,
)

XLEN = xlen()
# The embedded subsets, Zve32x to Zve64d, name the widest element and the floating point formats.
# They are named only for a processor without V itself (resolve_extensions)
ZVE = [e for e in EXTENSIONS if e.startswith("ZVE")]
ELEN = 64 if not ZVE or any(e.startswith("ZVE64") for e in ZVE) else 32

# Element widths the processor has
SEWS = [w for w in VECTOR_SEWS if w <= ELEN]

# Group multipliers the processor has : an element of 8 bits must fit
LMULS = [n for n, v in VECTOR_LMULS.items() if 8 / v <= ELEN]

# Formats of the floating point elements
FP_SEWS = [w for w, has in ((16, "ZVFH" in EXTENSIONS and "F" in EXTENSIONS),
                            (32, "F" in EXTENSIONS and (not ZVE or any(e.endswith(("F", "D")) for e in ZVE))),
                            (64, "D" in EXTENSIONS and (not ZVE or "ZVE64D" in ZVE))) if has]

VECTOR = [m for m, e in ISA.items() if e.extension == "V"]

CONFIGURATION = ["vsetvli", "vsetivli", "vsetvl"]

_MEMORY_ = re.compile(r"v([ls])(s|ux|ox)?(?:seg(\d))?e(i?)(\d+)(ff)?\.v")
_WHOLE_ = re.compile(r"v[ls](\d)r(?:e(\d+))?\.v")

MEMORY = [m for m in VECTOR if _MEMORY_.fullmatch(m) or _WHOLE_.fullmatch(m) or m in ("vlm.v", "vsm.v")]
SEGMENT = [m for m in MEMORY if "seg" in m]

REDUCTION = [m for m in VECTOR if re.match(r"vf?w?red", m)]
MASK = [m for m in VECTOR if m.endswith(".mm") or m in ("vcpop.m", "vfirst.m", "vmsbf.m", "vmsif.m", "vmsof.m", "viota.m", "vid.v")]
PERMUTATION = [m for m in VECTOR if re.match(r"vf?slide|vrgather|vcompress|vmv\dr", m) or m in ("vmv.x.s", "vmv.s.x", "vfmv.f.s", "vfmv.s.f")]
FLOATING_POINT = [m for m in VECTOR if m.startswith(("vf", "vmf")) and m not in REDUCTION + MASK + PERMUTATION]
FIXED_POINT = [m for m in VECTOR if re.match(r"vsaddu?\.|vssubu?\.|vaaddu?\.|vasubu?\.|vsmul\.|vssrl\.|vssra\.|vnclipu?\.", m)]
INTEGER = [m for m in VECTOR if m not in CONFIGURATION + MEMORY + REDUCTION + MASK + PERMUTATION + FLOATING_POINT + FIXED_POINT]

EXTREMES = ["min", "min_plus_one", "minus_one", "zero", "one", "max_minus_one", "max"]
SIGNS = ["negative", "zero", "positive"]
VXRM = ["rnu", "rne", "rdn", "rod"]


def vxrm(t) -> str | None:
    """The fixed point rounding mode : of vxrm, or of vcsr, as the trace last saw it written. None before either is : its reset value is not known"""
    if "vxrm" in t.state:
        return VXRM[t.state["vxrm"] & 3]
    if "vcsr" in t.state:
        return VXRM[(t.state["vcsr"] >> 1) & 3]
    return None


# ---------------------------------------------------------------------------
# What an instruction is, from its name
# ---------------------------------------------------------------------------

def form(mnemonic : str) -> str:
    """The form of an instruction : what follows the last dot of its name before any v (vv, wx, vf2, vs, mm)"""
    return mnemonic.rsplit(".", 1)[1]


def wide_source(mnemonic : str) -> bool:
    """vs2 has elements of twice SEW : a .w form, or a narrowing conversion"""
    return form(mnemonic)[0] == "w"


def wide_result(mnemonic : str) -> bool:
    """The result has elements of twice SEW"""
    return re.match(r"vf?w", mnemonic) is not None


def mask_result(mnemonic : str) -> bool:
    """The result is a mask : a comparison, carry or borrow"""
    return mnemonic.startswith(("vms", "vmf", "vmadc", "vmsbc"))


def fraction(mnemonic : str) -> int:
    """The source of an extension has elements of SEW divided by this"""
    m = re.fullmatch(r"v[sz]ext\.vf(\d)", mnemonic)
    return int(m.group(1)) if m else 1


def sews(mnemonic : str) -> list[int]:
    """Element widths an instruction is legal with"""
    floating = mnemonic.startswith(("vf", "vmf")) and mnemonic != "vfirst.m"
    wide = wide_source(mnemonic) or wide_result(mnemonic)

    if not floating:
        # The embedded subsets have no high half of a 64 bit product : vmulh, vmulhu, vmulhsu, vsmul
        widest = 32 if ZVE and re.match(r"vmulh|vsmul", mnemonic) else ELEN
        return [w for w in SEWS if 8 * fraction(mnemonic) <= w <= widest and (not wide or 2 * w <= ELEN)]

    # A conversion with an integer : only the floating point side must be a format
    if re.match(r"vfwcvt\.f\.x", mnemonic) or re.match(r"vfncvt\.(rtz\.)?xu?\.f", mnemonic):
        return [w for w in SEWS if 2 * w in FP_SEWS]
    if re.match(r"vfwcvt\.(rtz\.)?xu?\.f", mnemonic) or re.match(r"vfncvt\.f\.x", mnemonic):
        return [w for w in FP_SEWS if 2 * w <= ELEN]
    return [w for w in FP_SEWS if not wide or 2 * w in FP_SEWS]


def lmuls(mnemonic : str, widths : list[int]) -> list[str]:
    """
    Register group multipliers an instruction is legal with : some width must fit, and so must a group
    of twice the size - but for a widening reduction, whose wide operands are each one register
    """
    wide = wide_source(mnemonic) or wide_result(mnemonic)
    return [n for n, m in VECTOR_LMULS.items()
            if any(Fraction(w, fraction(mnemonic)) / (m / fraction(mnemonic)) <= ELEN and m / fraction(mnemonic) >= Fraction(1, 8) for w in widths)
            and (not wide or m <= 4 or "red" in mnemonic)]


def signed(value : int, width : int) -> int:
    return value - (1 << width) if value >> (width - 1) else value


def extreme(value : int, width : int) -> str | None:
    """Class of an element, of those which are extreme or special"""
    c = value_class(value, width, True)
    return c if c in EXTREMES else None


def sign(value : int, width : int) -> str:
    return "zero" if value == 0 else "negative" if value >> (width - 1) else "positive"


def bit(value : int, width : int) -> str:
    return "set" if value else "clear"


def body_bits(t, vt : VectorType, value : int | None, active : bool = False) -> list[int] | None:
    """Bits of a mask register for the body of an instruction, or for its active elements"""
    if value is None:
        return None
    return [value >> i & 1 for i in (vector_active(t, vt) if active else range(vt.vstart, vt.vl))]


def spread(bits : list[int] | None) -> str | None:
    if not bits:
        return None
    return "all_clear" if not any(bits) else "all_set" if all(bits) else "mixed"


class Vector(VectorCoverPackage):
    """A chapter of the extension. The coverpoints common to several chapters are here"""

    def __init__(self, name, mnemonics) -> None:
        """
        A processor without floating point (Zve32x, Zve64x) has none of the floating point
        instructions, nor one which has no width it is legal with; and one whose widest element is
        32 bits has no load or store of 64
        """
        def has(m):
            if m.startswith(("vf", "vmf")) and m != "vfirst.m":
                return bool(sews(m))
            return ELEN == 64 or re.search(r"(?:e|ei|re)64(?:ff)?\.v$", m) is None

        super().__init__(name, [m for m in mnemonics if has(m)])

    def configured(self, fn):
        """A function of the trace element and its configuration, sampled only when the configuration is known and legal"""
        def sampled(t):
            vt = vector_type(t)
            return None if vt is None or vt.vill else fn(t, vt)
        return sampled

    def illegal(self, cg):
        self.exception(cg, ["illegal_instruction"])

    def scalar(self, cg, enc):
        """The integer scalar of an instruction, at the width of an element"""
        if "rs1" in enc.operands and enc.operands["rs1"].kind == "x":
            self.point(cg, "rs1_value", SIGNED_CLASSES, self.configured(lambda t, vt: value_class(t.src.get("rs1", None), min(vt.sew, XLEN), True)))

    def float_scalar(self, cg, enc, widths, name="fs1_class"):
        """The floating point scalar of an instruction, which must be NaN boxed where the register is wider than an element"""
        operand = next((n for n in ("fs1", "rs1") if n in enc.operands and enc.operands[n].kind == "f"), None)
        if operand is not None:
            boxed = bool(widths) and flen() > min(widths)
            self.point(cg, name, FP_CLASSES + (["not_nan_boxed"] if boxed else []),
                       self.configured(lambda t, vt: fp_class(t.src.get(operand, None), vt.sew, flen()) if vt.sew in FP_SEWS else None))

    def sources(self, cg, mnemonic, enc, classify=extreme, bins=EXTREMES, suffix="elements", names=("vs2", "vs1")):
        """The elements of the vector sources an instruction works on"""
        for name in names:
            if name in enc.operands:
                if name == "vs2":
                    part = fraction(mnemonic)
                    width = (lambda vt: 2 * vt.sew) if wide_source(mnemonic) else (lambda vt, n=part: vt.sew // n)
                else:
                    width = (lambda vt: 16) if mnemonic.startswith("vrgatherei16") else (lambda vt: vt.sew)
                self.each(cg, f"{name}_{suffix}", bins, name, width, classify)

    def result(self, cg, mnemonic, classify=sign, bins=SIGNS, name="result_elements"):
        """The elements an instruction wrote"""
        if mask_result(mnemonic):
            self.each(cg, name, ["clear", "set"], "vd", lambda vt: 1, bit, result=True)
        else:
            # A zero extension, and the sum of two unsigned values in twice their width, are never negative
            if bins is SIGNS and re.match(r"vzext|vwaddu\.v", mnemonic):
                bins = ["zero", "positive"]
            self.each(cg, name, bins, "vd", (lambda vt: 2 * vt.sew) if wide_result(mnemonic) else (lambda vt: vt.sew), classify, result=True)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def saturated(t) -> str | None:
    """Whether an instruction set vxsat : yes if it wrote it, no if it did not where the trace has shown vxsat written before. None
    where it has not : a trace which does not log vxsat (QEMU, an RVFI not given it) would otherwise say no of every instruction"""
    if not t.committed:
        return None
    if t.csr.get("vxsat", 0):
        return "yes"
    return "no" if "vxsat" in t.state or "vcsr" in t.state else None


class Configuration(Vector):

    def __init__(self) -> None:
        super().__init__("configuration", CONFIGURATION)

    def build(self, mnemonic, enc, cg):
        field = {"vsetvli": "zimm11", "vsetivli": "zimm10"}.get(mnemonic, None)

        def after(t, csr):
            """A CSR after the instruction : the log gives it only when it changed"""
            return t.csr.get(csr, t.state.get(csr, None))

        def asked(t):
            """The type asked for"""
            return t.instr.operands[field] if field else t.src.get("rs2", None)

        def of(fn):
            return lambda t: None if asked(t) is None else fn(asked(t))

        self.point(cg, "sew", [str(w) for w in VECTOR_SEWS] + ["reserved"], of(lambda v: str(8 << (v >> 3 & 7)) if v >> 3 & 7 < 4 else "reserved"))
        self.point(cg, "lmul", list(VECTOR_LMULS) + ["reserved"], of(lambda v: VectorType(v, 0, 0, 1).lmul_name or "reserved"))
        self.point(cg, "tail", ["undisturbed", "agnostic"], of(lambda v: "agnostic" if v >> 6 & 1 else "undisturbed"))
        self.point(cg, "inactive", ["undisturbed", "agnostic"], of(lambda v: "agnostic" if v >> 7 & 1 else "undisturbed"))

        def request(t):
            if mnemonic != "vsetivli" and t.instr.operands["rs1"] == 0:
                return "keep" if t.instr.operands["rd"] == 0 else "maximum"
            avl = t.instr.operands["zimm5"] if mnemonic == "vsetivli" else t.src.get("rs1", None)
            if asked(t) is None or avl is None or not t.vlen or not t.committed or after(t, "vtype") is None:
                return None
            vt = VectorType(after(t, "vtype"), 0, 0, t.vlen)
            if vt.vill:
                return None
            return "zero" if avl == 0 else "below_vlmax" if avl < vt.vlmax else "equal_vlmax" if avl == vt.vlmax else "above_vlmax"

        self.point(cg, "request", ["zero", "below_vlmax", "equal_vlmax", "above_vlmax"] + ([] if mnemonic == "vsetivli" else ["maximum", "keep"]), request)

        def given(fn):
            def sampled(t):
                if not t.committed or after(t, "vtype") is None or after(t, "vl") is None or not t.vlen:
                    return None
                return fn(VectorType(after(t, "vtype"), after(t, "vl"), 0, t.vlen))
            return sampled

        self.point(cg, "outcome", ["set", "vill"], given(lambda vt: "vill" if vt.vill else "set"))
        self.point(cg, "vl", ["zero", "one", "partial", "vlmax"],
                   given(lambda vt: None if vt.vill else "zero" if vt.vl == 0 else "vlmax" if vt.vl == vt.vlmax else "one" if vt.vl == 1 else "partial"))
        if mnemonic == "vsetvl":
            self.point(cg, "reserved_bits", ["clear", "set"], of(lambda v: "set" if v >> 8 else "clear"))


# ---------------------------------------------------------------------------
# Loads and stores
# ---------------------------------------------------------------------------

class LoadStore(Vector):

    def __init__(self, name="load_store", mnemonics=None) -> None:
        super().__init__(name, [m for m in MEMORY if m not in SEGMENT] if mnemonics is None else mnemonics)

    def build(self, mnemonic, enc, cg):
        load = mnemonic[1] == "l"
        m = _MEMORY_.fullmatch(mnemonic)

        def causes(illegal, misaligned):
            """The exceptions : a whole register is moved whatever vtype is, and a byte is never misaligned"""
            return (["illegal_instruction"] if illegal else []) + (["address_misaligned"] if misaligned else []) + ["access_fault"] + (["page_fault"] if "S" in modes() else [])

        if m is None:
            # A whole register, or a mask
            whole = _WHOLE_.fullmatch(mnemonic)
            size = int(whole.group(2) or 8) // 8 if whole else 1
            if whole is None:
                # A mask : its tail is always agnostic
                self.setting(cg, tail=False)
                self.point(cg, "vstart", ["zero", "non_zero"], self.configured(lambda t, vt: "non_zero" if vt.vstart else "zero"))
            if size > 1:
                self.point(cg, "base", ["aligned", "misaligned"], lambda t: None if "rs1" not in t.src else "misaligned" if t.src["rs1"] % size else "aligned")
            self.exception(cg, causes(True, size > 1))
            return

        _, addressing, fields, indexed, eew, first = m.groups()
        eew, fields = int(eew), int(fields or 1)

        if indexed:
            # The data is a group of vtype : every field of a segment must have one of the 32 registers
            self.setting(cg, SEWS, [n for n in LMULS if VECTOR_LMULS[n] * fields <= 8], tail=load)
        else:
            # The group of the data : the element width of the instruction against that of vtype
            legal = [n for n, v in VECTOR_LMULS.items() if eew / v <= ELEN and v * fields <= 8]
            self.point(cg, "emul", legal, self.configured(lambda t, vt: next((n for n, v in VECTOR_LMULS.items() if v == Fraction(eew, vt.sew) * vt.lmul), None)))
            self.setting(cg, tail=load)

        self.masking(cg, enc, inactive=load)
        self.point(cg, "vstart", ["zero", "non_zero"], self.configured(lambda t, vt: "non_zero" if vt.vstart else "zero"))

        size = None if indexed else eew // 8
        if size and size > 1:
            self.point(cg, "base", ["aligned", "misaligned"], lambda t: None if "rs1" not in t.src else "misaligned" if t.src["rs1"] % size else "aligned")
        elif indexed:
            self.point(cg, "base", ["aligned", "misaligned"], self.configured(lambda t, vt: None if "rs1" not in t.src else "misaligned" if t.src["rs1"] % (vt.sew // 8) else "aligned"))

        if addressing == "s":
            self.point(cg, "stride", ["negative", "x0", "zero", "positive"],
                       lambda t: "x0" if t.instr.operands["rs2"] == 0 else None if "rs2" not in t.src else sign(t.src["rs2"], XLEN))
        if indexed:
            self.each(cg, "index_elements", ["zero", "non_zero"], "vs2", lambda vt: eew, lambda v, w: "non_zero" if v else "zero")
        if first:
            self.point(cg, "trimmed", ["no", "yes"], lambda t: None if not t.committed else "yes" if "vl" in t.csr else "no")

        self.exception(cg, causes(True, indexed or size > 1))

        def faulting(t):
            if t.committed is not False or t.trap is None or t.trap == "illegal_instruction":
                return None
            return "later" if t.csr.get("vstart", 0) else "first"

        # A fault-only-first load raises an exception for its first element alone
        if not first:
            self.point(cg, "faulting_element", ["first", "later"], faulting)


class SegmentLoadStore(LoadStore):

    def __init__(self) -> None:
        """Loads and stores of segments : the fields of a structure, each to a register group of its own"""
        super().__init__("segment_load_store", SEGMENT)


# ---------------------------------------------------------------------------
# Integer and fixed point arithmetic
# ---------------------------------------------------------------------------

class IntegerArithmetic(Vector):

    def __init__(self, name="integer_arithmetic", mnemonics=INTEGER) -> None:
        super().__init__(name, mnemonics)

    def build(self, mnemonic, enc, cg):
        widths = sews(mnemonic)
        self.setting(cg, widths, lmuls(mnemonic, widths), tail=not mask_result(mnemonic))
        self.masking(cg, enc)
        self.extra(mnemonic, enc, cg)
        self.sources(cg, mnemonic, enc)
        self.scalar(cg, enc)

        # The mask register is an operand : a carry or borrow, or the choice of a merge
        if form(mnemonic) in ("vvm", "vxm", "vim"):
            if mnemonic.startswith("vmerge"):
                self.each(cg, "selected", ["vs2", "other"], "v0", lambda vt: 1, lambda v, w: "other" if v else "vs2")
            else:
                self.each(cg, "carry_in", ["clear", "set"], "v0", lambda vt: 1, bit)

        self.result(cg, mnemonic)
        self.illegal(cg)

    def extra(self, mnemonic, enc, cg):
        pass


class FixedPoint(IntegerArithmetic):

    def __init__(self) -> None:
        """Fixed point arithmetic : saturating, averaging and scaling"""
        super().__init__("fixed_point", FIXED_POINT)

    def extra(self, mnemonic, enc, cg):
        if not re.match(r"vsaddu?\.|vssubu?\.", mnemonic):
            self.point(cg, "rounding_mode", VXRM, vxrm)
        if not re.match(r"vaaddu?\.|vasubu?\.|vssrl\.|vssra\.", mnemonic):
            self.point(cg, "saturated", ["no", "yes"], saturated)


# ---------------------------------------------------------------------------
# Floating point
# ---------------------------------------------------------------------------

# Flags, as bits of fflags
NX, UF, OF, DZ, NV = 1, 2, 4, 8, 16

NO_SNAN = [c for c in FP_CLASSES if c != "signaling_nan"]
NO_SUBNORMAL = [c for c in NO_SNAN if "subnormal" not in c]
FROM_INTEGER = ["negative_normal", "positive_zero", "positive_normal"]


def rounds(mnemonic : str) -> bool:
    """The result of an instruction depends on the rounding mode"""
    if re.search(r"\.rtz\.|\.rod\.", mnemonic) or re.match(r"vfmin|vfmax|vfsgnj|vmf|vfclass|vfmerge|vfmv|vfrsqrt7|vfwmul|vfwcvt\.f\.", mnemonic):
        return False
    return True


def can_raise(mnemonic : str) -> int:
    """Flags an instruction can raise"""
    if re.match(r"vfsgnj|vfclass|vfmerge|vfmv|vfwcvt\.f\.x", mnemonic):
        return 0
    if re.match(r"vfmin|vfmax|vmf|vfwmul|vfwcvt\.f\.f", mnemonic):
        return NV
    if re.match(r"vfw(add|sub)\.v", mnemonic):
        # A value of the narrower format is too small to overflow the wider format. A sum which is
        # subnormal is exact, so none underflows
        return NV | NX
    if re.match(r"vfw(add|sub)\.w|vfwn?m", mnemonic):
        # One operand is of the wider format : the sum can overflow
        return NV | OF | NX
    if re.match(r"vf[wn]?cvt\.(rtz\.)?xu?\.f", mnemonic):
        return NV | NX
    if re.match(r"vfn?cvt\.f\.x", mnemonic):
        # Only half precision is too small for an integer : one of 32 bits, or an unsigned one of 16
        return NX | (OF if 16 in FP_SEWS and re.match(r"vfncvt\.f\.x|vfcvt\.f\.xu", mnemonic) else 0)
    if mnemonic.startswith("vfsqrt"):
        return NV | NX
    if mnemonic.startswith("vfrsqrt7"):
        return NV | DZ
    if mnemonic.startswith("vfrec7"):
        return NV | DZ | OF | NX
    if re.match(r"vfr?div", mnemonic):
        return NV | DZ | OF | UF | NX
    if re.match(r"vfadd|vfr?sub", mnemonic):
        return NV | OF | NX
    return NV | OF | UF | NX


def result_classes(mnemonic : str) -> list[str] | None:
    """Classes the floating point result of an instruction can be, None if the result is not floating point"""
    if mnemonic.startswith(("vmf", "vfclass")) or re.match(r"vf[wn]?cvt\.(rtz\.)?xu?\.f", mnemonic):
        return None
    # Only half precision is too small for an integer : one of 32 bits, or an unsigned one of 16
    half = 16 in FP_SEWS and re.match(r"vfncvt\.f\.x|vfcvt\.f\.xu", mnemonic) is not None
    if re.match(r"vfsgnj|vfmerge|vfmv", mnemonic):
        return FP_CLASSES
    if re.match(r"vf[wn]?cvt\.f\.xu", mnemonic):
        return ["positive_zero", "positive_normal"] + (["positive_infinity"] if half else [])
    if re.match(r"vf[wn]?cvt\.f\.x", mnemonic):
        return (["negative_infinity"] if half else []) + FROM_INTEGER + (["positive_infinity"] if half else [])
    if mnemonic.startswith("vfsqrt"):
        return ["negative_zero", "positive_zero", "positive_normal", "positive_infinity", "quiet_nan"]
    if mnemonic.startswith("vfrsqrt7"):
        return ["negative_infinity", "positive_zero", "positive_normal", "positive_infinity", "quiet_nan"]
    if re.match(r"vfwcvt\.f\.f|vfwmul|vfw(add|sub)\.v", mnemonic):
        # Every value of the narrower format is normal in the wider, and so is a sum or product of two
        return NO_SUBNORMAL
    return NO_SNAN


class FloatingPoint(Vector):

    def __init__(self) -> None:
        super().__init__("floating_point", FLOATING_POINT)

    def build(self, mnemonic, enc, cg):
        widths = sews(mnemonic)
        self.setting(cg, widths, lmuls(mnemonic, widths), tail=not mask_result(mnemonic))
        self.masking(cg, enc)

        if rounds(mnemonic):
            self.point(cg, "rounding_mode", ROUNDING_MODES + ["invalid"], lambda t: None if t.frm is None else ROUNDING_MODES[t.frm] if t.frm < 5 else "invalid")

        def classes(v, w):
            return fp_class(v, w) if w in FP_SEWS else None

        if re.match(r"vf[wn]?cvt\.f\.x", mnemonic):
            self.sources(cg, mnemonic, enc)
        else:
            self.sources(cg, mnemonic, enc, classes, FP_CLASSES, "classes")
        self.float_scalar(cg, enc, widths)

        possible = result_classes(mnemonic)
        if mask_result(mnemonic):
            self.result(cg, mnemonic)
        elif mnemonic.startswith("vfclass"):
            pass
        elif possible is None:
            self.result(cg, mnemonic)
        else:
            self.result(cg, mnemonic, classes, possible, "result_classes")

        mask = can_raise(mnemonic)
        if mask:
            self.flags(cg, "flags", [f if mask >> i & 1 else None for i, f in enumerate(FP_FLAGS)], lambda t: t.fflags if t.committed else None)
        self.illegal(cg)


# ---------------------------------------------------------------------------
# Reductions
# ---------------------------------------------------------------------------

class Reduction(Vector):

    def __init__(self) -> None:
        super().__init__("reduction", REDUCTION)

    def build(self, mnemonic, enc, cg):
        floating = mnemonic.startswith("vf")
        widths = sews(mnemonic)
        wide = wide_result(mnemonic)
        self.setting(cg, widths, lmuls(mnemonic, widths), tail=False)
        self.masking(cg, enc, inactive=False)

        def active(t, vt):
            n = len(vector_active(t, vt))
            return "none" if n == 0 else "one" if n == 1 else "several"

        self.point(cg, "active", ["none", "one", "several"], self.configured(active))

        def element0(t, vt, value):
            """Class of element 0 of a register, at the width of the result"""
            w = 2 * vt.sew if wide else vt.sew
            if value is None:
                return None
            e = vector_elements(value, w, [0])[0]
            if floating:
                return fp_class(e, w) if w in FP_SEWS else None
            return value_class(e, w, True)

        bins = FP_CLASSES if floating else SIGNED_CLASSES
        self.point(cg, "scalar", bins, self.configured(lambda t, vt: element0(t, vt, t.src.get("vs1", None))))
        if floating:
            self.sources(cg, mnemonic, enc, lambda v, w: fp_class(v, w) if w in FP_SEWS else None, FP_CLASSES, "classes", names=("vs2",))
        else:
            self.sources(cg, mnemonic, enc, names=("vs2",))
        # An unordered sum may add zeros to the scalar, which quiets a signaling NaN : whether one is ever the result is the implementation's choice
        unordered = re.match(r"vfw?redusum", mnemonic) is not None
        self.point(cg, "result", [b for b in bins if not (unordered and b == "signaling_nan")], self.configured(lambda t, vt: element0(t, vt, t.dst.get("vd", None))))

        if floating:
            mask = NV if re.match(r"vfred(min|max)", mnemonic) else NV | OF | NX
            self.flags(cg, "flags", [f if mask >> i & 1 else None for i, f in enumerate(FP_FLAGS)], lambda t: t.fflags if t.committed else None)
        self.illegal(cg)


# ---------------------------------------------------------------------------
# Masks
# ---------------------------------------------------------------------------

class Mask(Vector):

    def __init__(self) -> None:
        super().__init__("mask", MASK)

    def build(self, mnemonic, enc, cg):
        if mnemonic in ("viota.m", "vid.v"):
            self.setting(cg, SEWS, LMULS)
        else:
            self.setting(cg, tail=False)
        self.masking(cg, enc, inactive=mnemonic in ("viota.m", "vid.v", "vmsbf.m", "vmsif.m", "vmsof.m"))

        if mnemonic.endswith(".mm"):
            self.point(cg, "result", ["all_clear", "mixed", "all_set"], self.configured(lambda t, vt: spread(body_bits(t, vt, t.dst.get("vd", None)))))
            self.registers(cg, enc, ["vd", "vs2", "vs1"])

        def first(t, vt):
            """Where the first active bit of vs2 which is set is"""
            if "vs2" not in t.src:
                return None
            active = vector_active(t, vt)
            found = next((i for i in active if t.src["vs2"] >> i & 1), None)
            if found is None:
                return "none" if active or vt.vl > vt.vstart else None
            return "first" if found == 0 else "last" if found == vt.vl - 1 else "middle"

        if mnemonic == "vcpop.m":
            def count(t, vt):
                bits = body_bits(t, vt, t.src.get("vs2", None), active=True)
                if bits is None or vt.vl <= vt.vstart:
                    return None
                n = sum(bits)
                return "zero" if n == 0 else "all" if n == vt.vl - vt.vstart and n > 1 else "one" if n == 1 else "several"

            self.point(cg, "count", ["zero", "one", "several", "all"], self.configured(count))
        elif mnemonic in ("vfirst.m", "vmsbf.m", "vmsif.m", "vmsof.m"):
            self.point(cg, "found", ["none", "first", "middle", "last"], self.configured(first))
        elif mnemonic == "viota.m":
            self.point(cg, "source", ["all_clear", "mixed", "all_set"], self.configured(lambda t, vt: spread(body_bits(t, vt, t.src.get("vs2", None)))))

        self.illegal(cg)


# ---------------------------------------------------------------------------
# Permutation
# ---------------------------------------------------------------------------

class Permutation(Vector):

    def __init__(self) -> None:
        super().__init__("permutation", PERMUTATION)

    def build(self, mnemonic, enc, cg):
        if re.match(r"vmv\dr", mnemonic):
            # vmv2r.v moves a group of two registers, so names only even ones
            self.registers(cg, enc, ["vd", "vs2"], group=int(mnemonic[3]))
            self.illegal(cg)
            return

        floating = mnemonic.startswith("vf")
        widths = FP_SEWS if floating else SEWS

        if mnemonic in ("vmv.x.s", "vfmv.f.s", "vmv.s.x", "vfmv.s.f"):
            self.point(cg, "sew", [str(w) for w in widths], self.configured(lambda t, vt: str(vt.sew)))
            if mnemonic == "vmv.x.s":
                self.point(cg, "value", SIGNED_CLASSES, self.configured(lambda t, vt: None if "vs2" not in t.src else value_class(t.src["vs2"], vt.sew, True)))
            elif mnemonic == "vfmv.f.s":
                self.point(cg, "class", FP_CLASSES, self.configured(lambda t, vt: None if "vs2" not in t.src or vt.sew not in FP_SEWS else fp_class(t.src["vs2"], vt.sew)))
            else:
                self.point(cg, "vl", ["zero", "non_zero"], self.configured(lambda t, vt: "non_zero" if vt.vl else "zero"))
                self.scalar(cg, enc)
                self.float_scalar(cg, enc, widths)
            self.illegal(cg)
            return

        self.setting(cg, widths, lmuls(mnemonic, widths))
        self.masking(cg, enc)

        if re.match(r"vslide(up|down)", mnemonic):
            def offset(t, vt):
                n = t.instr.operands["zimm5"] if "zimm5" in enc.operands else t.src.get("rs1", None)
                if n is None:
                    return None
                return "zero" if n == 0 else "vl_or_more" if n >= vt.vl and (n > 1 or vt.vl <= 1) else "one" if n == 1 else "within"

            self.point(cg, "offset", ["zero", "one", "within", "vl_or_more"], self.configured(offset))
        elif "slide1" in mnemonic:
            self.scalar(cg, enc)
            self.float_scalar(cg, enc, widths)
        elif mnemonic.startswith("vrgather"):
            def kind(n, vt):
                return "first" if n == 0 else "in_range" if n < vt.vlmax else "out_of_range"

            if "vs1" in enc.operands:
                width = 16 if "ei16" in mnemonic else None

                def indices(t, vt):
                    if "vs1" not in t.src:
                        return None
                    hit = 0
                    for e in vector_elements(t.src["vs1"], width or vt.sew, vector_active(t, vt)):
                        hit |= 1 << ("first", "in_range", "out_of_range").index(kind(e, vt))
                    return hit

                self.flags(cg, "index", ["first", "in_range", "out_of_range"], self.configured(indices), none=None)
            else:
                self.point(cg, "index", ["first", "in_range", "out_of_range"],
                           self.configured(lambda t, vt: kind(t.instr.operands["zimm5"], vt) if "zimm5" in enc.operands else None if "rs1" not in t.src else kind(t.src["rs1"], vt)))
        elif mnemonic.startswith("vcompress"):
            def selected(t, vt):
                bits = body_bits(t, vt, t.src.get("vs1", None))
                return {"all_clear": "none", "mixed": "some", "all_set": "all", None: None}[spread(bits)]

            self.point(cg, "selected", ["none", "some", "all"], self.configured(selected))

        self.illegal(cg)


if VECTOR:
    for package in (Configuration, LoadStore, SegmentLoadStore, IntegerArithmetic, FixedPoint, FloatingPoint, Reduction, Mask, Permutation):
        COVERPACKAGES.append(package())

    describe("ISA/V", "The vector extension : operations on vectors of elements, whose width and number are set as the program runs. The instructions executed, "
                      "their operands, and what each does.")
