Trace File
==========

Currently only SPIKE traces are supported.

.. code-block:: bash

    spike -l --log-commits --log=test.log --isa=rv64gc test.elf

``-l`` logs the address and encoding of each instruction about to be executed. This is all that is needed for the coverage of instructions \
and their operands.

``--log-commits`` adds what each instruction did, and is needed for the coverage of values, modes and exceptions:

.. code-block:: text

    core   0: 0x0000000080000080 (0x02b54633) div     a2, a0, a1
    core   0: 3 0x0000000080000080 (0x02b54633) x12 0xfffffffffffffffd
    core   0: 0x00000000800003ae (0x00151583) lh      a1, 1(a0)
    core   0: exception trap_load_address_misaligned, epc 0x00000000800003ae
    core   0:           tval 0x0000000080002001

- the privilege mode the instruction was executed in (3 : M, 1 : S, 0 : U)
- the registers and CSRs it wrote, and the memory it accessed. The values of its source registers are followed from the writes of the \
  instructions before it
- an instruction which trapped has an exception in place of a commit

A log of commits alone (``--log-commits`` without ``-l``) is also accepted, but has no record of the instructions which trapped.

Only instructions executed from the elf file are traced, so the boot rom of the simulator is ignored. If the encoding in the trace is not that \
of the elf file (self modifying code) the encoding of the trace is used.

After parsing (:any:`_spike.parse_spike_log`) a doubly-linked-list of all instructions observed in the given application is available (:any:`_trace.TRACE`) for \
each processor ID.

.. graphviz::

   digraph DLL {
     rankdir=LR;
     node [shape=record];

     /* List nodes */
     n1 [label="1st Executed"];
     n2 [label="2nd Executed"];
     n3 [label="3rd Executed"];

     n1 -> n2 [label="next"];
     n2 -> n3 [label="next"];

     n2 -> n1 [label="prev"];
     n3 -> n2 [label="prev"];
   }

Trace Object
------------

The :any:`_trace.Trace` class is a linked list element that contains all information regarding the current, \
previous, and next executed instruction.

With the commit log it also holds what the instruction did:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Attribute
     - Value
   * - mode
     - Privilege mode the instruction was executed in: 'M', 'S' or 'U'
   * - committed
     - True if the instruction completed, False if it trapped
   * - trap, tval
     - The exception raised ('illegal_instruction', 'load_page_fault' ...) and its trap value
   * - traps
     - The traps taken since the instruction traced before, as (interrupt, code, mode): (False, 2, 'M') an illegal
       instruction taken to machine mode, (True, 7, 'M') a machine timer interrupt. Usually one, on the first instruction
       of a handler
   * - state
     - The CSRs as they were last written, before the instruction, by name. Only those the trace has seen written
   * - src
     - Value of each source register operand before the instruction, by operand name
   * - dst
     - Value written to each destination register operand, by operand name
   * - writes
     - Every register written, by register ('x5', 'f10')
   * - mem
     - Memory accesses, as (address, data, size). Data and size are None for a load
   * - accesses
     - How each access to memory was translated and protected (:any:`Access`): the fetch of the instruction, then its loads
       and stores, including one which raised a page or access fault. Worked out from the CSRs and the contents of memory -
       see :doc:`../coverage/memory_plan`
   * - csr
     - CSRs written, by name
   * - frm, fflags
     - Rounding mode held in frm before the instruction; accrued exception flags it newly set
   * - changes, csr_changes
     - Registers ('x5', 'f10') and CSRs (by name) whose value the instruction changed. One written with the value it already
       held is not one. Registers are followed from reset
   * - stored
     - True if the instruction changed the contents of memory, which are followed from those of the elf file

Without the commit log these are None or empty.

By having reference to the previous and next instruction the user can inspect the application for sequences, for example:

1. A register dependency between a 2 subsequent instructions
2. The distance between a branch / jump instruction and its destination
