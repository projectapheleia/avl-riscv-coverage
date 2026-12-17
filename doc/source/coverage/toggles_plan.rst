Toggle Coverage Plan
====================

This is the plan for the toggle coverage provided with the tool (``avl_riscv_coverage/coverage_packages/toggles``), and
the reference to it: what is covered, what every coverpoint and bin means, and what is not covered.

Scope
-----

The ISA coverage (:doc:`isa_plan`) covers the values each instruction computes with by their classes: the extremes,
zero, one, the signs. The toggle coverage covers them **bit by bit**: every bit of every register an instruction reads
or writes has been 0, and has been 1.

A bit of a data path which is stuck at 0 is never seen while every value passing through it has that bit clear, and one
stuck at 1 while every value has it set. Two bits shorted together are never seen while they are always equal. The
classes of a value do not show this: a test can reach every one of them with the upper half of a register always zero.

The specification has nothing to say about data paths: every bit of a register is part of its value. Like the hazards
(:doc:`hazards_plan`), this is coverage of what an implementation has to get right, and does not depend on a particular
one.

Types of Instruction
--------------------

A bit is carried by the unit which executes an instruction, and every instruction of the unit uses it: the bits of the
result of add and of sub are those of one adder. Every bit of every instruction would be ten times the bins, nearly all of
them the same case. So the coverage is of the **types** of instruction of the hazard coverage (:any:`instruction_type`):
computational, multiply, divide, load, store, branch, jump, atomic, csr, system, the floating point types, vector and
other. A compressed instruction has the type of the instruction it expands to.

The cost is that a type is satisfied by whichever of its instructions sets a bit. ``computational`` is the adder, the
shifter and the logical unit of an implementation: a bit of the result set by an or proves nothing of the adder.

Structure
---------

Beneath ``Toggles`` there is a level for each register file, then a covergroup for each type of instruction which has an
operand in it:

.. code-block:: text

    Toggles
      integer                           the integer registers : XLEN bits
        computational, multiply ...     a covergroup for each type of instruction
      floating_point                    the floating point registers : FLEN bits
        float_load, float_computational ...

    Toggles/integer/load                covergroup : the values a load read and wrote
        rs1                                 coverpoint : the base register
            bit0_clear, bit0_set ...            bins : each bit, 0 and 1
        rd                                  coverpoint : the value loaded

The file is that of the register, not of the instruction: ``fcvt.d.w`` is under ``integer`` for its rs1 and under
``floating_point`` for its fd. The vector registers are not covered (see Limits); the scalar operands of the vector
instructions are, as the type ``vector``.

Every operand of every instruction is counted, each time the instruction completes: one bin of each bit, clear or set.

Bits Which Cannot Be Set
------------------------

The value of a register is the whole register: a store of a byte reads all of rs2, and a narrower load, a W
instruction and a single precision value in a double precision register fill it. Some bits, though, no instruction of a
type can set without trapping, and those have only the bin of being clear:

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
     - 0 and 1 (none with Zabha)
     - The address must be aligned to the size of the access, or the instruction traps
   * - jump : rd
     - 0 (and 1 without C)
     - The return address is that of an instruction

Addresses are another matter. The base of a load or store, the target of jalr and a return address hold addresses, and
their upper bits are set only by an address with them set: memory there, or a virtual address of the upper half of the
address space. Which bits that is depends on the processor and its memory, not the ISA, so those bins are not removed:
the toggles example sets them with a page of each half, and the rest are for the user to waive.

Each file is documented with every coverpoint, its bins and why they are there. That documentation is the plan and the
reference - the page below is generated from it:

.. toctree::
   :maxdepth: 1

   toggles/registers

.. list-table::
   :header-rows: 1
   :widths: 18 30 52

   * - File
     - Level
     - Covers
   * - :doc:`_registers.py <toggles/registers>`
     - Toggles/integer, Toggles/floating_point
     - Every bit of every register operand, read or written, clear and set, by type of instruction

Only what the processor has is covered. A type of instruction with no register operand of a file has no covergroup, and
a processor without floating point has no ``Toggles/floating_point``.

What the Trace Must Hold
------------------------

The toggle coverage needs the commit log (``spike -l --log-commits``, :doc:`../overview/trace`): the values of the
registers are not in the instruction log. With ``spike -l`` alone the covergroups are there, and nothing is hit. From the
RISC-V Formal Interface of a core (:doc:`../overview/testbench`) the integer registers are covered, and the floating
point registers are not.

Limits
------

- **Instructions which trap.** An instruction which raised an exception wrote nothing, and is not counted at all.
- **Registers which are not in the encoding.** The stack pointer of ``c.addi16sp`` and ``c.lwsp``, the link register of
  ``c.jal`` and the registers of a list of Zcmp are not counted. The same instructions with the registers in the
  encoding cover the same bits.
- **Vector registers.** A vector register group is VLEN bits or more, and is held by element: the coverage of its values
  is of elements, in ``ISA/V``.
- **Units.** A type is a set of instructions, and the coverage cannot tell which unit of an implementation set a bit.
- **Neighbours.** Each bin is of one bit. That two neighbouring bits have been different is not covered: values whose
  bits alternate (0x5555... and 0xaaaa...), as the toggles example uses, show it, and so do most values a program makes.
- **Closing the coverage.** Compiled code leaves the upper bits of most operands clear. The toggles example
  (:doc:`../examples/examples`) shows the directed way: every operand of every type given two values whose bits
  alternate, the base of a load or store given all its bits through address translation, and the jumps placed in a
  block aligned to 64K.
