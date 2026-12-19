"""
RV32I / RV64I Base Integer Instruction Set
==========================================

What each base integer instruction does : the values it computes with, the cases its section
singles out, and the exceptions it raises.

Specification
-------------

- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Integer Computational Instructions*,
  *Control Transfer Instructions*, *Load and Store Instructions*, *Memory Ordering
  Instructions*, *Environment Call and Breakpoints*, *HINT Instructions*
- Unprivileged ISA, *RV64I Base Integer Instruction Set* : the same sections, for the
  instructions RV64I adds
- Unprivileged ISA, *"Zihintpause" Extension for Pause Hint*

Requires
--------

- Any ISA. The RV64 instructions are covered for an RV64 processor
- The commit log (spike -l --log-commits) for every coverpoint of a value, address, exception or
  mode. Those of the encoding alone (registers, destination, idiom, link, direction,
  return_address_stack, predecessor, successor, ordering) need only the instruction log

Coverage
--------

``ISA/I/computational/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The arithmetic, logical, shift and comparison instructions : the values they compute with, and
the cases where the result is not the obvious one - overflow, a destination of x0, a shift
amount with upper bits set.

:Section: *Integer Computational Instructions*
:Instructions: addi slti sltiu xori ori andi slli srli srai lui auipc add sub sll slt sltu xor
 srl sra or and; RV64 : addiw slliw srliw sraiw addw subw sllw srlw sraw

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - registers
     - Instructions with rs1
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same (register-register); different, same
       (register-immediate)
     - The destination is also a source, or both sources are the same register
   * - destination
     - All
     - x0, register
     - A computation whose destination is x0 is a HINT, and must have no effect (*HINT
       Instructions*, *NOP Instruction*)
   * - rs1_value, rs2_value
     - Instructions with the operand
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of each source, at the width of the operation (32 bits for
       the W forms)
   * - result
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the result
   * - overflow
     - add addi addw addiw sub subw
     - none, positive, negative
     - Signed overflow in each direction. Overflow is ignored : the result is the low bits
   * - carry
     - add addi addw addiw sub subw
     - no_carry, carry (add); no_borrow, borrow (sub)
     - Unsigned carry out, which is also ignored
   * - comparison
     - slt sltu slti sltiu
     - less, equal, greater
     - rs1 against the second operand, signed or unsigned as the instruction compares. The
       result is 1 only for less
   * - shift_amount
     - sll srl sra sllw srlw sraw
     - zero, one, other, max
     - The shift amount held in the low bits of rs2 : none, one, the most, and the amounts
       between
   * - upper_bits
     - sll srl sra sllw srlw sraw
     - zero, non_zero
     - The bits of rs2 above the shift amount, which must be ignored
   * - idiom
     - addi sltiu xori sltu addiw
     - nop, mv (addi); seqz (sltiu); not (xori); snez (sltu); sext.w (addiw); other
     - The uses of the instruction which the section names as assembler pseudoinstructions

``ISA/I/control_transfer/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Jumps and branches : where they go, whether a branch is taken, what is compared, and the
registers which make a jump a call or a return.

:Section: *Control Transfer Instructions* : *Unconditional Jumps*, *Conditional Branches*
:Instructions: jal jalr beq bne blt bge bltu bgeu

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - link
     - jal jalr
     - none, ra, t0, other
     - rd is x0 (a plain jump), one of the two link registers of the calling convention, or
       another register
   * - direction
     - jal, branches
     - backwards, self, forwards
     - The sign of the offset. self : an offset of zero, to the instruction itself
   * - return_address_stack
     - jalr
     - none, pop, push, pop_push, push_same
     - Each row of the table of return-address stack prediction hints, from whether rd and rs1
       are link registers. push_same is the row where both are the same link register
   * - target_lsb
     - jalr
     - clear, set
     - The least significant bit of rs1 + offset, which the instruction must clear
   * - taken
     - Branches
     - not_taken, taken
     - The outcome of the branch
   * - takenXdirection
     - Branches
     - Cross of taken and direction
     - Each outcome in each direction : loops and forward skips
   * - comparison
     - Branches
     - less, equal, greater
     - rs1 against rs2, signed or unsigned as the instruction compares. Each condition is seen
       true and false, and equality separately from inequality
   * - signs
     - blt bge bltu bgeu
     - both_clear, rs2_set, rs1_set, both_set
     - The sign bits of the operands. Signed and unsigned comparison differ when they differ
   * - registers
     - Branches
     - different, same
     - A register compared with itself

``ISA/I/load_store/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Loads and stores : the alignment of the address, the value moved, and the exceptions an access
can raise.

:Section: *Load and Store Instructions*
:Instructions: lb lh lw lbu lhu sb sh sw; RV64 : lwu ld sd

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
     - The address is aligned to the size of the access, or each misalignment. Whether a
       misaligned access completes or traps is the choice of the execution environment
   * - value
     - Loads
     - negative, zero, positive (lb lh lw ld); zero, top_bit_clear, top_bit_set (lbu lhu lwu)
     - The value loaded, at the width of the access, so that sign extension and zero extension
       are both seen to matter
   * - value
     - Stores
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The low bits of rs2 which are stored
   * - registers
     - All
     - different, same
     - rd is the base register (loads); rs2 is the base register (stores)
   * - destination
     - Loads
     - x0, register
     - A load to x0 must still be made, and raise any exception
   * - exception
     - All
     - none, address_misaligned, access_fault, page_fault
     - The exceptions of a memory access. page_fault only with S. A byte is never misaligned : lb,
       lbu and sb have no address_misaligned

``ISA/I/memory_ordering/fence``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The fence instruction : the kinds of access it orders, and the encodings of it which the
specification names.

:Section: *Memory Ordering Instructions*; *"Zihintpause" Extension for Pause Hint*
:Instructions: fence

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - predecessor, successor
     - fence
     - none, memory, io, both
     - The kinds of access in each set : memory (R, W) and device I/O (I, O)
   * - ordering
     - fence
     - pause, fence.tso, iorw_iorw, other
     - The encodings the specification names. pause is a fence with an empty successor set,
       defined as a hint by Zihintpause

``ISA/I/environment/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

ecall and ebreak, which transfer control to the execution environment : executed in each
privilege mode.

:Section: *Environment Call and Breakpoints*
:Instructions: ecall ebreak

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mode
     - All
     - M, S, U
     - The instruction has been executed in each privilege mode. The exception ecall raises is
       different in each
"""

from avl_riscv_coverage import COVERPACKAGES, InstructionCoverPackage, modes, relation, sext, xlen, zext

XLEN = xlen()

LINK = (1, 5)

REG_IMM = ["addi", "slti", "sltiu", "xori", "ori", "andi", "slli", "srli", "srai", "addiw", "slliw", "srliw", "sraiw"]
UPPER = ["lui", "auipc"]
REG_REG = ["add", "sub", "sll", "slt", "sltu", "xor", "srl", "sra", "or", "and", "addw", "subw", "sllw", "srlw", "sraw"]

BRANCHES = ["beq", "bne", "blt", "bge", "bltu", "bgeu"]

LOADS = {"lb": 1, "lh": 2, "lw": 4, "ld": 8, "lbu": 1, "lhu": 2, "lwu": 4}
STORES = {"sb": 1, "sh": 2, "sw": 4, "sd": 8}

# Pseudoinstructions defined by the Integer Computational Instructions sections
IDIOMS = {
    "addi": [("nop", lambda o: o["rd"] == 0 and o["rs1"] == 0 and o["imm12"] == 0), ("mv", lambda o: o["rd"] != 0 and o["imm12"] == 0)],
    "sltiu": [("seqz", lambda o: o["imm12"] == 1)],
    "xori": [("not", lambda o: o["imm12"] == -1)],
    "sltu": [("snez", lambda o: o["rs1"] == 0)],
    "addiw": [("sext.w", lambda o: o["imm12"] == 0)],
}


def second(t, width):
    """Second source of a computational instruction : rs2, or the immediate"""
    if "rs2" in t.src:
        return zext(t.src["rs2"], width)
    if "imm12" in t.instr.operands and "rs1" in t.src:
        return zext(t.instr.operands["imm12"], width)
    return None


class Computational(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("computational", REG_IMM + UPPER + REG_REG)

    def build(self, mnemonic, enc, cg):
        width = 32 if mnemonic.endswith("w") else XLEN
        unsigned = mnemonic in ("sltu", "sltiu")
        ext = zext if unsigned else sext

        self.registers(cg, enc, ["rd", "rs1", "rs2"])
        self.point(cg, "destination", ["x0", "register"], lambda t: "x0" if t.instr.operands["rd"] == 0 else "register")

        for src in ("rs1", "rs2"):
            if src in enc.operands:
                self.value(cg, f"{src}_value", width, lambda t, src=src: t.src.get(src, None))
        self.value(cg, "result", width, lambda t: t.dst.get("rd", None))

        if mnemonic in ("add", "addi", "addw", "addiw", "sub", "subw"):
            sub = mnemonic.startswith("sub")

            def overflow(t):
                a, b = t.src.get("rs1", None), second(t, width)
                if a is None or b is None:
                    return None
                r = sext(a, width) - sext(b, width) if sub else sext(a, width) + sext(b, width)
                return "positive" if r >= 1 << (width - 1) else "negative" if r < -(1 << (width - 1)) else "none"

            def carry(t):
                a, b = t.src.get("rs1", None), second(t, width)
                if a is None or b is None:
                    return None
                if sub:
                    return "borrow" if zext(a, width) < b else "no_borrow"
                return "carry" if zext(a, width) + b >= 1 << width else "no_carry"

            self.point(cg, "overflow", ["none", "positive", "negative"], overflow)
            self.point(cg, "carry", ["no_borrow", "borrow"] if sub else ["no_carry", "carry"], carry)

        if mnemonic in ("slt", "sltu", "slti", "sltiu"):
            def comparison(t):
                a, b = t.src.get("rs1", None), second(t, width)
                return None if a is None or b is None else relation(ext(a, width), ext(b, width))

            self.point(cg, "comparison", ["less", "equal", "greater"], comparison)

        if mnemonic in ("sll", "srl", "sra", "sllw", "srlw", "sraw"):
            def amount(t):
                if "rs2" not in t.src:
                    return None
                a = t.src["rs2"] & (width - 1)
                return "zero" if a == 0 else "one" if a == 1 else "max" if a == width - 1 else "other"

            self.point(cg, "shift_amount", ["zero", "one", "other", "max"], amount)
            self.point(cg, "upper_bits", ["zero", "non_zero"], lambda t: None if "rs2" not in t.src else "non_zero" if t.src["rs2"] & ~(width - 1) else "zero")

        if mnemonic in IDIOMS:
            idioms = IDIOMS[mnemonic]
            self.point(cg, "idiom", [name for name, _ in idioms] + ["other"], lambda t: next((name for name, fn in idioms if fn(t.instr.operands)), "other"))


class ControlTransfer(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("control_transfer", ["jal", "jalr"] + BRANCHES)

    def build(self, mnemonic, enc, cg):
        if mnemonic in ("jal", "jalr"):
            self.point(cg, "link", ["none", "ra", "t0", "other"], lambda t: {0: "none", 1: "ra", 5: "t0"}.get(t.instr.operands["rd"], "other"))

        if mnemonic == "jal":
            self.point(cg, "direction", ["backwards", "self", "forwards"],
                       lambda t: relation(t.instr.operands["jimm20"], 0).replace("less", "backwards").replace("equal", "self").replace("greater", "forwards"))

        if mnemonic == "jalr":
            def ras(t):
                rd, rs1 = t.instr.operands["rd"], t.instr.operands["rs1"]
                if rd not in LINK:
                    return "pop" if rs1 in LINK else "none"
                if rs1 not in LINK:
                    return "push"
                return "push_same" if rd == rs1 else "pop_push"

            self.point(cg, "return_address_stack", ["none", "pop", "push", "pop_push", "push_same"], ras)
            self.point(cg, "target_lsb", ["clear", "set"], lambda t: None if "rs1" not in t.src else "set" if (t.src["rs1"] + t.instr.operands["imm12"]) & 1 else "clear")

        if mnemonic in BRANCHES:
            unsigned = mnemonic.endswith("u")
            ext = zext if unsigned else sext

            def compare(t):
                if "rs1" not in t.src or "rs2" not in t.src:
                    return None
                return relation(ext(t.src["rs1"], XLEN), ext(t.src["rs2"], XLEN))

            def taken(t):
                # From the next instruction executed, unless the branch is to the next instruction
                if t.instr.operands["bimm12"] != t.instr.size:
                    return None if t.next is None else "taken" if t.next.instr.pc != t.instr.pc + t.instr.size else "not_taken"
                r = compare(t)
                if r is None:
                    return None
                condition = {"beq": r == "equal", "bne": r != "equal", "blt": r == "less", "bltu": r == "less", "bge": r != "less", "bgeu": r != "less"}[mnemonic]
                return "taken" if condition else "not_taken"

            cp_taken = self.point(cg, "taken", ["not_taken", "taken"], taken)
            cp_direction = self.point(cg, "direction", ["backwards", "self", "forwards"],
                                      lambda t: relation(t.instr.operands["bimm12"], 0).replace("less", "backwards").replace("equal", "self").replace("greater", "forwards"))
            cg.add_covercross("takenXdirection", cp_taken, cp_direction)

            self.point(cg, "comparison", ["less", "equal", "greater"], compare)
            self.registers(cg, enc, ["rs1", "rs2"])

            if mnemonic not in ("beq", "bne"):
                def signs(t):
                    if "rs1" not in t.src or "rs2" not in t.src:
                        return None
                    a, b = t.src["rs1"] >> (XLEN - 1) & 1, t.src["rs2"] >> (XLEN - 1) & 1
                    return ("both_clear", "rs2_set", "rs1_set", "both_set")[a * 2 + b]

                self.point(cg, "signs", ["both_clear", "rs2_set", "rs1_set", "both_set"], signs)


class LoadStore(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("load_store", list(LOADS) + list(STORES))

    def build(self, mnemonic, enc, cg):
        size = LOADS.get(mnemonic, STORES.get(mnemonic, None))

        self.alignment(cg, size)

        if mnemonic in LOADS:
            if mnemonic.endswith("u"):
                self.point(cg, "value", ["zero", "top_bit_clear", "top_bit_set"],
                           lambda t: None if "rd" not in t.dst else "zero" if t.dst["rd"] == 0 else "top_bit_set" if t.dst["rd"] >> (8 * size - 1) & 1 else "top_bit_clear")
            else:
                self.point(cg, "value", ["negative", "zero", "positive"],
                           lambda t: None if "rd" not in t.dst else relation(sext(t.dst["rd"], 8 * size), 0).replace("less", "negative").replace("equal", "zero").replace("greater", "positive"))
            self.registers(cg, enc, ["rd", "rs1"])
            self.point(cg, "destination", ["x0", "register"], lambda t: "x0" if t.instr.operands["rd"] == 0 else "register")
        else:
            self.value(cg, "value", 8 * size, lambda t: t.src.get("rs2", None))
            self.registers(cg, enc, ["rs1", "rs2"])

        # A byte is never misaligned
        self.exception(cg, (["address_misaligned"] if size > 1 else []) + ["access_fault"] + (["page_fault"] if "S" in modes() else []))


class MemoryOrdering(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("memory_ordering", ["fence"])

    def build(self, mnemonic, enc, cg):
        # Bits of pred / succ : device input, device output, memory reads, memory writes
        def access(bits):
            return ("none", "memory", "io", "both")[(2 if bits & 0b1100 else 0) + (1 if bits & 0b0011 else 0)]

        def ordering(t):
            o = t.instr.operands
            if (o["fm"], o["pred"], o["succ"], o["rd"], o["rs1"]) == (0, 0b0001, 0, 0, 0):
                return "pause"
            if (o["fm"], o["pred"], o["succ"]) == (8, 0b0011, 0b0011):
                return "fence.tso"
            if (o["fm"], o["pred"], o["succ"]) == (0, 0b1111, 0b1111):
                return "iorw_iorw"
            return "other"

        self.point(cg, "predecessor", ["none", "memory", "io", "both"], lambda t: access(t.instr.operands["pred"]))
        self.point(cg, "successor", ["none", "memory", "io", "both"], lambda t: access(t.instr.operands["succ"]))
        self.point(cg, "ordering", ["pause", "fence.tso", "iorw_iorw", "other"], ordering)


class Environment(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("environment", ["ecall", "ebreak"])

    def build(self, mnemonic, enc, cg):
        self.point(cg, "mode", modes(), lambda t: t.mode)


for package in (Computational, ControlTransfer, LoadStore, MemoryOrdering, Environment):
    COVERPACKAGES.append(package())
