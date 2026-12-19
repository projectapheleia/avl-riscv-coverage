.. avl documentation master file, created by
   sphinx-quickstart on Sun Jan 12 13:21:12 2025.
   You can adapt this file completely to your liking, but it should at least
   contain the root `toctree` directive.

Apheleia Verification Library Documentation
===========================================

.. image:: /images/apheleia_logo.png
   :align: center

.. toctree::
   :maxdepth: 1
   :caption: Contents:

   introduction/introduction
   quickstart/quickstart
   overview/isa
   overview/elf
   overview/trace
   overview/testbench
   overview/report
   overview/exclusions
   coverage/isa_plan
   coverage/csr_plan
   coverage/memory_plan
   coverage/discontinuities_plan
   coverage/hazards_plan
   coverage/toggles_plan
   packages/packages
   examples/examples
   modules/all_modules

.. code-block:: bash

    usage: avl-riscv-coverage [-h] [--ref REF] [--extensions [EXTENSIONS ...]] [--packages [PACKAGES ...]] [--no-default-packages] [--elf ELF] [--trace TRACE] [--simulator {spike,qemu}] [--output OUTPUT] [--exclude [EXCLUDE ...]] [--html] [--verbose]

    options:
      -h, --help            show this help message and exit
      --ref REF             Pointer to instr_dict.json (generated from https://github.com/riscv/riscv-opcodes) (default: ./avl-riscv-coverage/avl_riscv_coverage/instr_dict.json)
      --extensions [EXTENSIONS ...]
                            List of extensions to add to those of the elf file (e.g. the privileged extensions S H, which an elf file does not record)
      --packages [PACKAGES ...]
                            List of directories of python packages containing covergroups, in addition to those provided
      --no-default-packages
                            Do not load the coverage packages provided with the tool
      --elf ELF             Elf file for testcase
      --trace TRACE         Trace file : the log of spike (-l, with --log-commits for the coverage of values, modes and exceptions) or of QEMU (one-insn-per-tb, -d exec,int,nochain, with cpu,fpu for the same)
      --simulator {spike,qemu}
                            Simulator which wrote the trace (default: told from the trace)
      --output OUTPUT       Output directory for report
      --exclude [EXCLUDE ...]
                            Exclusion files : bins left out of the coverage, written to <output>/coverage.excluded. A file provided is given by its name : spike, qemu, rvfi or rvfi_no_csrs, the bins the trace of each cannot hit
      --html                Generate the hierarchical HTML report (<output>/html/index.html)
      --verbose             Verbose messages


Indices and tables
==================
* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
