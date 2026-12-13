"""
Register Hazards
================

An instruction uses a register which the instruction executed before it used : the dependencies a
pipeline has to forward, stall or keep in order. Covered by type of instruction, for every operand,
in each register file, across a branch, jump or trap, and for an instruction which a branch, jump
or trap stopped being executed.

Specification
-------------

The specification defines no hazards : an instruction always sees the result of the one before
it. These are the cases in which an implementation has work to do for that to be true. What
each instruction reads and writes is taken from

- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Programmers' Model for Base Integer
  ISA* (x0 is never a dependency), *Base Instruction Formats*
- Unprivileged ISA, *"C" Extension for Compressed Instructions* : the stack pointer and link
  register which the compressed instructions imply
- The instruction formats of every other extension of the processor

Requires
--------

- Any ISA. A register file, a type of instruction or an operand which the processor does not
  have has no coverage
- The commit log (spike -l --log-commits) : a dependency is only counted if the value of the
  register changed, which the instruction log does not say

Changes of Value
----------------

A dependency is only counted if the write which makes it one **changed the register**. An
instruction which writes the value a register already holds cannot be told from one which was
never executed : if the instruction after it were given the old value in error, nothing would be
different, and the test would have shown nothing.

- read after write, and across a discontinuity : the earlier instruction wrote a new value to
  the register which the later one reads
- read after a write which was not executed : there is no value, and it is always counted
- write after write, write after read : the later instruction wrote a new value to the register
  which the earlier one wrote or read

The value of every register is followed through the commit log from reset
(:any:`Trace`, ``changes``).

Types of Instruction
--------------------

The coverage is of types of instruction, not of every instruction : what matters is that a
branch used the result of a load, not which branch and which load. A compressed instruction has
the type of the instruction it expands to (:any:`instruction_type`).

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Type
     - Instructions
   * - computational
     - The integer computational instructions : add, shifts, comparisons, lui, auipc, and those
       of the bit manipulation and Zicond extensions
   * - multiply, divide
     - The "M" extension
   * - load, store
     - Loads to and stores of an integer register
   * - branch
     - The conditional branches
   * - jump
     - jal and jalr, which write their return address
   * - atomic
     - The "A" extension
   * - csr
     - The CSR instructions
   * - system
     - fence, ecall, ebreak, the trap returns, sfence.vma. Only those with register operands
       appear in this coverage
   * - float_load, float_store
     - Loads to and stores of a floating point register
   * - float_computational
     - Floating point add, subtract, multiply, fused multiply-add, minimum, maximum, sign
       injection
   * - float_divide
     - Floating point division and square root
   * - float_compare
     - Floating point comparisons and classify, which write an integer register
   * - float_convert
     - Floating point conversions and moves, between formats and to and from the integer
       registers
   * - vector
     - The "V" extension
   * - other
     - Any instruction of an extension which has no type yet

Coverage
--------

The same structure for each register file the processor has : ``integer``, ``floating_point``
and ``vector``. The file is that of the register the dependency is on, so a conversion which
reads an integer register written by an add is under ``integer``.

In every covergroup the instruction is the later of the two, and the bins are the type of the
instruction executed before it.

``Hazards/<registers>/registers``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Every register of the file has been the register a dependency was on.

:Section: *Programmers' Model for Base Integer ISA*
:Instructions: Every instruction with a register operand

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - read_after_write, write_after_write, write_after_read, read_after_write_across,
       read_after_squashed_write
     - All
     - A bin for each register of the file, named after the register. The integer register zero
       has no bin
     - The register has been the one a dependency of this kind was on. zero always reads as
       zero, so is never a dependency

``Hazards/<registers>/read_after_write/<type>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

An instruction reads a register which the instruction before it wrote. The value is not yet in
the register file when it is needed : a pipeline must forward it, or stall until it can.

:Section: Instruction formats
:Instructions: Each type of instruction which reads a register of the file

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - <source operand>
     - rs1, rs2, rs3; fs1, fs2, fs3; vs1, vs2, vs3 : each the type has. list, with Zcmp
     - A bin for each type of instruction which can write a register of the file
     - The operand is the register the instruction before wrote, for each type of instruction
       which produced it. The stack pointer which a compressed instruction implies is its rs1.
       list is the registers cm.push saves : any of them
   * - operands
     - Types with more than one source operand in the file
     - A bin for each source operand, and several
     - Which operands depend on the instruction before : one alone, or more than one at once
       (the same register in two operands, or cm.mva01s writing both sources of the next
       instruction)

``Hazards/<registers>/write_after_write/<type>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

An instruction writes the register which the instruction before it wrote. The later value must
be the one which remains, whichever instruction finishes first.

:Section: Instruction formats
:Instructions: Each type of instruction which writes a register of the file

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - <destination operand>
     - rd; fd; vd. list, with Zcmp : the registers a pop restores
     - A bin for each type of instruction which can write a register of the file
     - The destination is the register the instruction before wrote, for each type of
       instruction which wrote it. The link register which c.jal and c.jalr imply is their rd

``Hazards/<registers>/write_after_read/<type>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

An instruction writes a register which the instruction before it read. The earlier instruction
must have the old value, however soon the new one is written.

:Section: Instruction formats
:Instructions: Each type of instruction which writes a register of the file

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - <destination operand>
     - rd; fd; vd. list, with Zcmp : the registers a pop restores
     - A bin for each type of instruction which can read a register of the file
     - The destination is a register the instruction before read, for each type of instruction
       which read it

``Hazards/<registers>/read_after_write_across/<type>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

An instruction reads a register which was written by the instruction before a discontinuity - a
taken branch, a jump, an instruction which trapped or a trap return - and is itself the first
instruction after it. The instruction which wrote may still be in the pipeline when the first
instruction of the new path needs its result : the forwarding must work across the redirection
and whatever was flushed for it.

:Section: *Control Transfer Instructions*; Privileged ISA, *Trap-Return Instructions*
:Instructions: Each type of instruction which reads a register of the file

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - <source operand>
     - rs1, rs2, rs3; fs1, fs2, fs3; vs1, vs2, vs3 : each the type has
     - A bin for each type of instruction which can write a register of the file
     - The operand is the register which the instruction before the discontinuity wrote, for
       each type of instruction which produced it. A register the discontinuity itself wrote
       (the return address of a jump) is not counted : it no longer holds the earlier value
   * - discontinuity
     - All
     - taken_branch, jump, trap, trap_return
     - What came between the two instructions. taken_branch : a conditional branch which was
       taken, the later instruction is its target. jump : the later instruction is the target
       of a jump of any kind (jal, jalr, those of the compressed extensions, cm.jt, cm.jalt,
       cm.popret). trap : an instruction which raised an exception, the later instruction
       is the first of the handler. trap_return : mret or sret, the later instruction is the
       one returned to

The instruction after a branch which is not taken is two instructions after the one which wrote,
with nothing redirected between them : that is a dependency at a distance of two, and is not
counted here.

``Hazards/<registers>/read_after_squashed_write/<type>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

An instruction is the first after a discontinuity, and reads a register which the instruction
placed after the discontinuity in the program would have written. That instruction was not
executed : it follows a taken branch or a jump, an instruction which trapped or a trap return.
A pipeline has usually fetched it, and may have started on it, before it knows. Nothing of it may
reach the instruction which is executed : not its result, forwarded, nor a stall for a result
which will never come.

:Section: *Control Transfer Instructions*; Privileged ISA, *Trap-Return Instructions*
:Instructions: Each type of instruction which reads a register of the file

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - <source operand>
     - rs1, rs2, rs3; fs1, fs2, fs3; vs1, vs2, vs3 : each the type has
     - A bin for each type of instruction which can write a register of the file
     - The operand is the register which the instruction that was not executed would have
       written, for each type of that instruction
   * - discontinuity
     - All
     - taken_branch, jump, trap, trap_return
     - Why it was not executed. taken_branch, jump : it is the instruction after a branch which
       was taken or a jump, and this is the target. trap : it is the instruction after one which
       raised an exception, and this is the first of the handler. trap_return : it is the
       instruction after mret or sret, and this is the instruction returned to

The instruction which was not executed is the one at the next address in the elf file. A branch
or jump to that address is not a discontinuity here : the instruction is executed. As it was not
executed it has no value, so this is the one dependency which is counted without a change of
value.

Limits
------

- **Distance.** Only the instruction executed immediately before is considered, and the one
  before a discontinuity. A pipeline which forwards from further back has other dependencies at
  a distance of two or more, which are not covered.
- **Interrupts.** A trap is found from the instruction which raised it (:any:`discontinuity`).
  An interrupt has no such instruction, nor has the exception of a fetch, so the first
  instruction of the handler is counted as following the instruction executed before it,
  whatever that was : a branch or jump before it is not a discontinuity, as its target was not
  executed. The trap bin needs the commit log.
- **Instructions which trap.** An instruction which traps is still counted as reading its
  operands : the dependency was there to be detected. It writes nothing, so is never the
  instruction which writes. The first instruction of a handler depends on the instruction before
  the one which trapped (``read_after_write_across``), not on the one which trapped.
- **Zcmp.** The registers cm.push saves and cm.pop, cm.popret and cm.popretz restore are one
  operand, ``list`` : a dependency on any register of the list is a dependency of that operand.
  Both of the registers cm.mvsa01 and cm.mva01s write, and the a0 cm.popretz clears, are of
  ``rd``. The return address cm.popret and cm.popretz load and then jump to is not counted as
  read : it is not a dependency on an earlier instruction.
- **Masks and tails.** The mask register v0 and the old value of a vector destination are not
  counted as registers read.
"""

import avl
from avl_riscv_coverage import (
    COVERPACKAGES,
    DISCONTINUITIES,
    F_REGS,
    INSTRUCTION_TYPES,
    ISA,
    V_REGS,
    X_REGS,
    CoverPackage,
    Trace,
    describe,
    discontinuity,
    instruction_type,
    register_operands,
    registers_used,
)

# Register files : name of the level, how it is written, names of the registers
FILES = {
    "x": ("integer", "an integer", X_REGS),
    "f": ("floating_point", "a floating point", F_REGS),
    "v": ("vector", "a vector", V_REGS),
}

# The kinds of dependency : is the register read (0) or written (1) by the later and the earlier instruction, and how each is said
RELATIONS = {
    "read_after_write": (0, 1, "reads", "the instruction executed before it wrote"),
    "write_after_write": (1, 1, "writes", "the instruction executed before it wrote"),
    "write_after_read": (1, 0, "writes", "the instruction executed before it read"),
    "read_after_write_across": (0, 1, "reads", "the instruction executed before a taken branch, jump, trap or trap return wrote"),
    "read_after_squashed_write": (0, 1, "reads", "the instruction after a taken branch, jump, trap or trap return, which was not executed, would have written"),
}

# The dependencies on the instruction immediately before, and the one on the instruction before a discontinuity
ADJACENT = ("read_after_write", "write_after_write", "write_after_read")
ACROSS = "read_after_write_across"
SQUASHED = "read_after_squashed_write"


def operand(name : str) -> str:
    """The operand a register of an instruction belongs to : list#8, one register of a list of Zcmp, is of list"""
    return name.partition("#")[0]


class Registers(CoverPackage):

    def __init__(self) -> None:
        super().__init__("Register Hazards")

        self.value = None
        self.cache = {}
        # Bin of each value, of each coverpoint
        self.bins = {}

        describe("Hazards", "The dependencies between an instruction and the instruction executed before it : the cases a pipeline has to forward, stall "
                            "or keep in order. Covered by type of instruction. A level for each register file, for memory and for the CSRs.")

        # Operands of each type of instruction, in each register file : used[read / written][file][type] = [operand]
        used = ({k: {} for k in FILES}, {k: {} for k in FILES})
        for enc in ISA.values():
            for table, operands in zip(used, register_operands(enc, lists=True), strict=True):
                for name, (kind, _) in operands.items():
                    names = table[kind].setdefault(instruction_type(enc), [])
                    if name not in names:
                        names.append(name)

        # (relation, file, type, operand) -> (coverpoint, bin of each type of the earlier instruction)
        self.points = {}
        # (file, type) -> (coverpoint, bin of each operand)
        self.operands = {}
        # (relation, file, type) -> coverpoint
        self.discontinuities = {}
        # (relation, file) -> coverpoint
        self.registers = {}

        for kind, (file, written, names) in FILES.items():
            if not used[1][kind]:
                continue

            describe(f"Hazards/{file}", f"An instruction uses {written} register which the instruction executed before it used. Which register, then a level "
                                        "for each kind of dependency : read after write, write after write, write after read, read after write "
                                        "across a branch, jump or trap, and read after a write which the branch, jump or trap stopped being executed.")

            cg = avl.Covergroup(f"Hazards/{file}/registers", None)
            for relation, (_, _, later, earlier) in RELATIONS.items():
                cp = cg.add_coverpoint(relation, lambda: self.value)
                for i, name in enumerate(names):
                    if (kind, i) != ("x", 0):
                        self.add_bin(cp, name, i)
                self.registers[(relation, kind)] = cp
                describe(cg.name, f"The register an instruction {later} and {earlier} : every register of the file.", coverpoint=relation)

            for relation, (current, previous, later, earlier) in RELATIONS.items():
                before = [t for t in INSTRUCTION_TYPES if t in used[previous][kind]]
                index = {t: i for i, t in enumerate(before)}

                for t in INSTRUCTION_TYPES:
                    if t not in used[current][kind]:
                        continue

                    cg = avl.Covergroup(f"Hazards/{file}/{relation}/{t}", None)
                    describe(cg.name, f"{INSTRUCTION_TYPES[t][0].upper()}{INSTRUCTION_TYPES[t][1:]} {later} {written} register which {earlier}. "
                                      "A coverpoint for each operand, a bin for each type of that instruction.")

                    operands = sorted(used[current][kind][t])
                    for name in operands:
                        cp = cg.add_coverpoint(name, lambda: self.value)
                        for b, i in index.items():
                            self.add_bin(cp, b, i)
                        self.points[(relation, kind, t, name)] = (cp, index)
                        describe(cg.name, f"{name} is {'the' if previous else 'a'} register {earlier} : the type of that instruction.", coverpoint=name)

                    if relation == "read_after_write" and len(operands) > 1:
                        cp = cg.add_coverpoint("operands", lambda: self.value)
                        bins = {name: i for i, name in enumerate(operands + ["several"])}
                        for b, i in bins.items():
                            self.add_bin(cp, b, i)
                        self.operands[(kind, t)] = (cp, bins)
                        describe(cg.name, "Which operands are the register the instruction before wrote : one alone, or several at once.", coverpoint="operands")

                    if relation in (ACROSS, SQUASHED):
                        cp = cg.add_coverpoint("discontinuity", lambda: self.value)
                        for i, b in enumerate(DISCONTINUITIES):
                            self.add_bin(cp, b, i)
                        self.discontinuities[(relation, kind, t)] = cp
                        describe(cg.name, "What this instruction is the first instruction after : a taken branch, a jump, an instruction which "
                                          "trapped or a trap return.", coverpoint="discontinuity")

    def uses(self, instr) -> tuple:
        """
        Type of an instruction and the registers it reads and writes. Kept, as an instruction is
        executed many times.

        :param instr: Instruction
        :return: (type, registers read, registers written)
        """
        if instr not in self.cache:
            self.cache[instr] = (instruction_type(instr.encoding), *registers_used(instr))
        return self.cache[instr]

    def add_bin(self, cp : avl.Coverpoint, name : str, value : int) -> None:
        """Add a bin for a value to a coverpoint"""
        cp.add_bin(name, value)
        self.bins.setdefault(cp, {})[value] = cp.get_child(name)

    def hit(self, cp : avl.Coverpoint, value : int) -> None:
        """Sample a coverpoint with a value. Only the bin of the value can be hit, so it alone is sampled : sampling the coverpoint would check every bin"""
        self.value = value
        b = self.bins.get(cp, {}).get(value, None)
        if b is not None:
            b.sample(value)

    def depends(self, relation : str, after : tuple, before : tuple, ignore : frozenset = frozenset()) -> dict:
        """
        Sample a dependency of an instruction on an earlier one

        :param relation: Kind of dependency
        :param after: Type and registers of the later instruction (:any:`uses`)
        :param before: Type and registers of the earlier instruction
        :param ignore: Registers which are not a dependency
        :return: Operands of the later instruction which depend on the earlier, and their registers
        """
        current, previous = RELATIONS[relation][:2]
        earlier = set(before[1 + previous].values()) - ignore
        shared = {name: register for name, register in after[1 + current].items() if register in earlier}

        # An operand of several registers (the list of cm.push) is one operand, whichever of them is shared
        for name, kind in {(operand(name), kind) for name, (kind, _) in shared.items()}:
            cp, index = self.points[(relation, kind, after[0], name)]
            self.hit(cp, index[before[0]])

        for kind, number in set(shared.values()):
            self.hit(self.registers[(relation, kind)], number)

        return shared

    @staticmethod
    def changed(uses : tuple, trace : Trace) -> tuple:
        """
        The uses of an instruction (:any:`uses`), with only the registers it wrote a new value to

        :param uses: Type and registers of the instruction
        :param trace: Trace element of the instruction
        :return: (type, registers read, registers changed)
        """
        changes = trace.changes or ()
        return (uses[0], uses[1], {name: register for name, register in uses[2].items() if f"{register[0]}{register[1]}" in changes})

    def sample(self, trace : Trace) -> None:
        if trace.prev is None:
            return

        after = self.uses(trace.instr)
        middle = self.uses(trace.prev.instr)
        if after[0] is None or middle[0] is None:
            return

        # The instruction before. One which trapped wrote nothing, and is followed by the handler
        if trace.prev.committed is not False:
            for relation in ADJACENT:
                # Only a write which changed the register : of the earlier instruction if it is read, otherwise of the later
                if relation == "read_after_write":
                    shared = self.depends(relation, after, self.changed(middle, trace.prev))
                else:
                    shared = self.depends(relation, self.changed(after, trace), middle)

                if relation == "read_after_write":
                    for kind in {kind for kind, _ in shared.values()}:
                        names = sorted({operand(name) for name, register in shared.items() if register[0] == kind})
                        cp, bins = self.operands.get((kind, after[0]), (None, None))
                        if cp is not None:
                            self.hit(cp, bins[names[0] if len(names) == 1 else "several"])

        between = discontinuity(trace)
        if between is None:
            return

        # The instruction after the discontinuity in the program, which was not executed : nothing of it may be seen
        squashed = trace.prev.instr.next
        if squashed is not None and squashed.pc != trace.instr.pc:
            never = self.uses(squashed)
            if never[0] is not None:
                self.across(SQUASHED, after, never, between)

        # The instruction before the discontinuity, if it wrote a new value. A register the instruction between wrote
        # (the return address of a jump) no longer holds it
        first = trace.prev.prev
        if first is not None and first.committed is not False:
            before = self.uses(first.instr)
            if before[0] is not None:
                overwritten = frozenset(middle[2].values()) if trace.prev.committed is not False else frozenset()
                self.across(ACROSS, after, self.changed(before, first), between, overwritten)

    def across(self, relation : str, after : tuple, before : tuple, between : str, ignore : frozenset = frozenset()) -> None:
        """
        Sample a dependency of the first instruction after a discontinuity

        :param relation: Kind of dependency
        :param after: Type and registers of the instruction (:any:`uses`)
        :param before: Type and registers of the instruction it depends on
        :param between: The discontinuity
        :param ignore: Registers which are not a dependency
        """
        shared = self.depends(relation, after, before, ignore)
        for kind in {kind for kind, _ in shared.values()}:
            self.hit(self.discontinuities[(relation, kind, after[0])], DISCONTINUITIES.index(between))


COVERPACKAGES.append(Registers())
