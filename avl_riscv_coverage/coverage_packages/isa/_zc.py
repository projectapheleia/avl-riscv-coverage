"""
"Zc*" Extensions for Code Size Reduction
========================================

The 16-bit instructions added to those of C for small code : more loads, stores and extensions
(Zcb), the entry and exit of a function in one instruction (Zcmp), and jumps through a table
(Zcmt).

Specification
-------------

- Unprivileged ISA, *"Zc\\*" Extension for Code Size Reduction* : *Zcb*, *Zcmp* (*PUSH/POP
  Register Instructions*, and the pages of cm.push, cm.pop, cm.popret, cm.popretz, cm.mvsa01 and
  cm.mva01s), *Zcmt* (*jvt overview*, *Table Jump Overview*, and the pages of cm.jt and cm.jalt)

Requires
--------

- Zcb, Zcmp or Zcmt. Each has only its own covergroups. Zcmp and Zcmt use the encodings of the
  compressed double precision loads and stores, so a processor has them or C with D, not both
- The commit log (spike -l --log-commits), except for the encoding of an instruction

Zca, Zcf and Zcd are the instructions of C, and are covered as C.

Coverage
--------

``ISA/Zcb/load_store/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Loads and stores of a byte or halfword, with an offset of no more than three.

:Section: *Zcb*
:Instructions: c.lbu c.lhu c.lh c.sb c.sh

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - value
     - All
     - zero, top_bit_clear, top_bit_set (c.lbu c.lhu); negative, zero, positive (c.lh); min,
       negative, minus_one, zero, one, positive, max (c.sb c.sh)
     - The value loaded, with its top bit set to tell zero extension from sign extension, or
       the byte or halfword stored
   * - alignment
     - c.lhu c.lh c.sh
     - aligned, offset_1
     - The address is a multiple of two, or is not. The offset of the instruction is always
       even, so only the base register can make it odd
   * - registers
     - All
     - different, same
     - The register loaded or stored is also the base
   * - exception
     - All
     - none, access_fault; and page_fault with S; and address_misaligned for the halfwords
     - As the loads and stores of the base ISA

``ISA/Zcb/computational/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

16-bit forms of extension, inversion and multiplication, each of which needs the extension the
32-bit instruction belongs to : Zbb for c.zext.h, c.sext.b and c.sext.h, Zba for c.zext.w, M or
Zmmul for c.mul.

:Section: *Zcb*
:Instructions: c.zext.b c.sext.b c.zext.h c.sext.h c.not c.mul; RV64 : c.zext.w

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sign
     - c.sext.b c.sext.h
     - negative, zero, positive
     - The byte or halfword extended : its sign fills the register
   * - value
     - c.zext.b c.zext.h c.zext.w
     - zero, top_bit_clear, top_bit_set
     - The byte, halfword or word extended. With its top bit set, zero extension differs from
       sign extension
   * - upper_bits
     - The extensions
     - zero, non_zero
     - The bits of the register above the part extended, which are discarded
   * - rs1_value
     - c.not c.mul
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand
   * - rs2_value
     - c.mul
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the multiplier
   * - result
     - c.not c.mul
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the result
   * - registers
     - c.mul
     - different, same
     - A value is multiplied by itself

``ISA/Zcmp/push_pop/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The entry and exit of a function : save or restore the return address and up to twelve saved
registers, and move the stack pointer, in one instruction.

:Section: *Zcmp*, *PUSH/POP Register Instructions*
:Instructions: cm.push cm.pop cm.popret cm.popretz

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - register_list
     - All
     - ra, ra_s0, ra_s0_s1 ... ra_s0_s9, ra_s0_s11
     - The registers saved or restored. There is no list which ends at s10 : s10 and s11 are
       saved together
   * - extra_stack
     - All
     - 0, 16, 32, 48
     - The bytes the stack pointer moves beyond those the registers need, rounded up to
       sixteen
   * - register_listXextra_stack
     - All
     - Each list with each amount
     - Every size of stack frame : the size the registers need changes with the list
   * - stack_alignment
     - All
     - aligned, unaligned
     - The stack pointer is a multiple of sixteen, as the calling convention keeps it, or is not
   * - exception
     - All
     - none, access_fault; and page_fault with S
     - A store of cm.push, or a load of a pop, faults. The instruction is a sequence of loads
       or stores : one which faults part of the way through has changed memory, or registers,
       but not the stack pointer, and is executed again from the start

``ISA/Zcmp/move/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Two registers moved at once, between the argument registers a0 and a1 and two saved registers.

:Section: *Zcmp*, the pages of cm.mvsa01 and cm.mva01s
:Instructions: cm.mvsa01 cm.mva01s

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - registers
     - All
     - different, same
     - The two saved registers named. cm.mva01s can copy one to both a0 and a1. For cm.mvsa01
       same is not an instruction : the encoding is reserved
   * - a0_value, a1_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values moved to or from each argument register
   * - exception
     - cm.mvsa01
     - none, illegal_instruction
     - The reserved encoding, both saved registers the same, is refused

``ISA/Zcmt/table_jump/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A jump to an address held in a table, whose base is the jvt CSR. The first 32 entries are
jumped to (cm.jt) and the rest are called, linking to ra (cm.jalt) : they are one encoding, so
the coverage of both is under cm.jalt.

:Section: *Zcmt*, *Table Jump Overview*
:Instructions: cm.jt cm.jalt

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - instruction
     - All
     - cm.jt, cm.jalt
     - Which instruction the index makes the encoding : a jump, or a call
   * - index
     - All
     - jt_first, jt_middle, jt_last, jalt_first, jalt_middle, jalt_last
     - The entry of the table, at each end of the range of each instruction : 0 and 31, 32 and
       255
   * - table_mode
     - All
     - jump_table, reserved
     - The mode field of jvt. Only zero is defined : with any other the instruction is reserved
   * - exception
     - All
     - none, illegal_instruction, access_fault; and page_fault with S
     - The entry is fetched with execute permission, so a table which cannot be executed raises
       an instruction fault. An illegal instruction is the reserved mode
"""

from avl_riscv_coverage import COVERPACKAGES, ISA, InstructionCoverPackage, describe, extension_name, modes, relation, sext, xlen, zext

XLEN = xlen()

MEMORY = {"c.lbu": 1, "c.lhu": 2, "c.lh": 2, "c.sb": 1, "c.sh": 2}

# Bits extended, and whether with the sign
EXTEND = {"c.zext.b": (8, False), "c.sext.b": (8, True), "c.zext.h": (16, False), "c.sext.h": (16, True), "c.zext.w": (32, False)}

# The lists of registers of Zcmp, by the value of the rlist field. 0-3 are reserved
REGISTER_LISTS = {4: "ra", 5: "ra_s0"} | {n: f"ra_s0_s{n - 5}" for n in range(6, 15)} | {15: "ra_s0_s11"}

EXTENSIONS = {
    "Zcb": "More 16-bit instructions : loads and stores of bytes and halfwords, sign and zero extension, inversion and multiplication.",
    "Zcmp": "The entry and exit of a function in a 16-bit instruction : push and pop of the return address and saved registers, and moves of two registers at once.",
    "Zcmt": "Jumps and calls through a table of addresses, in a 16-bit instruction.",
}

FAULTS = ["access_fault"] + (["page_fault"] if "S" in modes() else [])


class LoadStore(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("load_store", MEMORY)

    def build(self, mnemonic, enc, cg):
        size = MEMORY[mnemonic]

        if mnemonic.startswith("c.s"):
            self.value(cg, "value", 8 * size, lambda t: t.src.get("rs2_p", None))
        elif mnemonic.endswith("u"):
            self.point(cg, "value", ["zero", "top_bit_clear", "top_bit_set"],
                       lambda t: None if "rd_p" not in t.dst else "zero" if t.dst["rd_p"] == 0 else "top_bit_set" if t.dst["rd_p"] >> (8 * size - 1) & 1 else "top_bit_clear")
        else:
            self.point(cg, "value", ["negative", "zero", "positive"],
                       lambda t: None if "rd_p" not in t.dst else relation(sext(t.dst["rd_p"], 8 * size), 0).replace("less", "negative").replace("equal", "zero").replace("greater", "positive"))

        if size > 1:
            self.alignment(cg, size)
        self.registers(cg, enc, ["rd_p", "rs2_p", "rs1_p"])
        self.exception(cg, (["address_misaligned"] if size > 1 else []) + FAULTS)


class Computational(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("computational", list(EXTEND) + ["c.not", "c.mul"])

    def build(self, mnemonic, enc, cg):
        rs1 = "rd_rs1_p"

        if mnemonic in EXTEND:
            bits, signed = EXTEND[mnemonic]
            if signed:
                self.point(cg, "sign", ["negative", "zero", "positive"],
                           lambda t: None if rs1 not in t.src else relation(sext(t.src[rs1], bits), 0).replace("less", "negative").replace("equal", "zero").replace("greater", "positive"))
            else:
                self.point(cg, "value", ["zero", "top_bit_clear", "top_bit_set"],
                           lambda t: None if rs1 not in t.src else "zero" if zext(t.src[rs1], bits) == 0 else "top_bit_set" if t.src[rs1] >> (bits - 1) & 1 else "top_bit_clear")
            self.point(cg, "upper_bits", ["zero", "non_zero"], lambda t: None if rs1 not in t.src else "non_zero" if t.src[rs1] >> bits else "zero")
            return

        self.value(cg, "rs1_value", XLEN, lambda t: t.src.get(rs1, None))
        if mnemonic == "c.mul":
            self.value(cg, "rs2_value", XLEN, lambda t: t.src.get("rs2_p", None))
            self.registers(cg, enc, [rs1, "rs2_p"])
        self.value(cg, "result", XLEN, lambda t: t.dst.get(rs1, None))


class PushPop(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("push_pop", ["cm.push", "cm.pop", "cm.popret", "cm.popretz"])

    def build(self, mnemonic, enc, cg):
        def stack_alignment(t):
            # The stack pointer moves by a multiple of sixteen : it is aligned after if it was before
            return None if "x2" not in t.writes else "unaligned" if t.writes["x2"] % 16 else "aligned"

        cp_list = self.point(cg, "register_list", list(REGISTER_LISTS.values()), lambda t: REGISTER_LISTS.get(t.instr.operands["c_rlist"], None))
        cp_extra = self.point(cg, "extra_stack", ["0", "16", "32", "48"], lambda t: str(16 * t.instr.operands["c_spimm"]))
        cg.add_covercross("register_listXextra_stack", cp_list, cp_extra)
        self.point(cg, "stack_alignment", ["aligned", "unaligned"], stack_alignment)
        self.exception(cg, FAULTS)


class Move(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("move", ["cm.mvsa01", "cm.mva01s"])

    def build(self, mnemonic, enc, cg):
        def moved(t, n):
            """The value moved to or from an argument register, from the register written"""
            if mnemonic == "cm.mva01s":
                return t.writes.get(f"x{10 + n}", None)
            return t.writes.get(f"x{t.instr.operands['c_sreg1' if n == 0 else 'c_sreg2']}", None)

        # For cm.mvsa01 the same register is a reserved encoding, so which it was is not covered
        self.registers(cg, enc, ["c_sreg1", "c_sreg2"], each_register=mnemonic == "cm.mva01s")
        self.value(cg, "a0_value", XLEN, lambda t: moved(t, 0))
        self.value(cg, "a1_value", XLEN, lambda t: moved(t, 1))
        if mnemonic == "cm.mvsa01":
            self.exception(cg, ["illegal_instruction"])


class TableJump(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("table_jump", ["cm.jalt"])

    def build(self, mnemonic, enc, cg):
        def index(t):
            i = t.instr.operands["c_index"]
            kind, first, last = ("jt", 0, 31) if i < 32 else ("jalt", 32, 255)
            return f"{kind}_{'first' if i == first else 'last' if i == last else 'middle'}"

        def exception(t):
            if t.committed:
                return "none"
            return None if t.trap is None else t.trap.removeprefix("instruction_")

        self.point(cg, "instruction", ["cm.jt", "cm.jalt"], lambda t: "cm.jt" if t.instr.operands["c_index"] < 32 else "cm.jalt")
        self.point(cg, "index", ["jt_first", "jt_middle", "jt_last", "jalt_first", "jalt_middle", "jalt_last"], index)
        self.point(cg, "table_mode", ["jump_table", "reserved"], lambda t: None if "jvt" not in t.state else "reserved" if t.state["jvt"] & 0x3f else "jump_table")
        self.point(cg, "exception", ["none", "illegal_instruction"] + FAULTS, exception)


for package in (LoadStore, Computational, PushPop, Move, TableJump):
    COVERPACKAGES.append(package())

for extension in {extension_name(v.extension) for v in ISA.values()}:
    if extension in EXTENSIONS:
        describe(f"ISA/{extension}", f"{EXTENSIONS[extension]} The instructions executed, their operands, and what each does.")
