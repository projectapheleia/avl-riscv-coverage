"""
"Zabha", "Zacas", "Zalasr" and "Zawrs" Extensions for Atomic Instructions
=========================================================================

The atomic instructions beyond A, one instruction at a time : those of a byte and a halfword, the
compare-and-swap, the loads with acquire and stores with release, and the wait on a reservation.

Specification
-------------

- Unprivileged ISA, *"Zabha" Extension for Byte and Halfword Atomic Memory Operations*
- Unprivileged ISA, *"Zacas" Extension for Atomic Compare-and-Swap (CAS) Instructions*
- *"Zalasr" Extension for Load-Acquire and Store-Release Instructions*
- Unprivileged ISA, *"Zawrs" Extension for Wait-on-Reservation-Set Instructions*
- Unprivileged ISA, *"A" Extension for Atomic Instructions* : *Specifying Ordering of Atomic
  Instructions*, which all of them share

Requires
--------

- Each extension for its covergroups : amocas.b and amocas.h need Zabha and Zacas
- The commit log (spike -l --log-commits), except for ordering, registers and mode

Coverage
--------

``ISA/Zabha/atomic_memory_operation/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Atomic read-modify-write of a byte or a halfword : as those of A, at the narrower width.

:Section: *Zabha*
:Instructions: amoswap amoadd amoxor amoand amoor amomin amomax amominu amomaxu, .b .h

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
     - The destination is also the address or the operand
   * - rs2_value, memory_value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the operand and of the value in memory, at the width
       of the operation. The value written to rd is that of memory, sign extended
   * - comparison
     - amomin amomax amominu amomaxu
     - less, equal, greater
     - The value in memory against rs2, signed or unsigned : which of the two is stored
   * - exception
     - All
     - none, address_misaligned, access_fault, page_fault
     - A halfword must be naturally aligned : if not, an address-misaligned or access-fault
       exception is raised. A byte cannot be misaligned. page_fault only with S

``ISA/Zacas/compare_and_swap/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Compare-and-swap : memory is compared with rd and, if they are equal, rs2 is stored. rd is
written with the value memory held.

:Section: *Zacas*
:Instructions: amocas.w amocas.d; RV64 : amocas.q; with Zabha : amocas.b amocas.h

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
     - All
     - swapped, not_swapped
     - Memory held the value compared (rd), and rs2 was stored; or it did not, and memory is
       unchanged
   * - registers
     - All
     - all_different, rd_rs1, rd_rs2, rs1_rs2, all_same
     - rd is both a source and the destination : the value compared must be that before the
       instruction
   * - rs2_value, memory_value
     - All but those of a register pair
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The extreme and special values of the value stored and of that in memory
   * - pair
     - amocas.q; RV32 : amocas.d
     - registers, rd_zero, rs2_zero, both_zero
     - The value is twice the width of a register, held in a pair : rd and rs2 name the first,
       an even register. x0 names a pair which reads as zero and is not written. An odd register
       is reserved : the operands and same_registers coverage of rd and rs2 have only the even ones
   * - exception
     - All
     - none, address_misaligned, access_fault, page_fault
     - As the other atomic memory operations

``ISA/Zalasr/load_acquire_store_release/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A load with acquire ordering, or a store with release ordering, of each width.

:Section: *Zalasr*
:Instructions: lb.aq lh.aq lw.aq sb.rl sh.rl sw.rl; RV64 : ld.aq sd.rl

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - ordering
     - All
     - aq, aqrl (loads); rl, aqrl (stores)
     - A load has acquire, and may also have release; a store has release, and may also have
       acquire : sequentially consistent
   * - value
     - All
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max
     - The value loaded, or stored, at the width of the access
   * - registers
     - Loads
     - different, same
     - The destination is also the address
   * - exception
     - All
     - none, address_misaligned, access_fault, page_fault
     - The address must be naturally aligned : if not, an address-misaligned or access-fault
       exception is raised

``ISA/Zawrs/wait_on_reservation_set/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Wait on a reservation set : the hart may stall until the reservation set a load-reserved
registered is invalidated, or a timeout.

:Section: *Zawrs*
:Instructions: wrs.nto wrs.sto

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
     - The privilege mode the instruction was executed in
   * - reservation
     - All
     - held, none
     - A load-reserved was executed, and no store-conditional since : the hart waits. With
       none it does not wait
   * - timeout_wait
     - wrs.nto, below M
     - tw_clear, tw_set
     - mstatus.TW, below M : with it set, wrs.nto which does not complete within a bounded time
       is illegal
   * - exception
     - wrs.nto, below M
     - none, illegal_instruction
     - wrs.nto may be illegal below M with mstatus.TW set. wrs.sto is never illegal

Limits
------

- **Other harts.** Whether an operation was atomic, and what invalidated a reservation set, are not
  ISA coverage.
- **The reservation.** It is taken to be held from a load-reserved until a store-conditional. A
  trap, or a store of another hart, may also invalidate it.
"""

from avl_riscv_coverage import COVERPACKAGES, ISA, InstructionCoverPackage, access_size, extension_name, modes, relation, sext, xlen, zext

ORDERINGS = ["none", "rl", "aq", "aqrl"]
MEMORY = ["address_misaligned", "access_fault"] + (["page_fault"] if "S" in modes() else [])
WIDTHS = {"b": 8, "h": 16, "w": 32, "d": 64, "q": 128}


def ordering(t) -> str:
    return ORDERINGS[t.instr.operands.get("aq", 0) * 2 + t.instr.operands.get("rl", 0)]


def paired(mnemonic : str) -> bool:
    """The operands are register pairs : twice the width of a register"""
    return WIDTHS[mnemonic.split(".")[1]] > xlen()


def value(t, values : dict[str, int], name : str, width : int) -> int | None:
    """The value of a register operand, or of a pair of them, at a width"""
    register = t.instr.operands[name]
    if width <= xlen():
        return values.get(name, None) if register != 0 else 0
    if register == 0:
        return 0
    # The second register of a pair written is among the registers written, not the destinations
    second = t.writes if values is t.dst else values
    low, high = values.get(name, None), second.get(f"x{register + 1}" if values is t.dst else f"{name}#{register + 1}", None)
    return None if low is None or high is None else (high << xlen() | low)


class Bytes(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("atomic_memory_operation", [k for k, v in ISA.items() if extension_name(v.extension) == "Zabha" and not k.startswith("amocas")])

    def build(self, mnemonic, enc, cg):
        width = WIDTHS[mnemonic.split(".")[1]]
        self.point(cg, "ordering", ORDERINGS, ordering)
        self.registers(cg, enc, ["rd", "rs1", "rs2"])
        self.value(cg, "rs2_value", width, lambda t: t.src.get("rs2", None))
        self.value(cg, "memory_value", width, lambda t: t.dst.get("rd", None))
        if "min" in mnemonic or "max" in mnemonic:
            ext = zext if mnemonic.split(".")[0].endswith("u") else sext
            self.point(cg, "comparison", ["less", "equal", "greater"],
                       lambda t: None if "rd" not in t.dst or "rs2" not in t.src else relation(ext(t.dst["rd"], width), ext(t.src["rs2"], width)))
        self.exception(cg, MEMORY if width > 8 else MEMORY[1:])


class CompareAndSwap(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("compare_and_swap", [k for k in ISA if k.startswith("amocas.")])

    def build(self, mnemonic, enc, cg):
        width = WIDTHS[mnemonic.split(".")[1]]
        mask = (1 << width) - 1

        def result(t):
            if not t.committed:
                return None
            loaded, compared = value(t, t.dst, "rd", width), value(t, t.src, "rd", width)
            # rd of x0 is not written : what memory held is not known
            if t.instr.operands["rd"] == 0 or loaded is None or compared is None:
                return None
            return "swapped" if loaded & mask == compared & mask else "not_swapped"

        self.point(cg, "ordering", ORDERINGS, ordering)
        self.point(cg, "result", ["swapped", "not_swapped"], result)
        self.registers(cg, enc, ["rd", "rs1", "rs2"])
        if paired(mnemonic):
            self.point(cg, "pair", ["registers", "rd_zero", "rs2_zero", "both_zero"],
                       lambda t: ("registers", "rd_zero", "rs2_zero", "both_zero")[(t.instr.operands["rd"] == 0) + 2 * (t.instr.operands["rs2"] == 0)])
        else:
            self.value(cg, "rs2_value", width, lambda t: t.src.get("rs2", None) if t.instr.operands["rs2"] else 0)
            self.value(cg, "memory_value", width, lambda t: t.dst.get("rd", None))
        self.exception(cg, MEMORY if width > 8 else MEMORY[1:])


class LoadAcquireStoreRelease(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("load_acquire_store_release", [k for k, v in ISA.items() if extension_name(v.extension) == "Zalasr"])

    def build(self, mnemonic, enc, cg):
        size = access_size(mnemonic)
        load = mnemonic.endswith(".aq")
        self.point(cg, "ordering", ["aq", "aqrl"] if load else ["rl", "aqrl"],
                   lambda t: ("aqrl" if t.instr.operands.get("rl" if load else "aq", 0) else "aq" if load else "rl"))
        self.value(cg, "value", 8 * size, (lambda t: t.dst.get("rd", None)) if load else (lambda t: t.src.get("rs2", None) if t.instr.operands["rs2"] else 0))
        if load:
            self.registers(cg, enc, ["rd", "rs1"])
        self.exception(cg, MEMORY if size > 1 else MEMORY[1:])


class WaitOnReservationSet(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("wait_on_reservation_set", ["wrs.nto", "wrs.sto"])

    def build(self, mnemonic, enc, cg):
        def reservation(t):
            # The latest load-reserved or store-conditional of the hart, before the instruction
            before = t.prev
            while before is not None:
                name = (before.instr.encoding.mnemonic if before.instr.encoding is not None else None) or ""
                if name.startswith(("lr.", "sc.")):
                    return "held" if name.startswith("lr.") else "none"
                before = before.prev
            return "none"

        self.point(cg, "mode", modes(), lambda t: t.mode)
        self.point(cg, "reservation", ["held", "none"], reservation)
        if mnemonic == "wrs.nto" and len(modes()) > 1:
            self.point(cg, "timeout_wait", ["tw_clear", "tw_set"],
                       lambda t: None if t.mode in (None, "M") else "tw_set" if t.state.get("mstatus", 0) >> 21 & 1 else "tw_clear")
            self.exception(cg, ["illegal_instruction"])


for package in (Bytes, CompareAndSwap, LoadAcquireStoreRelease, WaitOnReservationSet):
    COVERPACKAGES.append(package())
