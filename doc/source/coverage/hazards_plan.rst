Hazard Coverage Plan
====================

This is the plan for the hazard coverage provided with the tool (``avl_riscv_coverage/coverage_packages/hazards``), and
the reference to it: what is covered, what every coverpoint and bin means, and what is not covered.

Scope
-----

The ISA coverage (:doc:`isa_plan`) is of one instruction at a time. The hazard coverage is of **two**: an instruction, and
the instruction executed immediately before it, where the later one uses something the earlier one used -

- a **register** the earlier instruction wrote or read
- **memory** the earlier instruction stored to or loaded from
- a **CSR** the earlier instruction wrote

A second form puts a **discontinuity** between the two - a taken branch, a jump, an instruction which trapped or a trap
return - and covers the first instruction of the new path using what the instruction before the discontinuity wrote.

A third is of an instruction which was **not executed**: the one placed after the discontinuity in the program, which a
pipeline has usually fetched before it knows better. Had it been executed it would have written a register which the
first instruction of the new path reads, and nothing of it may be seen.

The specification has nothing to say about these: an instruction always sees the result of the one before it. They are
the cases in which an implementation has work to do for that to be true - forwarding a result which is not yet
written, stalling until it is, keeping two writes in order. The coverage says that a test put the implementation in
each of those positions. It does not know what the implementation did about it.

Nothing here depends on a particular pipeline. Which of the cases are hazards for an implementation, and which it never
notices, is for the user to decide: a short in-order pipeline has no interest in a write after a read, and one which
renames registers has.

Changes of Value
----------------

A hazard is only counted if the write which makes it one **changed the value** of the register, the memory or the CSR.
Writing the value which is already there proves nothing: had the later instruction been given the old value in error, or
the two writes been made in the wrong order, the result would have been the same. So

- where the later instruction reads, the earlier one must have written a new value
- where the later instruction writes, it must itself have written a new value

The values come from the commit log: registers are followed from reset, and memory from the contents of the elf file
through every store.

Types of Instruction
--------------------

A dependency between every pair of instructions would be several hundred thousand bins, nearly all of them the same
case. What matters to a pipeline is where the earlier result is produced and where the later operand is needed: that a
branch used the result of a load, not which branch and which load. So the coverage is of **types** of instruction
(:any:`instruction_type`), for each operand:

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Type
     - Instructions
   * - computational
     - The integer computational instructions: add, shifts, comparisons, lui, auipc, and those of the bit manipulation
       and Zicond extensions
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
     - fence, ecall, ebreak, the trap returns, sfence.vma
   * - float_load, float_store
     - Loads to and stores of a floating point register
   * - float_computational
     - Floating point add, subtract, multiply, fused multiply-add, minimum, maximum, sign injection
   * - float_divide
     - Floating point division and square root
   * - float_compare
     - Floating point comparisons and classify, which write an integer register
   * - float_convert
     - Floating point conversions and moves, between formats and to and from the integer registers
   * - vector
     - The "V" extension
   * - other
     - Any instruction of an extension which has no type yet

A compressed instruction has the type of the instruction it expands to, and uses the registers that instruction does:
the stack pointer of ``c.lwsp`` and the link register of ``c.jalr`` are dependencies, though they are not in the
encoding (:any:`register_operands`).

Structure
---------

Beneath ``Hazards`` there is a level for each thing a dependency can be on, then for each kind of dependency:

.. code-block:: text

    Hazards
      integer                           a dependency on an integer register
        registers                       which register it was on
        read_after_write / <type>       an instruction of the type reads what the instruction before wrote
        write_after_write / <type>      ... writes what the instruction before wrote
        write_after_read / <type>       ... writes what the instruction before read
        read_after_write_across / <type>   ... reads what was written before a branch, jump or trap
        read_after_squashed_write / <type> ... reads what the instruction after a branch, jump or trap,
                                           which was not executed, would have written
      floating_point                    the same, for a floating point register
      vector                            the same, for a vector register
      memory
        load_after_store                a load of memory the instruction before stored
        store_after_store
        store_after_load
        load_after_store_across         a load, after a branch, jump or trap, of memory stored before it
      csr
        read_after_write                a CSR the instruction before wrote : read, or used without being named

    Hazards/integer/read_after_write/branch      covergroup : a branch reads what the instruction before wrote
        rs1                                         coverpoint : in its rs1
            computational, multiply, load ...           bins : the type of the instruction before

In every covergroup the instruction is the **later** of the two, its coverpoints are its operands, and the bins are the
type of the instruction executed **before** it. So the load-use case - an instruction needing the result of a load in
the cycle after it - is the ``load`` bin of every coverpoint beneath ``read_after_write``, and
``Hazards/integer/read_after_write/branch : rs1 : load`` is a branch decided on what was just loaded.

Across a Discontinuity
----------------------

``read_after_write_across`` and ``load_after_store_across`` are the same dependency with one instruction between the
two, which redirects the program (:any:`discontinuity`):

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - Bin
     - The instruction between, and the later instruction
   * - taken_branch
     - A conditional branch which was taken. The later instruction is its target
   * - jump
     - A jump of any kind: jal, jalr, those of the compressed extensions, the jumps of Zcmt (cm.jt, cm.jalt) and the
       returns of Zcmp (cm.popret, cm.popretz). The later instruction is its target
   * - trap
     - An instruction which raised an exception. The later instruction is the first of the trap handler
   * - trap_return
     - mret or sret. The later instruction is the one returned to

The instruction which wrote may still be in the pipeline when the redirection is made, and what is flushed for it must
not take the result with it: the first instruction of a handler reading a register written just before the trap, a
function reading an argument set up just before the call, a return address loaded just before the return.

A register which the instruction between wrote itself (the return address of a jump) is not counted, as it no longer
holds what the earlier instruction wrote. The instruction after a branch which is *not* taken is not counted either:
that is an ordinary dependency at a distance of two.

Instructions Which Are Not Executed
-----------------------------------

``read_after_squashed_write`` looks the other way from the same discontinuity. The instruction at the next address
after a taken branch, a jump, an instruction which trapped or a trap return is not executed, but it is what a pipeline
fetches next, and it may be decoded - or further - before the redirection is known:

.. code-block:: text

    beq   a0, a1, target      taken
    ld    a5, 0(s0)           not executed : would have written a5
    ...
    target:
    add   a4, a5, a2          reads a5 : must have the value from before the branch, and must not wait for the load

The covergroup is that of the instruction which is executed (``add``: computational), its coverpoints are its operands,
and the bins are the type of the instruction which was not (``load``). The ``discontinuity`` coverpoint says why it
was not executed.

The instruction is found in the elf file, at the address after the discontinuity. A branch or jump to that address
executes it, and is not counted. As it was never executed it has no value, so this is the one hazard counted without a
change of value. Only registers are covered: the address of a store which was not executed is not known.

A register file is that of the register the dependency is on, not of the instruction: ``fcvt.d.w`` reading an integer
register written by an add is under ``integer``.

Each file is documented with every coverpoint, its bins and why they are there. That documentation is the plan and the
reference - the pages below are generated from it:

.. toctree::
   :maxdepth: 1

   hazards/registers
   hazards/memory
   hazards/csr

.. list-table::
   :header-rows: 1
   :widths: 18 30 52

   * - File
     - Level
     - Covers
   * - :doc:`_registers.py <hazards/registers>`
     - Hazards/integer, Hazards/floating_point, Hazards/vector
     - A register read after it is written, written after it is written and written after it is read, by type of
       instruction and operand; read after it is written across a discontinuity, and after a write which a discontinuity
       stopped being executed; every register
   * - :doc:`_memory.py <hazards/memory>`
     - Hazards/memory
     - A load after a store, a store after a store and a store after a load which share bytes: how they overlap, and the
       types of instruction; a load after a store across a discontinuity
   * - :doc:`_csr.py <hazards/csr>`
     - Hazards/csr
     - A CSR read after it is written; the rounding mode, the floating point flags and the state of a trap return used
       immediately after they are written

Only what the processor has is covered. A type of instruction with no instruction in the ISA has no covergroup and no
bin, a type which cannot write a register of a file is not a bin of that file, and a processor without floating point
has no ``Hazards/floating_point``.

What the Trace Must Hold
------------------------

All of the hazard coverage needs the commit log (``spike -l --log-commits``, :doc:`../overview/trace`). Which registers
two instructions share follows from their encodings, but whether a value changed, the addresses of memory accesses and
which instruction trapped do not. With ``spike -l`` alone the covergroups are there, and nothing is hit.

Limits
------

- **Distance.** Only the instruction executed immediately before is considered, and the one before a discontinuity. A
  pipeline which forwards from two or three instructions back has other dependencies at those distances, which are not
  covered.
- **Interrupts.** A trap is found from the instruction which raised the exception. An interrupt has none, nor has the
  exception of a fetch, so the first instruction of the handler is counted as following the instruction executed before
  it. A branch or a jump before it is not a discontinuity: its target was not executed.
- **Timing.** The coverage is of the order instructions were executed in. Whether two instructions were in the pipeline
  together - they are not, if the first was followed by a stall or an interrupt - is not known.
- **Traps.** An instruction which trapped wrote nothing. The first instruction of the handler is not counted as
  depending on it, but on the instruction before it (``read_after_write_across``).
- **Impossible bins.** A bin is there if the encodings allow it, and is not removed because a program would not do it:
  a load from the address a comparison wrote. Such bins can be hit (the access raises an exception, and is still a
  dependency), or are left for the user to waive.
- **Closing the coverage.** Compiled code covers little of this by chance. The hazards example
  (:doc:`../examples/examples`) shows the directed way: a macro for each type of instruction, every type put after
  every other, and a trap handler for each type whose first instruction is the one which reads.
