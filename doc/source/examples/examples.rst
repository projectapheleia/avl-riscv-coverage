Examples
========

The examples directory holds a suite of small bare metal programs. Each is compiled, run on spike with instruction and commit logging (spike -l --log-commits) and \
has coverage generated from the elf and the log.

In order to run the examples you will need to have installed:

- The development build of avl-riscv-coverage

- A `riscv GNU toolchain <https://github.com/riscv-collab/riscv-gnu-toolchain>`_. The programs are bare metal and link no libraries, so any will do

- `spike <https://github.com/riscv-software-src/riscv-isa-sim>`_

- `QEMU <https://www.qemu.org>`_ (qemu-system-riscv64), for the qemu and qemu_spike examples

- `Verilator <https://www.veripool.org/verilator>`_, git and access to GitHub (PicoRV32 is fetched when it is run), for the rvfi example

.. code-block:: bash

    cd examples

    # All examples
    make -j 8 sim

    # One example
    cd basic
    make sim

The toolchain is found on the PATH under any of the usual prefixes (riscv64-unknown-elf-, riscv64-elf-, riscv-none-elf- ...) and spike as spike. To use others:

.. code-block:: bash

    make sim RISCV_PREFIX=/opt/riscv/bin/riscv64-unknown-elf- SPIKE=/opt/riscv/bin/spike

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Example
     - Shows
   * - basic
     - The default flow: an RV64GC C program, the coverage provided with the tool, the html report.
   * - rv32
     - An RV32 program. The base is read from the elf, so the coverage is that of RV32. The test closes the operand coverage of the \
       immediate shifts by executing every shift amount.
   * - extensions
     - Extensions beyond GC (Zba, Zbb, Zbs, Zicond). They are taken from the architecture the elf was compiled for.
   * - privileged
     - Supervisor mode instructions, which an elf does not record, added with --extensions.
   * - isa
     - The ISA coverage: a directed test of the corner cases the ISA coverage plan looks for, in machine and user mode.
   * - csr
     - The CSR coverage: a directed test which sweeps every CSR - read, write, set and clear - from each mode which can \
       access it, then takes each exception and three interrupts to machine mode, and those delegated to supervisor mode.
   * - memory
     - The memory coverage: a directed test which makes every PMP entry match in each of its ways, permit and refuse, and \
       reaches the same page through Sv39, Sv48 and Sv57 at each size, with each permission, raising each reason for a \
       page fault. The loads and stores are made from machine mode as another mode, with mstatus.MPRV.
   * - bitmanip
     - Bit manipulation (Zba, Zbb, Zbc, Zbs): a directed test of what each instruction does.
   * - zicond
     - Zicond: the conditional zero instructions, with each condition and value.
   * - zfh
     - Half precision floating point (Zfh): the floating point coverage at a third precision.
   * - zfa
     - Zfa: every constant of fli, the minimum and maximum of NaNs, rounding, the modular conversion and the quiet comparisons.
   * - zc
     - Code size reduction (Zcb, Zcmp, Zcmt): the compressed loads and stores, push and pop of each register list, and the jump table.
   * - cbo
     - The cache block operations (Zicbom, Zicboz) from each mode, with each enable of menvcfg and senvcfg.
   * - crypto, crypto32
     - Scalar cryptography (Zk, Zks) in RV64 and RV32: the bit manipulation of cryptography, AES, SHA-2, SM3, SM4 and the \
       entropy source, read from machine and user mode.
   * - vector
     - The vector extension: every instruction at each element width and group size, masked and unmasked, with every class \
       of value, and the loads and stores which fault part way. The largest example : about a minute.
   * - zvfh
     - Half precision vectors (Zvfh): the test of the vector example on a processor with Zvfh, where the floating point \
       instructions are legal, and covered, with elements of 16 bits.
   * - hypervisor
     - The hypervisor extension: the hypervisor loads, stores and fences in M, HS, U, VS and VU, page faults of both stages \
       of translation, every trap return between the modes, environment calls taken to M, HS and VS, and the cache block \
       operations of a guest: disabled by each of menvcfg, henvcfg and senvcfg, and with cbo.inval made a flush by \
       henvcfg and by senvcfg.
   * - hazards
     - The hazard coverage: a directed test which puts every type of instruction after every other, for each operand, and \
       memory accesses and CSR writes immediately before they are used. Then the same with a jump, a taken branch, a trap \
       and a trap return between the two, and with an instruction which those stop being executed.
   * - multicore
     - Two harts in one trace.
   * - qemu
     - The default flow, run on QEMU in place of spike.
   * - qemu_spike
     - The collection of coverage, checked to be the same from the log of spike and of QEMU: three elfs run on both, and every bin \
       which is hit compared hit by hit. The bins which differ because the simulators do are named in differences*.txt, each with its reason.
   * - custom_package
     - Adding coverage with --packages: branch outcomes and register dependencies, using the previous and next executed instruction.
   * - regression
     - Several tests: one hierarchical report of them merged (avl-riscv-coverage-report), and ranked with avl-coverage-analysis.
   * - closure
     - Coverage closure: a test generated from the coverage of another (avl-riscv-coverage-generate), with a snippet for each bin \
       it missed. The two merged cover every instruction in every mode, and every operand.
   * - closure_custom
     - Coverage closure of your own coverage, with --generators: a generator for each covergroup of custom_package, and --scope to \
       keep the test to them.
   * - api
     - Using the library from python, without collecting coverage.
   * - rvfi
     - Collects PicoRV32 coverage through its RISC-V Formal Interface (RVFI) in a cocotb testbench on Verilator \
       (:doc:`../overview/testbench`), then again with its RVFI repacked on two retire channels (NRET = 2). PicoRV32 is \
       fetched at a pinned commit. Bin counts of each run are compared with spike running the same elf, except the bins the \
       end-of-test loop changes, which are listed in differences.txt.

Running on QEMU
---------------

spike is the simulator of the examples. An example is run on QEMU with SIM=qemu:

.. code-block:: bash

    cd basic
    make sim SIM=qemu

The elf is the same: it is run on the spike machine of QEMU, which has the memory map and host interface of spike. The log is \
<test>.qemu.log and the report output_qemu/html/index.html, so a test can be run on both. The cpu of QEMU is made from MARCH (QEMU_CPU), as the ISA of spike is.

See :doc:`../overview/trace` for where the two simulators differ. The expected.txt of an example is what spike does:

- the isa, csr, memory, zfh and zc examples fail on QEMU, which does not trap a misaligned load or store, sets the accessed and dirty bits of a page \
  where spike raises a page fault, and has neither the time CSR nor all the performance counters of spike
- the cbo example fails: the stores of cbo.zero are not found in the log of QEMU, and it does not raise the access fault of spike
- the closure example does not end on QEMU: its generated test waits for an interrupt (wfi) which spike does not wait for
- the hypervisor example refuses to run on QEMU, which does not take the test into the guest: it loops, and the log grows without end
- the vector and zvfh examples are not run on QEMU: the vector registers are not read from its log
- the regression example keeps one coverage for each test, so is run on one simulator or the other, from clean

The others pass on both.

Self Checking
-------------

The examples are also the tests of the tool. A program returns 0 to pass, and its coverage is checked against the expected.txt of the \
example (common/check.py): ``make sim`` fails if a bin was not hit the number of times expected, or a level of the hierarchy is not covered \
as expected.

.. code-block:: text

    # <covergroup> : <coverpoint> : <bin> : <hits>
    ISA/M/division/div : case : divide_by_zero : 1
    ISA/I/load_store/lw : exception : covered : 100%
    ISA/I/instructions : supervisor_mode : absent

Common Flow
-----------

The examples share their make rules, startup code and linker script (examples/common). A program provides main, and returns 0 to pass.

.. literalinclude:: ../../../examples/common/common.mk
    :language: make

An example then only states what is different about it:

.. literalinclude:: ../../../examples/privileged/Makefile
    :language: make

Custom Coverage
---------------

The custom_package example adds two packages. The first finds whether a branch was taken from the instruction executed after it:

.. literalinclude:: ../../../examples/custom_package/packages/_branch.py
    :language: python

The second finds an instruction which reads the register written by the instruction executed before it. It is the idea of the \
hazard coverage provided with the tool (:doc:`../coverage/hazards_plan`), at its simplest:

.. literalinclude:: ../../../examples/custom_package/packages/_dependency.py
    :language: python

Coverage Closure
----------------

The closure example runs a compiled C program, generates a test from its coverage and runs that (:doc:`../overview/closure`). \
Its expected.txt checks the two merged: every instruction executed in every mode, every operand of every instruction with every value.

.. literalinclude:: ../../../examples/closure/Makefile
    :language: make

The closure_custom example does the same for the coverage of the custom_package example, with a generator for each of its covergroups:

.. literalinclude:: ../../../examples/closure_custom/generators/_branch.py
    :language: python

Library
-------

The api example uses the parsed elf and trace directly, to report the code which was never executed and how much of each extension \
the program uses:

.. literalinclude:: ../../../examples/api/report.py
    :language: python
