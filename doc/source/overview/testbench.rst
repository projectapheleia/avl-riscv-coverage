Coverage in a Testbench : RVFI
==============================

A testbench which simulates the RTL of a core can collect the coverage of the program the core
executes, without a simulator log. The core reports each instruction as it retires on its
`RISC-V Formal Interface <https://github.com/YosysHQ/riscv-formal/blob/main/docs/rvfi.md>`_ (RVFI):
the instruction, the registers it read and wrote, its memory access and whether it trapped. Many
open cores have an RVFI, usually enabled with the ``RISCV_FORMAL`` define.

Two avl components do the work. :any:`_rvfi.RvfiMonitor` reads the RVFI of one hart and writes an
:any:`_rvfi.RvfiItem` for each instruction. :any:`_rvfi.RvfiCoverage` gives each to the same
:any:`_tracer.Tracer` the simulator logs use (:doc:`trace`), and samples the coverage packages in
the report phase. avl writes the coverage to coverage.json when the simulation ends, with any other
coverage of the testbench.

.. graphviz::

   digraph Rvfi {
     rankdir=LR;
     node [shape=box];

     hart0 [label="hart 0 RVFI"];
     hart1 [label="hart 1 RVFI"];
     m0 [label="RvfiMonitor\ncore 0"];
     m1 [label="RvfiMonitor\ncore 1"];
     cov [label="RvfiCoverage"];
     json [label="coverage.json"];

     hart0 -> m0 -> cov;
     hart1 -> m1 -> cov;
     cov -> json [label="report phase"];
   }

Requirements
------------

- A core with an RVFI. It may retire several instructions a cycle (NRET retire channels) : the monitor
  takes NRET from the width of ``rvfi_valid``, and reads every channel
- An avl testbench (cocotb) whose simulator gives Python access to the ``rvfi_*`` signals. With
  Verilator, cocotb's makefiles build with ``--public-flat-rw``, which does this
- The elf file the core executes. Only the instructions of the elf file are traced

Adding it to a testbench
------------------------

Steps 1 and 2 are done in the test, before the environment is built : ``setup`` must come before the
coverage component, and the monitors read their Factory variables when they are built.

1. **Read the elf file and load the coverage.** Call :any:`_setup.setup`. It takes the elf file and,
   as the command line does, any extensions the elf file does not record (``extensions=["S"]``) and
   directories of your own coverage packages (``packages=[...]``).

2. **Configure each monitor** with the avl Factory:

   .. list-table::
      :header-rows: 1
      :widths: 15 85

      * - Variable
        - Value
      * - ``hdl``
        - The handle which has the ``rvfi_*`` signals, usually the instance of the core
      * - ``clk``
        - The clock of the core. The RVFI is read on its falling edge
      * - ``core``
        - The core number of the hart, 0 by default. Each hart of a testbench needs its own
      * - ``csrs``
        - The CSRs whose writes are traced, none by default. The core must have each on its RVFI
          (``rvfi_csr_<name>_rmask``, ``_rdata``, ``_wmask``, ``_wdata``). Give ``mstatus``, the
          trap delegation CSRs and ``satp`` where the core has them : the coverage of modes, traps
          and memory translation follows them

3. **Build the components.** In the environment, build one :any:`_rvfi.RvfiMonitor` for each hart
   and one :any:`_rvfi.RvfiCoverage` for the testbench, and connect the ``item_export`` of each
   monitor to the ``items`` of the coverage.

4. **End the test** as any avl test ends, by dropping the objections of the run phase once the
   program has finished. Coverage is sampled during the report phase. If no elf instruction was
   traced, the test fails : check the elf file, clock, reset and monitor connections.

5. **Report the coverage.** coverage.json is written in the directory the simulation runs in, when
   it ends. Make the html report from it, or merge it with the coverage of other runs, with
   ``avl-riscv-coverage-report`` (:doc:`report`). ``--exclude rvfi`` leaves out the bins no RVFI can
   hit (:doc:`exclusions`).

This snippet shows the coverage wiring. Add it to an existing environment whose run phase drives the
clock, resets the core and holds an objection until the program finishes.

.. code-block:: python

    import avl
    import avl_riscv_coverage as rc
    import cocotb

    class env(avl.Env):
        def __init__(self, name, parent):
            super().__init__(name, parent)
            self.monitor = rc.RvfiMonitor("monitor", self)
            self.coverage = rc.RvfiCoverage("coverage", self)
            self.monitor.item_export.connect(self.coverage.items)

        # run_phase : start the clock, reset the core, raise an objection and drop it when the program ends

    @cocotb.test
    async def test(dut):
        rc.setup("program.elf")
        avl.Factory.set_variable("env.monitor.hdl", dut.cpu)
        avl.Factory.set_variable("env.monitor.clk", dut.clk)
        await env("env", None).start()

With two harts, build ``monitor0`` and ``monitor1``, connect both to the one coverage component, and
give each its own ``hdl`` and ``core``.

The rvfi example (:doc:`../examples/examples`) provides a complete PicoRV32 testbench and compares bin
counts with spike running the same elf, except the bins the end-of-test loop changes, which are
listed in differences.txt.

What is not covered
-------------------

The RVFI of a core does not report everything a simulator log does. What it does not report is left
unknown, so is not covered, rather than taken to be zero :

- the cause of a trap. An instruction which trapped is traced as not having completed, without its
  exception. An interrupt is not traced
- the floating point and vector registers, the rounding mode and the floating point flags : RVFI
  has only the integer registers
- CSR writes, except to the CSRs the monitor is given. The bits of a CSR a write neither writes nor
  reads keep the value the trace last had

The bins these leave out of reach whatever the test are named in the exclusion file ``rvfi``
(:doc:`exclusions`), which the report takes : ``avl-riscv-coverage-report coverage.json --exclude rvfi``.
Those which need a CSR the monitor is not given depend on the testbench : ``rvfi_no_csrs`` names them for a
monitor given none, its default (``--exclude rvfi rvfi_no_csrs``). A testbench which gives some copies it without the
lines of those.

Instructions are traced in the order of ``rvfi_order``, which counts from 0 after reset. A load is traced at the address its base
register and offset give, as a core may give the mask of the whole word for a narrower load
(PicoRV32 does).
