"""
Scalar Cryptography Extensions
==============================

The instructions which make AES, SHA-2, SM3 and SM4 fast and constant time in software, and the
bit manipulation only cryptography needs. A cipher or hash gives no special values to look for
in a result, so the coverage is of what an implementation can get wrong : the part of a register
an instruction uses and the part it must ignore, the byte a selector picks, an index beyond a
table, a round number which is reserved.

Specification
-------------

- Unprivileged ISA, *Cryptography Extensions: Scalar & Entropy Source Instructions* : *Zbkb -
  Bitmanip instructions for Cryptography*, *Zbkx - Crossbar permutation instructions*, *Zknd -
  NIST Suite: AES Decryption*, *Zkne - NIST Suite: AES Encryption*, *Zknh - NIST Suite: Hash
  Function Instructions*, *Zksed - ShangMi Suite: SM4 Block Cipher Instructions*, *Zksh -
  ShangMi Suite: SM3 Hash Function Instructions*, and the page of each instruction

Requires
--------

- Zbkb, Zbkx, Zknd, Zkne, Zknh, Zksed or Zksh, each of which has only its own covergroups. Zkn is
  Zbkb, Zbkc, Zbkx, Zkne, Zknd and Zknh; Zks is Zbkb, Zbkc, Zbkx, Zksed and Zksh; Zk is Zkn, Zkr
  and Zkt
- The commit log (spike -l --log-commits), except for registers

The instructions Zbkb and Zbkc share with Zbb and Zbc (the rotations, andn, orn, xnor, rev8,
clmul and clmulh) are covered as those of the B extension, beneath whichever extension the
processor has.

Coverage
--------

``ISA/Zbkb/pack/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The lower halves of two registers packed into one : the lower half of rs1 below the lower half
of rs2.

:Section: *Zbkb - Bitmanip instructions for Cryptography*, the pages of pack, packh and packw
:Instructions: pack packh; RV64 : packw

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
     - The extreme and special values of the part of each register which is packed : half of
       it for pack, a byte for packh, a halfword for packw
   * - rs1_upper_bits, rs2_upper_bits
     - All
     - zero, non_zero
     - The rest of each register, which is discarded
   * - sign
     - packw
     - clear, set
     - Bit 31 of the word made, which is the top bit of the halfword of rs2 : the result is
       sign extended from it
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also a source, or a value is packed with itself

On a processor which also has Zbb, pack (RV32) or packw (RV64) with a second source of x0 is
zext.h, and is covered as that : x0 is then not a register the operand coverage of rs2 has.

``ISA/Zbkb/bit_reverse/brev8``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The order of the bits of each byte reversed.

:Section: *Zbkb - Bitmanip instructions for Cryptography*, the page of brev8
:Instructions: brev8

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - bytes
     - All
     - symmetric, changed
     - Every byte is its own reverse, so the value is unchanged, or one is not
   * - single_bit
     - All
     - lowest, middle, highest
     - A byte with one bit set, by the position of the bit in it : the lowest moves to the
       highest, and the highest to the lowest
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand
   * - registers
     - All
     - different, same
     - The destination is also the source

``ISA/Zbkb/interleave/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The bits of the two halves of a register interleaved, and separated again.

:Section: *Zbkb - Bitmanip instructions for Cryptography*, the pages of zip and unzip
:Instructions: RV32 : zip unzip

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - halves
     - All
     - neither, lower, upper, both
     - Which half of the separated value has a bit set : the lower and upper halves of the
       operand of zip, the even and odd bits of the operand of unzip
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand
   * - registers
     - All
     - different, same
     - The destination is also the source

``ISA/Zbkx/crossbar_permutation/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A lookup in a table held in a register : each nibble or byte of rs2 is an index into the
nibbles or bytes of rs1, and an index beyond the table gives zero.

:Section: *Zbkx - Crossbar permutation instructions*
:Instructions: xperm4 xperm8

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - index
     - All
     - first, middle, last, out_of_range
     - The indices of rs2 : the first and last entries of the table, one between, and one
       beyond it. A sample hits the bin of each kind of index it has. xperm4 on RV64 has no
       index beyond the table : a nibble can index all sixteen
   * - rs1_value
     - All
     - zero, one, other, max_minus_one, max
     - The extreme and special values of the table
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also a source, or a table is indexed by itself

``ISA/<extension>/aes/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A round of AES, its inverse, and the key schedule. RV64 holds half the state in a register;
RV32 works on one byte of it at a time.

:Section: *Zkne - NIST Suite: AES Encryption*, *Zknd - NIST Suite: AES Decryption*
:Instructions: RV64 : aes64es aes64esm (Zkne) aes64ds aes64dsm aes64im (Zknd) aes64ks1i
 aes64ks2 (either); RV32 : aes32esi aes32esmi (Zkne) aes32dsi aes32dsmi (Zknd)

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
     - The extreme and special values of each source. All zeros and all ones are the ends of
       the S-box
   * - selected_byte
     - The RV32 instructions
     - zero, other, ones
     - The byte of rs2 which the bs field selects
   * - round
     - aes64ks1i
     - first, middle, last, no_rotation
     - The round number : 0 to 9 give a round constant, 0 the first and 9 the last. 10 gives no
       constant and no rotation, as the key schedule of AES-256 needs
   * - encoding
     - aes64ks1i
     - instruction, reserved
     - A round number above 10 is reserved
   * - exception
     - aes64ks1i
     - none, illegal_instruction
     - The reserved encoding is refused
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same (one source : different, same)
     - The destination is also a source : a round is usually computed in place

``ISA/Zknh/sha2/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The sigma and sum functions of SHA-256 and SHA-512. Those of SHA-256 work on a word; those of
SHA-512 on a doubleword, which RV32 holds in two registers.

:Section: *Zknh - NIST Suite: Hash Function Instructions*
:Instructions: sha256sig0 sha256sig1 sha256sum0 sha256sum1; RV64 : sha512sig0 sha512sig1
 sha512sum0 sha512sum1; RV32 : sha512sig0h sha512sig0l sha512sig1h sha512sig1l sha512sum0r
 sha512sum1r

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - rs1_value, rs2_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of each source, at the width the function works on. One
       set bit shows where each rotation and shift sends it
   * - upper_bits
     - sha256, on RV64
     - zero, non_zero
     - The upper half of the operand, which a function on a word must ignore
   * - result_sign
     - sha256, on RV64
     - clear, set
     - Bit 31 of the result, which the upper half of the register is extended from
   * - registers
     - All
     - different, same; with two sources all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also a source

``ISA/Zksed/sm4/<mnemonic>``, ``ISA/Zksh/sm3/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A round of the SM4 block cipher and of its key schedule, one byte at a time, and the
permutations of the SM3 hash. All work on a word.

:Section: *Zksed - ShangMi Suite: SM4 Block Cipher Instructions*, *Zksh - ShangMi Suite: SM3
 Hash Function Instructions*
:Instructions: sm4ed sm4ks (Zksed); sm3p0 sm3p1 (Zksh)

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - selected_byte
     - sm4ed sm4ks
     - zero, other, ones
     - The byte of rs2 which the bs field selects
   * - rs1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the word
   * - upper_bits
     - All, on RV64
     - zero, non_zero
     - The upper half of the operand, which is ignored
   * - result_sign
     - All, on RV64
     - clear, set
     - Bit 31 of the result, which the upper half of the register is extended from
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same (sm3 : different, same)
     - The destination is also a source

Limits
------

- Zkt, that the time an instruction takes does not depend on its data, is not in a trace
- The entropy source of Zkr is a CSR : seed is covered with the CSRs (``CSR/Unprivileged/seed``)
- Every value of a bs field or round number is covered by the operands of the instruction
"""

from avl_riscv_coverage import COVERPACKAGES, ISA, InstructionCoverPackage, describe, extension_name, xlen, zext

XLEN = xlen()

# Bits of each register which are packed
PACK = {"pack": XLEN // 2, "packh": 8, "packw": 16}

AES = ["aes64es", "aes64esm", "aes64ds", "aes64dsm", "aes64im", "aes64ks1i", "aes64ks2", "aes32esi", "aes32esmi", "aes32dsi", "aes32dsmi"]

SHA256 = ["sha256sig0", "sha256sig1", "sha256sum0", "sha256sum1"]
SHA512 = ["sha512sig0", "sha512sig1", "sha512sum0", "sha512sum1", "sha512sig0h", "sha512sig0l", "sha512sig1h", "sha512sig1l", "sha512sum0r", "sha512sum1r"]

EXTENSIONS = {
    "Zbkb": "Bit manipulation for cryptography : rotations, logic with negation, packing, and reversal of bits and bytes.",
    "Zbkc": "Carry-less multiplication for cryptography : the multiplication of GCM.",
    "Zbkx": "Crossbar permutation : a lookup in a table held in a register, in constant time.",
    "Zknd": "AES decryption, and the key schedule.",
    "Zkne": "AES encryption, and the key schedule.",
    "Zknh": "The hash functions SHA-256 and SHA-512.",
    "Zksed": "The SM4 block cipher.",
    "Zksh": "The SM3 hash function.",
}


class Cryptography(InstructionCoverPackage):
    """A section of the chapter. The coverpoints common to several sections are here"""

    def word(self, cg, enc):
        """An instruction which works on the word in rs1 : its value and, where a register is wider, what is above it and the sign the result is extended from"""
        self.value(cg, "rs1_value", 32, lambda t: t.src.get("rs1", None))
        if XLEN > 32:
            self.point(cg, "upper_bits", ["zero", "non_zero"], lambda t: None if "rs1" not in t.src else "non_zero" if t.src["rs1"] >> 32 else "zero")
            self.point(cg, "result_sign", ["clear", "set"], lambda t: None if "rd" not in t.dst else "set" if t.dst["rd"] >> 31 & 1 else "clear")

    def selected_byte(self, cg):
        """The byte of rs2 which the bs field of an instruction selects"""
        def fn(t):
            if "rs2" not in t.src:
                return None
            byte = t.src["rs2"] >> (8 * t.instr.operands["bs"]) & 0xff
            return {0: "zero", 0xff: "ones"}.get(byte, "other")

        self.point(cg, "selected_byte", ["zero", "other", "ones"], fn)

    def single_bit(self, cg):
        """Bytes of rs1 with one bit set, by where in the byte the bit is. More than one bin can be hit"""
        def fn(t):
            if "rs1" not in t.src:
                return None
            hit = 0
            for i in range(XLEN // 8):
                byte = (t.src["rs1"] >> (8 * i)) & 0xff
                if byte and byte & (byte - 1) == 0:
                    hit |= 1 if byte == 0x01 else 4 if byte == 0x80 else 2
            return hit

        self.flags(cg, "single_bit", ["lowest", "middle", "highest"], fn, none=None)


class Pack(Cryptography):

    def __init__(self) -> None:
        super().__init__("pack", PACK)

    def build(self, mnemonic, enc, cg):
        bits = PACK[mnemonic]

        for name in ("rs1", "rs2"):
            self.value(cg, f"{name}_value", bits, lambda t, name=name: t.src.get(name, None), signed=False)
        for name in ("rs1", "rs2"):
            self.point(cg, f"{name}_upper_bits", ["zero", "non_zero"], lambda t, name=name: None if name not in t.src else "non_zero" if t.src[name] >> bits else "zero")
        if mnemonic == "packw":
            self.point(cg, "sign", ["clear", "set"], lambda t: None if "rs2" not in t.src else "set" if t.src["rs2"] >> (bits - 1) & 1 else "clear")
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class BitReverse(Cryptography):

    def __init__(self) -> None:
        super().__init__("bit_reverse", ["brev8"])

    def build(self, mnemonic, enc, cg):
        def symmetric(t):
            if "rs1" not in t.src:
                return None
            value = zext(t.src["rs1"], XLEN).to_bytes(XLEN // 8, "little")
            return "symmetric" if all(b == int(f"{b:08b}"[::-1], 2) for b in value) else "changed"

        self.point(cg, "bytes", ["symmetric", "changed"], symmetric)
        self.single_bit(cg)
        self.value(cg, "rs1_value", XLEN, lambda t: t.src.get("rs1", None))
        self.registers(cg, enc, ["rd", "rs1"])


class Interleave(Cryptography):

    def __init__(self) -> None:
        super().__init__("interleave", ["zip", "unzip"])

    def build(self, mnemonic, enc, cg):
        half = XLEN // 2
        even = sum(1 << i for i in range(0, XLEN, 2))

        def halves(t):
            if "rs1" not in t.src:
                return None
            value = zext(t.src["rs1"], XLEN)
            lower, upper = (value & ((1 << half) - 1), value >> half) if mnemonic == "zip" else (value & even, value & (even << 1))
            return ("neither", "lower", "upper", "both")[(1 if lower else 0) + (2 if upper else 0)]

        self.point(cg, "halves", ["neither", "lower", "upper", "both"], halves)
        self.value(cg, "rs1_value", XLEN, lambda t: t.src.get("rs1", None))
        self.registers(cg, enc, ["rd", "rs1"])


class CrossbarPermutation(Cryptography):

    def __init__(self) -> None:
        super().__init__("crossbar_permutation", ["xperm4", "xperm8"])

    def build(self, mnemonic, enc, cg):
        bits = int(mnemonic[-1])
        entries = XLEN // bits

        def index(t):
            # More than one bin can be hit : bit 0 first, 1 middle, 2 last, 3 out of range
            if "rs2" not in t.src:
                return None
            hit = 0
            for i in range(entries):
                n = (t.src["rs2"] >> (bits * i)) & ((1 << bits) - 1)
                hit |= 1 if n == 0 else 4 if n == entries - 1 else 8 if n >= entries else 2
            return hit

        # A nibble can index every one of the sixteen nibbles of a 64 bit register
        self.flags(cg, "index", ["first", "middle", "last"] + (["out_of_range"] if entries < 1 << bits else []), index, none=None)
        self.value(cg, "rs1_value", XLEN, lambda t: t.src.get("rs1", None), signed=False)
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class Aes(Cryptography):

    def __init__(self) -> None:
        super().__init__("aes", AES)

    def build(self, mnemonic, enc, cg):
        self.value(cg, "rs1_value", XLEN, lambda t: t.src.get("rs1", None), signed=False)
        if "rs2" in enc.operands:
            self.value(cg, "rs2_value", XLEN, lambda t: t.src.get("rs2", None), signed=False)
        if "bs" in enc.operands:
            self.selected_byte(cg)

        if mnemonic == "aes64ks1i":
            self.point(cg, "round", ["first", "middle", "last", "no_rotation"],
                       lambda t: {0: "first", 9: "last", 10: "no_rotation"}.get(t.instr.operands["rnum"], "middle" if t.instr.operands["rnum"] < 10 else None))
            self.point(cg, "encoding", ["instruction", "reserved"], lambda t: "reserved" if t.instr.operands["rnum"] > 10 else "instruction")
            self.exception(cg, ["illegal_instruction"])

        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class Sha2(Cryptography):

    def __init__(self) -> None:
        super().__init__("sha2", SHA256 + SHA512)

    def build(self, mnemonic, enc, cg):
        if mnemonic in SHA256:
            self.word(cg, enc)
        else:
            for name in ("rs1", "rs2"):
                if name in enc.operands:
                    self.value(cg, f"{name}_value", XLEN, lambda t, name=name: t.src.get(name, None))
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class Sm4(Cryptography):

    def __init__(self) -> None:
        super().__init__("sm4", ["sm4ed", "sm4ks"])

    def build(self, mnemonic, enc, cg):
        self.selected_byte(cg)
        self.word(cg, enc)
        self.registers(cg, enc, ["rd", "rs1", "rs2"])


class Sm3(Cryptography):

    def __init__(self) -> None:
        super().__init__("sm3", ["sm3p0", "sm3p1"])

    def build(self, mnemonic, enc, cg):
        self.word(cg, enc)
        self.registers(cg, enc, ["rd", "rs1"])


for package in (Pack, BitReverse, Interleave, CrossbarPermutation, Aes, Sha2, Sm4, Sm3):
    COVERPACKAGES.append(package())

for extension in {extension_name(v.extension) for v in ISA.values()}:
    if extension in EXTENSIONS:
        describe(f"ISA/{extension}", f"{EXTENSIONS[extension]} The instructions executed, their operands, and what each does.")
