"""
"C" Extension for Compressed Instructions
=========================================

What is particular to the compressed instructions : where instructions can now be, the encodings
which are hints or reserved, and for each instruction the coverage of the base instruction it
expands to, less whatever its encoding fixes.

Specification
-------------

- Unprivileged ISA, *"C" Extension for Compressed Instructions* : *Overview*, *Load and Store
  Instructions*, *Control Transfer Instructions*, *Integer Computational Instructions*,
  *Breakpoint Instruction*, *HINT Instructions*. Zca, with the floating point loads and stores
  of Zcf and Zcd

Requires
--------

- C, or Zca. The floating point loads and stores with F and D
- The commit log (spike -l --log-commits) for values, addresses, exceptions and modes.
  ISA/C/alignment, encoding, direction and return_address_stack need only the instruction log

Coverage
--------

``ISA/C/alignment``
~~~~~~~~~~~~~~~~~~~

Where instructions are, now that they can be 16 bits : 32-bit instructions at addresses which
are not a multiple of 4, across a page boundary, and jumps to such addresses.

:Section: *Overview*
:Instructions: Every instruction

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - instruction
     - All
     - 16_bit_aligned, 16_bit_unaligned, 32_bit_aligned, 32_bit_unaligned
     - With C instructions are aligned to 16 bits, and a 32-bit instruction can start on any
       16-bit boundary. Unaligned is an address which is not a multiple of 4
   * - page_boundary
     - 32-bit instructions
     - within, spanning
     - A 32-bit instruction whose two halves are in different 4KiB pages, and may be fetched
       with different results
   * - target
     - Jumps and taken branches
     - aligned, unaligned
     - A control transfer to an address which is not a multiple of 4, which without C would be
       misaligned

``ISA/C/encoding/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The encodings of a compressed instruction which are not the instruction : hints, which must do
nothing, and reserved encodings, which are expected to be illegal.

:Section: *HINT Instructions*, and the reserved encodings of each section
:Instructions: c.nop c.addi c.li c.lui c.mv c.add c.slli c.srli c.srai (hints); c.addi4spn
 c.addi16sp c.addiw c.lui c.lwsp c.ldsp c.jr (reserved)

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - encoding
     - All
     - instruction, hint, reserved
     - The instruction, and the encodings of it which are not the instruction. hint : the table
       of RVC HINT instructions (c.nop with an immediate, c.addi of 0, c.li c.lui c.mv c.add
       c.slli to x0, a shift by 0), which must execute as a no-op. reserved : c.addi4spn
       c.addi16sp c.lui of 0, c.addiw c.lwsp c.ldsp to x0, c.jr of x0. An instruction has the
       bins it has encodings for
   * - exception
     - All
     - none, illegal_instruction
     - A hint completes. A reserved encoding is expected to be illegal

``ISA/C/load_store/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Compressed loads and stores, relative to the stack pointer or a register : the alignment of the
address and the exceptions of the access.

:Section: *Load and Store Instructions* : *Stack-Pointer-Based Loads and Stores*, *Register-
 Based Loads and Stores*
:Instructions: c.lwsp c.swsp c.lw c.sw; RV64 : c.ldsp c.sdsp c.ld c.sd; F, D : c.flwsp c.fswsp
 c.flw c.fsw c.fldsp c.fsdsp c.fld c.fsd

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - alignment
     - All
     - aligned, offset_1 ... offset_<size - 1>
     - The offset is scaled by the size of the access, so this is the alignment of sp or of the
       base register
   * - registers
     - c.lw c.sw c.ld c.sd
     - different, same
     - The base register is also the data register
   * - exception
     - All
     - none, address_misaligned, access_fault, page_fault; the floating point loads and stores :
       and illegal_instruction
     - The exceptions of a memory access. page_fault only with S. A floating point load or
       store is illegal with the floating point state off (mstatus.FS)

``ISA/C/control_transfer/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Compressed jumps and branches : direction, whether a branch is taken, and the registers which
make a jump a call or a return.

:Section: *Control Transfer Instructions*
:Instructions: c.j c.jr c.jalr c.beqz c.bnez; RV32 : c.jal

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - direction
     - c.j c.jal c.beqz c.bnez
     - backwards, self, forwards
     - The sign of the offset. self : an offset of zero, to the instruction itself
   * - return_address_stack
     - c.jr c.jalr
     - none, pop (c.jr); push, pop_push, push_same (c.jalr)
     - The rows of the return-address stack table of the base ISA which the instruction can
       express : c.jr does not link, c.jalr always links to ra
   * - target_lsb
     - c.jr c.jalr
     - clear, set
     - The least significant bit of the target register, which the instruction must clear
   * - taken
     - c.beqz c.bnez
     - not_taken, taken
     - The outcome of the branch
   * - takenXdirection
     - c.beqz c.bnez
     - Cross of taken and direction
     - Each outcome in each direction
   * - value
     - c.beqz c.bnez
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The register compared with zero

``ISA/C/computational/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Compressed arithmetic and logical instructions : the values of the sources and of the result.

:Section: *Integer Computational Instructions* : *Integer Constant-Generation Instructions*,
 *Integer Register-Immediate Operations*, *Integer Register-Register Operations*
:Instructions: c.li c.lui c.addi c.addi16sp c.addi4spn c.slli c.srli c.srai c.andi c.mv c.add
 c.and c.or c.xor c.sub; RV64 : c.addiw c.addw c.subw

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - registers
     - Register-register
     - different, same
     - Both sources are the same register
   * - rs1_value, rs2_value
     - Instructions with the operand
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of each source. rs1 is the register which is also the
       destination
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the result

``ISA/C/breakpoint/c.ebreak``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The compressed breakpoint : executed in each privilege mode.

:Section: *Breakpoint Instruction*
:Instructions: c.ebreak

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - c.ebreak
     - M, S, U
     - The instruction has been executed in each privilege mode
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, ISA, CoverPackage, InstructionCoverPackage, modes, relation, xlen

XLEN = xlen()

LINK = (1, 5)

# Table of RVC HINT instructions : is an encoding a hint, given its operands with an excluded value.
# c.nop is the reverse - it is the immediate of 0 which is the instruction
HINTS = {m: bool for m in ("c.addi", "c.li", "c.lui", "c.mv", "c.add", "c.slli", "c.srli", "c.srai")} | {"c.nop": lambda illegal: not illegal}

# Instructions with a reserved encoding. For c.lui it is the immediate of 0 : to x0 is a hint
RESERVED = ["c.addi4spn", "c.addi16sp", "c.addiw", "c.lui", "c.lwsp", "c.ldsp", "c.jr"]

# Size of the access. Those without a base register use sp
MEMORY = {
    "c.lwsp": 4, "c.ldsp": 8, "c.flwsp": 4, "c.fldsp": 8, "c.swsp": 4, "c.sdsp": 8, "c.fswsp": 4, "c.fsdsp": 8,
    "c.lw": 4, "c.ld": 8, "c.flw": 4, "c.fld": 8, "c.sw": 4, "c.sd": 8, "c.fsw": 4, "c.fsd": 8,
}

TRANSFERS = {"jal", "jalr", "beq", "bne", "blt", "bge", "bltu", "bgeu", "c.j", "c.jal", "c.jr", "c.jalr", "c.beqz", "c.bnez"}

COMPUTATIONAL = [
    "c.li", "c.lui",
    "c.addi", "c.addiw", "c.addi16sp", "c.addi4spn", "c.slli", "c.srli", "c.srai", "c.andi",
    "c.mv", "c.add", "c.and", "c.or", "c.xor", "c.sub", "c.addw", "c.subw",
]


def compressed(mnemonics):
    """Those of a list of instructions which are part of the ISA as compressed instructions"""
    return [m for m in mnemonics if m in ISA and ISA[m].extension.startswith("C")]


def operand(enc, *prefixes):
    """Name of the first operand of an encoding which starts with one of a list of prefixes"""
    return next((n for n in enc.operands if n.startswith(prefixes)), None)


class Alignment(CoverPackage):

    def __init__(self) -> None:
        super().__init__("Alignment")

        self.trace = None

        cg = avl.Covergroup("ISA/C/alignment", None)
        self.points = [
            self.point(cg, "instruction", ["16_bit_aligned", "16_bit_unaligned", "32_bit_aligned", "32_bit_unaligned"],
                       lambda t: f"{8 * t.instr.size}_bit_{'unaligned' if t.instr.pc & 2 else 'aligned'}"),
            self.point(cg, "page_boundary", ["within", "spanning"],
                       lambda t: None if t.instr.size != 4 else "spanning" if t.instr.pc & 0xfff == 0xffe else "within"),
            self.point(cg, "target", ["aligned", "unaligned"], self.target),
        ]
        self.cg = cg

    @staticmethod
    def target(t):
        # A jump or branch not followed by the next instruction in memory was taken
        if t.next is None or t.next.instr.pc == t.instr.pc + t.instr.size or not t.committed:
            return None
        if t.instr.encoding.mnemonic not in TRANSFERS:
            return None
        return "unaligned" if t.next.instr.pc & 2 else "aligned"

    def point(self, cg, name, bins, fn):
        index = {b: i for i, b in enumerate(bins)}
        cp = cg.add_coverpoint(name, lambda: index.get(fn(self.trace), None))
        for b, i in index.items():
            cp.add_bin(b, i)
        return cp

    def sample(self, trace) -> None:
        self.trace = trace
        self.cg.sample()


class Encoding(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("encoding", compressed(dict.fromkeys(list(HINTS) + RESERVED)))

    def build(self, mnemonic, enc, cg):
        hint, reserved = HINTS.get(mnemonic, None), mnemonic in RESERVED

        def encoding(t):
            illegal = [n for n, v in t.instr.operands.items() if not enc.operands[n].is_legal(v)]
            if reserved and any(enc.operands[n].kind == "imm" or hint is None for n in illegal):
                return "reserved"
            if hint is not None and hint(illegal):
                return "hint"
            return "instruction"

        self.point(cg, "encoding", ["instruction"] + (["hint"] if hint else []) + (["reserved"] if reserved else []), encoding)
        self.exception(cg, ["illegal_instruction"])


class LoadStore(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("load_store", compressed(MEMORY))

    def build(self, mnemonic, enc, cg):
        size = MEMORY[mnemonic]

        self.alignment(cg, size)
        self.registers(cg, enc, ["rd_p", "rs2_p", "rs1_p"])
        # A floating point load or store is illegal with the floating point state off
        self.exception(cg, (["illegal_instruction"] if mnemonic.startswith("c.f") else []) +
                           ["address_misaligned", "access_fault"] + (["page_fault"] if "S" in modes() else []))


class ControlTransfer(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("control_transfer", compressed(["c.j", "c.jal", "c.jr", "c.jalr", "c.beqz", "c.bnez"]))

    def build(self, mnemonic, enc, cg):
        offset = operand(enc, "c_imm12", "c_bimm9")
        rs1 = operand(enc, "rs1", "c_rs1")

        if mnemonic == "c.jr":
            self.point(cg, "return_address_stack", ["none", "pop"], lambda t: "pop" if t.instr.operands[rs1] in LINK else "none")

        if mnemonic == "c.jalr":
            self.point(cg, "return_address_stack", ["push", "pop_push", "push_same"],
                       lambda t: "push_same" if t.instr.operands[rs1] == 1 else "pop_push" if t.instr.operands[rs1] == 5 else "push")

        if mnemonic in ("c.jr", "c.jalr"):
            self.point(cg, "target_lsb", ["clear", "set"], lambda t: None if rs1 not in t.src else "set" if t.src[rs1] & 1 else "clear")

        if mnemonic in ("c.j", "c.jal"):
            self.point(cg, "direction", ["backwards", "self", "forwards"],
                       lambda t: relation(t.instr.operands[offset], 0).replace("less", "backwards").replace("equal", "self").replace("greater", "forwards"))

        if mnemonic in ("c.beqz", "c.bnez"):
            def taken(t):
                # From the next instruction executed, unless the branch is to the next instruction
                if t.instr.operands[offset] != t.instr.size:
                    return None if t.next is None else "taken" if t.next.instr.pc != t.instr.pc + t.instr.size else "not_taken"
                if rs1 not in t.src:
                    return None
                return "taken" if (t.src[rs1] == 0) == (mnemonic == "c.beqz") else "not_taken"

            cp_taken = self.point(cg, "taken", ["not_taken", "taken"], taken)
            cp_direction = self.point(cg, "direction", ["backwards", "self", "forwards"],
                                      lambda t: relation(t.instr.operands[offset], 0).replace("less", "backwards").replace("equal", "self").replace("greater", "forwards"))
            cg.add_covercross("takenXdirection", cp_taken, cp_direction)
            self.value(cg, "value", XLEN, lambda t: t.src.get(rs1, None))


class Computational(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("computational", compressed(COMPUTATIONAL))

    def build(self, mnemonic, enc, cg):
        width = 32 if mnemonic.endswith("w") else XLEN
        rs1 = operand(enc, "rd_rs1")
        rs2 = operand(enc, "rs2", "c_rs2")

        if rs1 is not None and rs2 is not None:
            self.point(cg, "registers", ["different", "same"], lambda t: "same" if t.instr.operands[rs1] == t.instr.operands[rs2] else "different")
        if rs1 is not None:
            self.value(cg, "rs1_value", width, lambda t: t.src.get(rs1, None))
        if rs2 is not None:
            self.value(cg, "rs2_value", width, lambda t: t.src.get(rs2, None))

        # The destination may be implied (sp)
        self.value(cg, "result", XLEN, lambda t: next(iter(t.writes.values()), None) if t.committed else None)


class Breakpoint(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("breakpoint", compressed(["c.ebreak"]))

    def build(self, mnemonic, enc, cg):
        self.point(cg, "mode", modes(), lambda t: t.mode)


if any(v.extension.startswith("C") for v in ISA.values()):
    for package in (Alignment, Encoding, LoadStore, ControlTransfer, Computational, Breakpoint):
        COVERPACKAGES.append(package())
