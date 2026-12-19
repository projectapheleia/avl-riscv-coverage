"""
"A" Extension for Atomic Instructions
=====================================

The orderings, outcomes and values of the atomic instructions, one instruction at a time.
Whether a reservation is held across a sequence, and atomicity between harts, is not ISA
coverage.

Specification
-------------

- Unprivileged ISA, *"A" Extension for Atomic Instructions* : *Specifying Ordering of Atomic
  Instructions*, *"Zalrsc" Extension for Load-Reserved/Store-Conditional Instructions*, *"Zaamo"
  Extension for Atomic Memory Operations*

Requires
--------

- A, or Zalrsc and Zaamo separately
- The commit log (spike -l --log-commits), except for ordering and registers

Coverage
--------

``ISA/A/load_reserved_store_conditional/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Load-reserved and store-conditional : the ordering bits, whether the store succeeds, and the
exceptions of a misaligned or faulting address.

:Section: *Specifying Ordering of Atomic Instructions*; *Zalrsc*
:Instructions: lr.w sc.w; RV64 : lr.d sc.d

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - ordering
     - All
     - none, rl, aq, aqrl
     - Each combination of the acquire and release bits
   * - result
     - sc
     - success, failure
     - The store was made and rd written 0, or it was not and rd written a non-zero code
   * - registers
     - sc
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also the address or the data
   * - exception
     - All
     - none, address_misaligned, access_fault, page_fault
     - The address must be naturally aligned : if not, an address-misaligned or access-fault
       exception is raised. page_fault only with S

``ISA/A/atomic_memory_operation/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Atomic read-modify-write of memory : the ordering bits, the value in memory and the operand, and
which of the two a min or max keeps.

:Section: *Specifying Ordering of Atomic Instructions*; *Zaamo*
:Instructions: amoswap amoadd amoxor amoand amoor amomin amomax amominu amomaxu, .w; RV64 : .d

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - ordering
     - All
     - none, rl, aq, aqrl
     - Each combination of the acquire and release bits
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - The destination is also the address or the operand. With rd the same as rs2 the original
       value of rs2 must be used
   * - rs2_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand, at the width of the operation
   * - memory_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the value loaded from memory, which is written to rd
   * - comparison
     - amomin amomax amominu amomaxu
     - less, equal, greater
     - The value in memory against rs2, signed or unsigned as the instruction compares : which
       of the two is stored
   * - exception
     - All
     - none, address_misaligned, access_fault, page_fault
     - As the load-reserved and store-conditional instructions
"""

from avl_riscv_coverage import COVERPACKAGES, InstructionCoverPackage, modes, relation, sext, zext

LRSC = ["lr.w", "sc.w", "lr.d", "sc.d"]
AMO = [f"amo{op}.{w}" for op in ("swap", "add", "xor", "and", "or", "min", "max", "minu", "maxu") for w in "wd"]


class Atomic(InstructionCoverPackage):

    def common(self, mnemonic, enc, cg):
        self.point(cg, "ordering", ["none", "rl", "aq", "aqrl"], lambda t: ("none", "rl", "aq", "aqrl")[t.instr.operands["aq"] * 2 + t.instr.operands["rl"]])
        self.exception(cg, ["address_misaligned", "access_fault"] + (["page_fault"] if "S" in modes() else []))


class LoadReservedStoreConditional(Atomic):

    def __init__(self) -> None:
        super().__init__("load_reserved_store_conditional", LRSC)

    def build(self, mnemonic, enc, cg):
        self.common(mnemonic, enc, cg)
        if mnemonic.startswith("sc"):
            self.point(cg, "result", ["success", "failure"], lambda t: None if "rd" not in t.dst else "success" if t.dst["rd"] == 0 else "failure")
            self.registers(cg, enc, ["rd", "rs1", "rs2"])


class AtomicMemoryOperation(Atomic):

    def __init__(self) -> None:
        super().__init__("atomic_memory_operation", AMO)

    def build(self, mnemonic, enc, cg):
        width = 32 if mnemonic.endswith(".w") else 64

        self.common(mnemonic, enc, cg)
        self.registers(cg, enc, ["rd", "rs1", "rs2"])
        self.value(cg, "rs2_value", width, lambda t: t.src.get("rs2", None))
        self.value(cg, "memory_value", width, lambda t: t.dst.get("rd", None))

        if "min" in mnemonic or "max" in mnemonic:
            ext = zext if mnemonic.split(".")[0].endswith("u") else sext
            self.point(cg, "comparison", ["less", "equal", "greater"],
                       lambda t: None if "rd" not in t.dst or "rs2" not in t.src else relation(ext(t.dst["rd"], width), ext(t.src["rs2"], width)))


for package in (LoadReservedStoreConditional, AtomicMemoryOperation):
    COVERPACKAGES.append(package())
