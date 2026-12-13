Welcome to AVL RISCV Coverage's Documentation
=============================================

What is AVL RISCV Coverage?
---------------------------

**AVL** is the Apheleia Verification Library. **AVL RISCV Coverage** is a framework for generating RISCV functional \
coverage from the elf file of a test and a record of its execution.

Collecting Coverage
-------------------

The record of the execution can come from any of three sources:

.. list-table::
   :header-rows: 1
   :widths: 12 33 55

   * - Source
     - What executes the test
     - Collected with
   * - **SPIKE**
     - The `spike <https://github.com/riscv-software-src/riscv-isa-sim>`_ instruction set simulator
     - The ``avl-riscv-coverage`` command, from the log of spike (:ref:`trace-spike`)
   * - **QEMU**
     - The `QEMU <https://www.qemu.org>`_ emulator
     - The ``avl-riscv-coverage`` command, from the log of QEMU (:ref:`trace-qemu`)
   * - **RVFI**
     - The RTL of a core, in a cocotb testbench
     - :any:`_rvfi.RvfiMonitor` and :any:`_rvfi.RvfiCoverage`, from the RISC-V Formal Interface of the core (:doc:`../overview/testbench`)

All three give what they report to the same :any:`_tracer.Tracer`, so the coverage packages and the report are the same
whichever is used.

.. graphviz::

   digraph Sources {
     rankdir=LR;
     node [shape=box];

     spike [label="SPIKE log"];
     qemu [label="QEMU log"];
     rvfi [label="RVFI of a core"];
     tracer [label="Tracer"];
     packages [label="Coverage packages"];
     json [label="coverage.json"];

     spike -> tracer;
     qemu -> tracer;
     rvfi -> tracer;
     tracer -> packages -> json;
   }

With SPIKE or QEMU no time and resource consuming RTL simulations have to be run in order to establish the benefit \
of new tests. This is particularly useful with a RAG (Random Assembly Generator). With RVFI the coverage is of what the RTL of \
the core executed, collected in the simulation which verifies it.

What each source can cover differs:

.. list-table::
   :header-rows: 1
   :widths: 40 20 20 20

   * -
     - SPIKE
     - QEMU
     - RVFI
   * - Instructions and operands
     - Yes
     - Yes
     - Yes
   * - Integer values and privilege modes
     - Yes
     - Yes
     - Yes
   * - Exceptions and interrupts
     - Yes
     - Yes
     - No
   * - Floating point values, rounding modes and flags
     - Yes
     - Yes
     - No
   * - Vector values
     - Yes
     - No
     - No
   * - CSR writes
     - Yes
     - Those QEMU logs
     - Those the monitor is given

Contributing Coverage
---------------------

This library provides the simple framework for developing coverage, and encourages the wider community to contribute the \
coverage packages themselves.
