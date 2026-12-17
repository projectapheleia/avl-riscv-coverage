"""
Register Toggles
================

Every bit of every register operand has been both clear and set, for each type of instruction :
the value read from or written to the register file, bit by bit. A bit of a data path which is
stuck at 0 or at 1 cannot be seen while the values which pass through it leave it unchanged.

Specification
-------------

The specification says nothing of data paths : every bit of a register is part of its value. What
each instruction reads and writes is taken from

- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Programmers' Model for Base Integer
  ISA*, *Base Instruction Formats*
- Unprivileged ISA, *"F" Extension for Single-Precision Floating-Point* : *F Register State*, and
  *"D" Extension for Double-Precision Floating-Point* : *NaN Boxing of Narrower Values*
- The instruction formats of every other extension of the processor

Requires
--------

- Any ISA. A register file or a type of instruction which the processor does not have has no
  coverage
- The commit log (spike -l --log-commits) : the values of the registers are not in the instruction
  log

Types of Instruction
--------------------

The coverage is of the types of instruction of the hazard coverage (:any:`instruction_type`), not
of every instruction : a bit is carried by the unit which executes the instruction, and every
instruction of the type uses it. A compressed instruction has the type of the instruction it
expands to.

Every bit of every instruction would be ten times the bins, nearly all of them the same case : the
bits of rd of add and of sub are those of one adder. The cost is that a type is satisfied by
whichever of its instructions set the bit : ``computational`` is the adder, the shifter and the
logical unit, and a bit of the result set by an or proves nothing of the adder.

Coverage
--------

The same structure for each register file the processor has : ``integer`` and
``floating_point``. The file is that of the register, so a conversion of an integer to floating
point is under ``integer`` for its rs1 and under ``floating_point`` for its fd.

``Toggles/<registers>/<type>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The values an instruction of the type read from and wrote to the register file.

:Section: Instruction formats
:Instructions: Each type of instruction which has a register operand of the file

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - rs1, rs2, rs3; fs1, fs2, fs3
     - Each source operand of the file which the type has
     - bit0_clear, bit0_set ... bit<n - 1>_clear, bit<n - 1>_set : n is XLEN, or FLEN for a
       floating point register
     - Each bit of the value read has been 0 and has been 1. The value is that of the whole
       register : a store of a byte reads all of rs2, and a source narrower than FLEN has the
       upper bits of its NaN boxing
   * - rd; fd
     - Each destination operand of the file which the type has
     - As the sources
     - Each bit of the value written has been 0 and has been 1. The result of a W instruction,
       and the value of a narrower load, is extended to the whole register : its upper bits are
       set only by a negative value

A bit which no instruction of the type can set without trapping has only the bin of being clear :

.. list-table::
   :header-rows: 1
   :widths: 24 22 54

   * - Operand
     - Bits never set
     - Why
   * - float_compare : rd
     - 10 to XLEN - 1
     - feq, flt and fle write 0 or 1, and fclass one of the ten bits of its result
   * - atomic : rs1
     - 0 and 1 (none with Zabha, whose accesses are of bytes)
     - The address must be aligned to the size of the access, or the instruction traps : the
       bits below the smallest access of the ISA are clear
   * - jump : rd
     - 0 (and 1 without C)
     - The return address is that of an instruction, aligned to two bytes, or to four without
       the compressed instructions

An instruction hits one bin of each bit, clear or set, of each operand it has.

Limits
------

- **Instructions which trap.** An instruction which raised an exception wrote nothing, and is not
  counted at all.
- **Registers which are not in the encoding.** The stack pointer of ``c.addi16sp`` and
  ``c.lwsp``, the link register of ``c.jal``, and the registers of a list of Zcmp are used, but are
  not operands of the encoding, and their values are not counted. The same instructions with the
  registers in the encoding cover the same bits.
- **Addresses.** The base of a load or store, the target of jalr and a return address hold
  addresses. Their upper bits are set only by an address with them set : memory there, or a
  virtual address of the upper half of the address space. The bins are not removed, as which
  bits can be set is decided by the processor and its memory, not the ISA : the toggles example
  (:doc:`/examples/examples`) sets them with a page of the upper half, the rest are for the user
  to waive.
- **x0.** A source of x0 reads zero, which is counted : every bit is clear. A destination of x0 is
  not written, and is not counted.
- **Vector registers.** A vector register group is VLEN bits or more, held by element : the
  coverage of its values is of elements, in ``ISA/V``. The scalar operands of vector instructions
  are covered, as ``vector``.
- **Data paths of one instruction.** A type is a set of instructions, and the coverage cannot
  tell which unit of an implementation set a bit (see Types of Instruction).
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, INSTRUCTION_TYPES, ISA, CoverPackage, access_size, describe, flen, instruction_type, register_operands, xlen

# Register files : kind -> (name of the level, width of a register)
FILES = {
    "x": ("integer", xlen()),
    "f": ("floating_point", flen()),
}


def never_set() -> dict:
    """
    The bits of an operand which no instruction of its type can set, without trapping

    - feq, flt and fle write 0 or 1, and fclass one of the ten bits of its result
    - the address of an atomic instruction must be aligned to the size of its access : the bits below
      the smallest access of the ISA are clear
    - a return address is that of an instruction : its bit 0 is clear, and so is bit 1 without the
      compressed instructions

    :return: (register file, type, operand) -> bits which cannot be set
    """
    width = xlen()
    atomic = [access_size(k) for k, v in ISA.items() if instruction_type(v) == "atomic" and access_size(k)]
    compressed = any(k.startswith("c.") for k in ISA)
    return {
        ("x", "float_compare", "rd"): set(range(10, width)),
        ("x", "atomic", "rs1"): set(range(min(atomic).bit_length() - 1)) if atomic else set(),
        ("x", "jump", "rd"): {0} if compressed else {0, 1},
    }


class Registers(CoverPackage):

    def __init__(self) -> None:
        super().__init__("Register Toggles")

        # The operands of each encoding (:any:`operands`), by encoding
        self.cache = {}

        # The bits which cannot be set have only the bin of being clear
        never_sets = never_set()

        # The bins of each operand : (kind, type, operand) -> (bins of each bit clear, bins of each bit set)
        self.bins = {}

        describe("Toggles", "Every bit of every register operand has been both clear and set, for each type of instruction : a bit of a data path "
                            "stuck at 0 or 1 is never seen while the values passing through it leave it unchanged. A level for each register file.")

        # Operands of each type of instruction, in each register file, which are in the encoding : used[file][type] = {operand}
        used = {kind: {} for kind in FILES}
        for enc in ISA.values():
            t = instruction_type(enc)
            for name, kind, _, _ in self.operands(enc)[1]:
                if kind in used and t is not None:
                    used[kind].setdefault(t, set()).add(name)

        for kind, (file, width) in FILES.items():
            if width is None or not used[kind]:
                continue

            describe(f"Toggles/{file}", f"Each bit of {'an integer' if kind == 'x' else 'a floating point'} register, read or written by an instruction : "
                                        "a level for each type of instruction, a coverpoint for each operand.")

            for t in INSTRUCTION_TYPES:
                if t not in used[kind]:
                    continue

                cg = avl.Covergroup(f"Toggles/{file}/{t}", None)
                describe(cg.name, f"The values {INSTRUCTION_TYPES[t]} read from and wrote to the register file. A coverpoint for each operand, "
                                  f"two bins for each of its {width} bits.")

                # Sources, then the destination
                for name in sorted(used[kind][t], key=lambda n: (n in ("rd", "fd"), n)):
                    cp = cg.add_coverpoint(name, lambda: None)
                    clear, set_ = [], []
                    never = never_sets.get((kind, t, name), set())
                    for i in range(width):
                        for state, bins in (("clear", clear), ("set", set_)):
                            if state == "set" and i in never:
                                bins.append(None)
                                continue
                            cp.add_bin(f"bit{i}_{state}", i)
                            bins.append(cp.get_child(f"bit{i}_{state}"))
                    self.bins[(kind, t, name)] = (clear, set_)
                    describe(cg.name, f"Each bit of the value {'written to' if name in ('rd', 'fd') else 'read from'} {name} has been 0 and has been 1.", coverpoint=name)

    def operands(self, enc) -> tuple:
        """
        Type of an encoding and the register operands of it which are in the encoding. Kept, as an
        encoding is executed many times.

        :param enc: Encoding
        :return: (type, [(operand name, register file, field of the encoding, written)])
        """
        if enc not in self.cache:
            found = []
            for written, operands in enumerate(register_operands(enc)):
                for name, (kind, field) in operands.items():
                    if isinstance(field, str):
                        found.append((name, kind, field, bool(written)))
            self.cache[enc] = (instruction_type(enc), found)
        return self.cache[enc]

    def sample(self, trace) -> None:
        if trace.committed is not True:
            return

        t, found = self.operands(trace.instr.encoding)
        if t is None:
            return

        for name, kind, field, written in found:
            bins = self.bins.get((kind, t, name), None)
            if bins is None:
                continue
            value = (trace.dst if written else trace.src).get(field, None)
            if value is None:
                continue

            # Only the bin of each bit can be hit, so it alone is sampled : sampling the coverpoint would check every bin
            clear, set_ = bins
            value &= (1 << len(clear)) - 1
            for i in range(len(clear)):
                b = (set_ if value >> i & 1 else clear)[i]
                if b is not None:
                    b.sample(i)


COVERPACKAGES.append(Registers())
