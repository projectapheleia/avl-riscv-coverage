"""
Transfers of Control
====================

Every transfer of control, by its kind : where it went, the instruction it reached, and the
instruction which was not executed because of it.

Specification
-------------

The specification says where each transfer goes. It has nothing to say about what a transfer
costs an implementation : the instructions fetched after a branch which are thrown away, the
prediction of a target, the return-address stack. The kinds are those an implementation tells
apart, and are taken from

- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Control Transfer Instructions*
  (*Unconditional Jumps*, *Conditional Branches*), and its table of return-address stack
  prediction hints, which makes a jalr a call, a return or a co-routine swap from its registers
- Unprivileged ISA, *"C" Extension for Compressed Instructions* : *Control Transfer Instructions*,
  whose jumps imply their registers
- Unprivileged ISA, *"Zc*" Extension for Code Size Reduction* : cm.popret and cm.popretz, which
  return, and cm.jt and cm.jalt, which jump through a table
- Privileged Architecture, *Machine-Level ISA* : *Traps* (exceptions and interrupts) and
  *Trap-Return Instructions*
- *Efficient Trace for RISC-V*, from which the word discontinuity is taken : a change of the
  program counter which is not to the next instruction

Requires
--------

- Any ISA. The kinds of jump which only the compressed extensions have are counted with those of
  the base ISA
- The instruction log for the branches, jumps and trap returns
- A log which gives the traps (spike, QEMU) for exception and interrupt. The RVFI of a core gives
  an instruction which trapped, counted as an exception, and no interrupt
- The commit log (spike -l --log-commits) for mode, for not_executed of an interrupt, and for a
  branch to the instruction after it

Kinds of Transfer
-----------------

A transfer is known by the first instruction after it (:any:`transfer`).

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Kind
     - Is
   * - taken_branch
     - A conditional branch which was taken
   * - jump
     - A jump to an address of the instruction which writes no link register : jal with rd
       neither ra nor t0, c.j
   * - call
     - A jump to an address of the instruction which writes a link register : jal ra, c.jal
   * - indirect_jump
     - A jump to an address in a register, where neither register is a link register : jalr,
       c.jr. cm.jt, whose address is in a table
   * - indirect_call
     - A jump to an address in a register which writes a link register : jalr ra, c.jalr.
       cm.jalt
   * - return
     - A jump to the address in a link register which writes none : jalr x0, ra; c.jr ra.
       cm.popret, cm.popretz
   * - coroutine_swap
     - A jump to the address in one link register which writes the other : jalr ra, t0;
       c.jalr t0
   * - exception
     - An exception, of an instruction or of the fetch of one : the instruction is the first
       of the handler
   * - interrupt
     - An interrupt : the instruction is the first of the handler
   * - trap_return
     - mret, sret, mnret, dret

Coverage
--------

``Discontinuities/transfers``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Every kind of transfer of control has been made, and from each privilege mode it leads to.

:Section: *Control Transfer Instructions*; *Traps*
:Instructions: The first instruction after every transfer

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - kind
     - All
     - taken_branch, jump, call, indirect_jump, indirect_call, return, coroutine_swap,
       exception, interrupt, trap_return
     - Each kind of transfer has been made
   * - mode
     - All
     - M, S, U
     - The privilege mode of the first instruction after a transfer : that of a handler after
       a trap, and the mode returned to after a trap return

``Discontinuities/transfer/<kind>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

One kind of transfer : where it went, the instruction it reached and the instruction which was
not executed.

:Section: *Control Transfer Instructions*; *Traps*
:Instructions: The first instruction after a transfer of the kind

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - direction
     - Branches and jumps
     - backwards, forwards
     - The address reached is below or above that of the instruction which made the transfer.
       For a branch or a jump to an address of the instruction this is the sign of its offset;
       for any other jump it is known only as it is made
   * - distance
     - Branches and jumps
     - within_256, within_4k, beyond_4k
     - How far, by the signed offset : within_256 from -256 to +255, holding the reach of a
       compressed branch (-256 to +254); within_4k from -4096 to +4095, holding that of a branch
       (-4096 to +4094); further. A branch has no bin beyond_4k
   * - page
     - Branches and jumps
     - same_page, other_page
     - The address reached is in the 4KiB page of the instruction which made the transfer, or
       in another, whose translation and protection are not those just used
   * - target
     - All
     - The types of instruction (:any:`instruction_type`)
     - The type of the first instruction after the transfer : what is fetched and decoded as a
       new path begins
   * - not_executed
     - All
     - The types of instruction
     - The type of the instruction which would have been executed, and was not
       (:any:`not_executed`) : the next in the program after a branch, a jump, a trap return
       or an instruction which raised an exception, and the instruction an interrupt was taken
       in place of. An implementation has usually fetched it, and nothing of it may be seen

Limits
------

- **Instructions outside the elf file.** They are not traced, so a transfer to or from one is
  seen as a transfer between the instructions traced on either side of it.
- **A jump to the next instruction.** It is a transfer, with nothing not executed.
- **The address reached by a trap.** The handler, or the address a trap return goes back to, is
  not compared with where it came from : ``Discontinuities/trap`` covers them.
- **Alignment.** The alignment of the address reached is covered in ``ISA/C/alignment``.
- **The elf file.** not_executed is what the elf file holds at the address : code which was
  changed as the test ran is not known, and data after a jump is counted if it decodes as an
  instruction.
"""

from avl_riscv_coverage import COVERPACKAGES, INSTRUCTION_TYPES, ISA, TRANSFERS, NamedCoverPackage, Trace, describe, instruction_type, modes, not_executed, transfer

GROUP = "Discontinuities"

# The transfers an instruction makes to an address which can be compared with its own
MADE = ("taken_branch", "jump", "call", "indirect_jump", "indirect_call", "return", "coroutine_swap")

DISTANCES = ["within_256", "within_4k", "beyond_4k"]


class Transfers(NamedCoverPackage):

    def __init__(self) -> None:
        super().__init__("Transfers of Control")

        describe(GROUP, "The transfers of control, in the order they were executed : each branch, jump, trap and trap return, one transfer after "
                        "another, and the traps as transfers. The cases in which an implementation is sent somewhere else.")

        present = {instruction_type(enc) for enc in ISA.values()}
        types = [t for t in INSTRUCTION_TYPES if t in present]

        # Type of each instruction : it is executed many times
        self.types = {}

        self.group(f"{GROUP}/transfers", {"kind": list(TRANSFERS), "mode": modes()})

        for kind in TRANSFERS:
            points = {}
            if kind in MADE:
                points["direction"] = ["backwards", "forwards"]
                points["distance"] = DISTANCES[:2] if kind == "taken_branch" else DISTANCES
                points["page"] = ["same_page", "other_page"]
            points["target"] = types
            points["not_executed"] = types
            self.group(f"{GROUP}/transfer/{kind}", points)

    def type(self, instr) -> str | None:
        """Type of an instruction, None if there is none or it is not an instruction of the ISA"""
        if instr is None:
            return None
        if instr not in self.types:
            self.types[instr] = instruction_type(instr.encoding)
        return self.types[instr]

    def sample(self, trace : Trace) -> None:
        kind = transfer(trace)
        if kind is None:
            return

        self.hit(f"{GROUP}/transfers", kind=kind, mode=trace.mode)

        before = trace.prev
        values = {"target": self.type(trace.instr)}
        if before is not None:
            values["not_executed"] = self.type(not_executed(before))

            if kind in MADE:
                source, target = before.instr.pc, trace.instr.pc
                offset = target - source
                values["direction"] = "backwards" if target < source else "forwards" if target > source else None
                # The reaches are signed : a branch goes 4096 bytes back, and 4094 forwards
                values["distance"] = "within_256" if -256 <= offset < 256 else "within_4k" if -4096 <= offset < 4096 else "beyond_4k"
                values["page"] = "same_page" if target >> 12 == source >> 12 else "other_page"

        self.hit(f"{GROUP}/transfer/{kind}", **values)


COVERPACKAGES.append(Transfers())
