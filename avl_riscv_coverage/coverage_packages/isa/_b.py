"""
"B" Extension for Bit Manipulation
==================================

The operand values which make each bit manipulation instruction interesting : the bits a shift or
a narrow operation discards, the counts and indices at their extremes, and the sign which
separates a signed from an unsigned comparison.

Specification
-------------

- Unprivileged ISA, *"B" Extension for Bit Manipulation* : *Zba: Address generation*, *Zbb: Basic
  bit-manipulation* (*Logical with negate*, *Count leading/trailing zero bits*, *Count
  population*, *Integer minimum/maximum*, *Sign extension and zero extension*, *Bitwise
  rotation*, *OR Combine*, *Byte-reverse*), *Zbc: Carry-less multiplication*, *Zbs: Single-bit
  instructions*, and the page of each instruction

Requires
--------

- Zba, Zbb, Zbc or Zbs (B is Zba, Zbb and Zbs). Each has only its own covergroups
- The commit log (spike -l --log-commits), except for registers

An instruction which a cryptography extension shares (rol, ror, andn, orn, xnor, rev8 of Zbkb;
clmul and clmulh of Zbkc) has the same coverage on a processor with only that extension, beneath
the level of that extension.

Coverage
--------

``ISA/<extension>/address_generation/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The address of an element of an array : an index, shifted by the size of the element, added to
a base. The index of the .uw instructions is an unsigned word, whatever the upper half of the
register holds.

:Section: *Zba: Address generation*
:Instructions: sh1add sh2add sh3add; RV64 : add.uw sh1add.uw sh2add.uw sh3add.uw slli.uw

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same (slli.uw : different, same)
     - The destination is also the index or the base, or the index is its own base
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max (sh1add sh2add sh3add); zero, one,
       other, max of the lower word (.uw)
     - The extreme and special values of the index, signed or as the unsigned word the
       instruction takes
   * - upper_bits
     - The .uw instructions
     - zero, non_zero
     - The upper half of the index register, which the instruction must ignore. non_zero is the
       case which tells add.uw from add
   * - rs2_value
     - All but slli.uw
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the base
   * - shifted_out
     - sh1add sh2add sh3add slli.uw
     - zero, non_zero
     - The bits of the index which the shift moves beyond the register : none set, or some lost.
       The shift of an unsigned word by one to three bits loses none
   * - carry
     - All but slli.uw
     - no_carry, carry
     - The addition of the shifted index and the base wraps around the address space
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max (slli.uw : without
       min_plus_one, minus_one, max_minus_one and max, which a shifted word cannot be)
     - The extreme and special values of the address

``ISA/<extension>/logical_with_negate/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A bitwise operation with the second operand, or the result, inverted.

:Section: *Zbb: Basic bit-manipulation*, *Logical with negate*
:Instructions: andn orn xnor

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
     - The destination is also a source. With both sources the same register the result is a
       constant : zero for andn, all ones for orn and xnor
   * - rs1_value, rs2_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of each operand : all zeros and all ones are the identity
       and the annihilator of each operation
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the result

``ISA/<extension>/count/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Counting leading zeros, trailing zeros and set bits : the counts at each end of their range,
which are those an implementation built from a priority encoder or an adder tree gets wrong.

:Section: *Zbb: Basic bit-manipulation*, *Count leading/trailing zero bits*, *Count population*
:Instructions: clz ctz cpop; RV64 : clzw ctzw cpopw

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - count
     - All
     - zero, one, other, all
     - The result : none, one, or every bit of the operand counted. all is the width of the
       operation - the result of clz and ctz for an operand of zero, which is defined and is
       not an exception, and of cpop for all ones
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand, at the width of the operation
   * - upper_bits
     - clzw ctzw cpopw
     - zero, non_zero
     - The upper half of the operand, which the word instructions must ignore
   * - registers
     - All
     - different, same
     - The destination is also the source

``ISA/<extension>/minimum_maximum/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The lesser or greater of two values, signed or unsigned.

:Section: *Zbb: Basic bit-manipulation*, *Integer minimum/maximum*
:Instructions: min max minu maxu

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - comparison
     - All
     - less, equal, greater
     - rs1 against rs2, signed or unsigned as the instruction compares : the result is the
       first operand, either, or the second
   * - signs
     - All
     - both_clear, rs2_set, rs1_set, both_set
     - The top bit of each operand. With one set the signed and unsigned instructions choose
       different operands
   * - rs1_value, rs2_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max (signed); zero, one, other, max_minus_one, max
       (unsigned)
     - The extreme and special values of each operand
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also a source, or a value is compared with itself

``ISA/<extension>/extension/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Sign and zero extension of a byte or halfword held in a register.

:Section: *Zbb: Basic bit-manipulation*, *Sign extension and zero extension*
:Instructions: sext.b sext.h zext.h

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sign
     - sext.b sext.h
     - negative, zero, positive
     - The byte or halfword extended : its sign fills the register
   * - value
     - zext.h
     - zero, top_bit_clear, top_bit_set
     - The halfword extended. With its top bit set, zero extension differs from sign extension
   * - upper_bits
     - All
     - zero, non_zero
     - The bits of the source above the byte or halfword, which are discarded
   * - registers
     - All
     - different, same
     - The destination is also the source

``ISA/<extension>/rotation/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Rotation left and right, by a register or an immediate.

:Section: *Zbb: Basic bit-manipulation*, *Bitwise rotation*
:Instructions: rol ror rori; RV64 : rolw rorw roriw

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - rotate_amount
     - All
     - zero, one, other, max
     - The amount of the rotation : none, a single bit, and all but one bit. For rol and ror it
       is the lower bits of rs2
   * - upper_bits
     - rol ror rolw rorw
     - zero, non_zero
     - The bits of rs2 above the rotate amount, which are ignored
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values rotated, at the width of the operation. One set bit, or
       one clear bit, shows where every bit goes
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the result. The word instructions sign extend it :
       negative is a rotation which brought a set bit to bit 31
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same (rori roriw : different, same)
     - The destination is also a source, or a value is rotated by itself

``ISA/<extension>/or_combine/orc.b``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each byte becomes all ones if any of its bits is set, and stays zero otherwise : the test for a
zero byte used by string functions.

:Section: *Zbb: Basic bit-manipulation*, *OR Combine*
:Instructions: orc.b

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - zero_bytes
     - All
     - none, byte0 ... byte<XLEN/8 - 1>
     - Each byte of the operand has been zero, and no byte has been. A sample hits the bin of
       every byte which is zero
   * - set_bytes
     - All
     - none, byte0 ... byte<XLEN/8 - 1>
     - Each byte of the operand has had a bit set, and no byte has
   * - single_bit
     - All
     - lowest, middle, highest
     - A byte with one bit set, by the position of the bit in it : every bit of the byte must be
       ORed, not just the first or last
   * - registers
     - All
     - different, same
     - The destination is also the source

``ISA/<extension>/byte_reverse/rev8``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The order of the bytes of the register reversed : a change of endianness.

:Section: *Zbb: Basic bit-manipulation*, *Byte-reverse*
:Instructions: rev8

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - bytes
     - All
     - symmetric, lowest_only, highest_only, other
     - The bytes reversed : a value which is its own reverse, one whose only non zero byte is
       the lowest (it moves to the top) or the highest (it moves to the bottom), and any other
   * - rs1_value, result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand and of the result
   * - registers
     - All
     - different, same
     - The destination is also the source

``ISA/<extension>/carry_less_multiplication/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Multiplication of polynomials over GF(2) : the lower half of the product, the upper half, and the
product reversed.

:Section: *Zbc: Carry-less multiplication*
:Instructions: clmul clmulh clmulr

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - rs1_value, rs2_value
     - All
     - zero, one, other, max_minus_one, max
     - The extreme and special values of each operand, as a vector of bits : zero annihilates,
       one is the identity of clmul, and all ones gives the longest product
   * - top_bits
     - All
     - neither, rs1, rs2, both
     - The top bit of each operand. With both set the product has its highest term, the top bit
       of clmulr and the bit below the top of clmulh
   * - result
     - All
     - zero, non_zero
     - The half of the product the instruction gives is zero, or is not
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also a source, or a value is multiplied by itself

``ISA/<extension>/single_bit/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Clear, extract, invert or set one bit, chosen by a register or an immediate.

:Section: *Zbs: Single-bit instructions*
:Instructions: bclr bclri bext bexti binv binvi bset bseti

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - index
     - All
     - zero, one, other, max
     - The bit chosen : the lowest, the next, and the highest of the register. For the register
       instructions it is the lower bits of rs2
   * - upper_bits
     - bclr bext binv bset
     - zero, non_zero
     - The bits of rs2 above the index, which are ignored
   * - bit
     - All
     - clear, set
     - The bit chosen, before the instruction : bclr of a clear bit and bset of a set bit change
       nothing, and it is the result of bext
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand
   * - result
     - bext bexti
     - zero, one
     - The bit extracted
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same (immediate : different, same)
     - The destination is also a source, or a value indexes itself

Every value of an immediate rotate amount or bit index is covered by the operands of the
instruction (``ISA/<extension>/operands``).
"""

from avl_riscv_coverage import COVERPACKAGES, ISA, SIGNED_CLASSES, InstructionCoverPackage, describe, extension_name, relation, sext, value_class, xlen, zext

XLEN = xlen()

ADDRESS = ["sh1add", "sh2add", "sh3add", "add.uw", "sh1add.uw", "sh2add.uw", "sh3add.uw", "slli.uw"]
LOGICAL = ["andn", "orn", "xnor"]
COUNT = ["clz", "ctz", "cpop", "clzw", "ctzw", "cpopw"]
MIN_MAX = {"min": True, "max": True, "minu": False, "maxu": False}
EXTEND = {"sext.b": 8, "sext.h": 16, "zext.h": 16}
ROTATE = ["rol", "ror", "rori", "rolw", "rorw", "roriw"]
CARRY_LESS = ["clmul", "clmulh", "clmulr"]
SINGLE_BIT = ["bclr", "bclri", "bext", "bexti", "binv", "binvi", "bset", "bseti"]

EXTENSIONS = {
    "Zba": "Address generation : the address of an element of an array, from its index and the base of the array, in one instruction.",
    "Zbb": "Basic bit manipulation : logical operations with negation, counts of bits, minimum and maximum, sign and zero extension, rotation, and operations on bytes.",
    "Zbc": "Carry-less multiplication : the product of two polynomials over GF(2), as used by CRC and GCM.",
    "Zbs": "Single-bit instructions : clear, extract, invert or set one bit of a register.",
}


def immediate(enc):
    """Name of the shift amount of an encoding, None if it has none"""
    return next((n for n in enc.operands if n.startswith("shamt")), None)


def amount(t, enc, width):
    """Rotate amount or bit index of an instruction : its immediate, or the lower bits of rs2. None if it is not known"""
    name = immediate(enc)
    if name is not None:
        return t.instr.operands[name]
    return t.src["rs2"] & (width - 1) if "rs2" in t.src else None


def extreme(value, width):
    """Class of a count, amount or index : zero, one, max (the width less one), all (the width) or other"""
    if value is None:
        return None
    return {0: "zero", 1: "one", width - 1: "max", width: "all"}.get(value, "other")


class BitManipulation(InstructionCoverPackage):
    """A section of the chapter. The coverpoints common to several sections are here"""

    def upper_bits(self, cg, name, width, operand="rs1"):
        """The bits of a register above those the instruction uses"""
        self.point(cg, name, ["zero", "non_zero"], lambda t: None if operand not in t.src else "non_zero" if t.src[operand] >> width else "zero")

    def values(self, cg, enc, width, signed=True, result=True):
        """The class of each source, and of the result"""
        for name in ("rs1", "rs2"):
            if name in enc.operands:
                self.value(cg, f"{name}_value", width, lambda t, name=name: t.src.get(name, None), signed)
        if result:
            self.value(cg, "result", width, lambda t: t.dst.get("rd", None), signed)


class AddressGeneration(BitManipulation):

    def __init__(self) -> None:
        super().__init__("address_generation", ADDRESS)

    def build(self, mnemonic, enc, cg):
        word = mnemonic.endswith(".uw")
        shamt = immediate(enc)

        def index(t):
            """Index, and the amount it is shifted by"""
            if "rs1" not in t.src:
                return None, None
            shift = t.instr.operands[shamt] if shamt else int(mnemonic[2]) if mnemonic.startswith("sh") else 0
            return zext(t.src["rs1"], 32 if word else XLEN), shift

        self.registers(cg, enc, ["rd", "rs1", "rs2"])

        if word:
            self.value(cg, "rs1_value", 32, lambda t: t.src.get("rs1", None), signed=False)
            self.upper_bits(cg, "upper_bits", 32)
        else:
            self.value(cg, "rs1_value", XLEN, lambda t: t.src.get("rs1", None))

        if "rs2" in enc.operands:
            self.value(cg, "rs2_value", XLEN, lambda t: t.src.get("rs2", None))

        if shamt or not word:
            def shifted_out(t):
                value, shift = index(t)
                return None if value is None else "non_zero" if (value << shift) >> XLEN else "zero"

            self.point(cg, "shifted_out", ["zero", "non_zero"], shifted_out)

        if "rs2" in enc.operands:
            def carry(t):
                value, shift = index(t)
                if value is None or "rs2" not in t.src:
                    return None
                return "carry" if zext(value << shift, XLEN) + zext(t.src["rs2"], XLEN) >> XLEN else "no_carry"

            self.point(cg, "carry", ["no_carry", "carry"], carry)

        # A shifted word has 32 bits which can be set, none further apart than 31 : it is not all ones, nor
        # the most positive value or the one below it, nor the most negative value plus one
        classes = [c for c in SIGNED_CLASSES if not (shamt and c in ("minus_one", "max", "max_minus_one", "min_plus_one"))]
        self.point(cg, "result", classes, lambda t: value_class(t.dst.get("rd", None), XLEN))


class LogicalWithNegate(BitManipulation):

    def __init__(self) -> None:
        super().__init__("logical_with_negate", LOGICAL)

    def build(self, mnemonic, enc, cg):
        self.registers(cg, enc, ["rd", "rs1", "rs2"])
        self.values(cg, enc, XLEN)


class Count(BitManipulation):

    def __init__(self) -> None:
        super().__init__("count", COUNT)

    def build(self, mnemonic, enc, cg):
        width = 32 if mnemonic.endswith("w") else XLEN
        op = mnemonic.removesuffix("w")

        def count(t):
            if "rs1" not in t.src:
                return None
            value = zext(t.src["rs1"], width)
            if op == "cpop":
                return bin(value).count("1")
            if value == 0:
                return width
            return width - value.bit_length() if op == "clz" else (value & -value).bit_length() - 1

        self.point(cg, "count", ["zero", "one", "other", "all"], lambda t: {None: None, "max": "other"}.get(extreme(count(t), width), extreme(count(t), width)))
        self.value(cg, "rs1_value", width, lambda t: t.src.get("rs1", None))
        if width < XLEN:
            self.upper_bits(cg, "upper_bits", width)
        self.registers(cg, enc, ["rd", "rs1"])


class MinimumMaximum(BitManipulation):

    def __init__(self) -> None:
        super().__init__("minimum_maximum", MIN_MAX)

    def build(self, mnemonic, enc, cg):
        signed = MIN_MAX[mnemonic]
        ext = sext if signed else zext

        def comparison(t):
            if "rs1" not in t.src or "rs2" not in t.src:
                return None
            return relation(ext(t.src["rs1"], XLEN), ext(t.src["rs2"], XLEN))

        def signs(t):
            if "rs1" not in t.src or "rs2" not in t.src:
                return None
            a, b = t.src["rs1"] >> (XLEN - 1) & 1, t.src["rs2"] >> (XLEN - 1) & 1
            return ("both_clear", "rs2_set", "rs1_set", "both_set")[a * 2 + b]

        self.point(cg, "comparison", ["less", "equal", "greater"], comparison)
        self.point(cg, "signs", ["both_clear", "rs2_set", "rs1_set", "both_set"], signs)
        self.values(cg, enc, XLEN, signed, result=False)
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class Extension(BitManipulation):

    def __init__(self) -> None:
        super().__init__("extension", EXTEND)

    def build(self, mnemonic, enc, cg):
        bits = EXTEND[mnemonic]

        if mnemonic.startswith("sext"):
            self.point(cg, "sign", ["negative", "zero", "positive"],
                       lambda t: None if "rs1" not in t.src else relation(sext(t.src["rs1"], bits), 0).replace("less", "negative").replace("equal", "zero").replace("greater", "positive"))
        else:
            self.point(cg, "value", ["zero", "top_bit_clear", "top_bit_set"],
                       lambda t: None if "rs1" not in t.src else "zero" if zext(t.src["rs1"], bits) == 0 else "top_bit_set" if t.src["rs1"] >> (bits - 1) & 1 else "top_bit_clear")

        self.upper_bits(cg, "upper_bits", bits)
        self.registers(cg, enc, ["rd", "rs1"])


class Rotation(BitManipulation):

    def __init__(self) -> None:
        super().__init__("rotation", ROTATE)

    def build(self, mnemonic, enc, cg):
        width = 32 if mnemonic.endswith("w") else XLEN

        self.point(cg, "rotate_amount", ["zero", "one", "other", "max"], lambda t: extreme(amount(t, enc, width), width))
        if "rs2" in enc.operands:
            self.upper_bits(cg, "upper_bits", width.bit_length() - 1, "rs2")
        # rs2 is the amount, not a value with a class
        self.value(cg, "rs1_value", width, lambda t: t.src.get("rs1", None))
        self.value(cg, "result", width, lambda t: t.dst.get("rd", None))
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class OrCombine(BitManipulation):

    def __init__(self) -> None:
        super().__init__("or_combine", ["orc.b"])

    def build(self, mnemonic, enc, cg):
        names = [f"byte{i}" for i in range(XLEN // 8)]

        def mask(t, zero):
            if "rs1" not in t.src:
                return None
            return sum(1 << i for i in range(XLEN // 8) if ((t.src["rs1"] >> (8 * i)) & 0xff == 0) == zero)

        def single_bit(t):
            # More than one bin can be hit : bit 0 lowest, bit 1 middle, bit 2 highest
            if "rs1" not in t.src:
                return None
            hit = 0
            for i in range(XLEN // 8):
                byte = (t.src["rs1"] >> (8 * i)) & 0xff
                if byte and byte & (byte - 1) == 0:
                    hit |= 1 if byte == 0x01 else 4 if byte == 0x80 else 2
            return hit

        self.flags(cg, "zero_bytes", names, lambda t: mask(t, True))
        self.flags(cg, "set_bytes", names, lambda t: mask(t, False))
        self.flags(cg, "single_bit", ["lowest", "middle", "highest"], single_bit, none=None)
        self.registers(cg, enc, ["rd", "rs1"])


class ByteReverse(BitManipulation):

    def __init__(self) -> None:
        super().__init__("byte_reverse", ["rev8"])

    def build(self, mnemonic, enc, cg):
        def order(t):
            if "rs1" not in t.src:
                return None
            value = zext(t.src["rs1"], XLEN)
            if value == int.from_bytes(value.to_bytes(XLEN // 8, "little"), "big"):
                return "symmetric"
            if value >> 8 == 0:
                return "lowest_only"
            return "highest_only" if zext(value, XLEN - 8) == 0 else "other"

        self.point(cg, "bytes", ["symmetric", "lowest_only", "highest_only", "other"], order)
        self.values(cg, enc, XLEN)
        self.registers(cg, enc, ["rd", "rs1"])


class CarryLessMultiplication(BitManipulation):

    def __init__(self) -> None:
        super().__init__("carry_less_multiplication", CARRY_LESS)

    def build(self, mnemonic, enc, cg):
        def top_bits(t):
            if "rs1" not in t.src or "rs2" not in t.src:
                return None
            a, b = t.src["rs1"] >> (XLEN - 1) & 1, t.src["rs2"] >> (XLEN - 1) & 1
            return ("neither", "rs2", "rs1", "both")[a * 2 + b]

        self.values(cg, enc, XLEN, signed=False, result=False)
        self.point(cg, "result", ["zero", "non_zero"], lambda t: None if "rd" not in t.dst else "non_zero" if t.dst["rd"] else "zero")
        self.point(cg, "top_bits", ["neither", "rs1", "rs2", "both"], top_bits)
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class SingleBit(BitManipulation):

    def __init__(self) -> None:
        super().__init__("single_bit", SINGLE_BIT)

    def build(self, mnemonic, enc, cg):
        def bit(t):
            index = amount(t, enc, XLEN)
            return None if index is None or "rs1" not in t.src else "set" if t.src["rs1"] >> index & 1 else "clear"

        self.point(cg, "index", ["zero", "one", "other", "max"], lambda t: extreme(amount(t, enc, XLEN), XLEN))
        if "rs2" in enc.operands:
            self.upper_bits(cg, "upper_bits", XLEN.bit_length() - 1, "rs2")
        self.point(cg, "bit", ["clear", "set"], bit)
        self.value(cg, "rs1_value", XLEN, lambda t: t.src.get("rs1", None))
        if mnemonic.startswith("bext"):
            self.point(cg, "result", ["zero", "one"], lambda t: None if "rd" not in t.dst else "one" if t.dst["rd"] else "zero")
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


for package in (AddressGeneration, LogicalWithNegate, Count, MinimumMaximum, Extension, Rotation, OrCombine, ByteReverse, CarryLessMultiplication, SingleBit):
    COVERPACKAGES.append(package())

for extension in {extension_name(v.extension) for v in ISA.values()}:
    if extension in EXTENSIONS:
        describe(f"ISA/{extension}", f"{EXTENSIONS[extension]} {'Part of the B extension. ' if extension != 'Zbc' else ''}The instructions executed, their operands, and what each does.")
