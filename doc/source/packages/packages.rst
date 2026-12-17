Coverage Packages
=================

All coverage packages should be extended from :any:`_coverage.CoverPackage`.

In the constructor the user must declare the variables to be sampled and create the AVL Coverage Groups, Points and Crosses.

The user can use the global :any:`_isa.ISA` dictionary and :any:`_isa.Encoding` class to declare the bins.

Once declared an instance of the class must be added to the :any:`_coverage.COVERPACKAGES` list. As this is called later, Extensions can be used to filter.

The name of a covergroup is its place in the hierarchy of the report (:doc:`../overview/report`), levels separated by ``/``: ``ISA/M/division/div``.

.. literalinclude:: ../../../avl_riscv_coverage/coverage_packages/isa/_instructions.py
    :language: python

Provided Coverage
-----------------

The following packages are provided, and are loaded unless --no-default-packages is given.

The ISA coverage is described in :doc:`../coverage/isa_plan`. Its packages are in ``coverage_packages/isa``, one file for each chapter of the specification.

The CSR coverage - how each CSR was accessed, the values of its fields, and the traps taken to each level - is described in
:doc:`../coverage/csr_plan`. Its packages are in ``coverage_packages/csr``, one file for each privilege level.

The memory coverage - every fetch, load and store as physical memory protection decided it and as its address was translated -
is described in :doc:`../coverage/memory_plan`. Its packages are in ``coverage_packages/memory``.

The discontinuity coverage - every transfer of control, one after another, and the traps as transfers - is described in
:doc:`../coverage/discontinuities_plan`. Its packages are in ``coverage_packages/discontinuities``.

The hazard coverage - an instruction which uses a register, memory or a CSR the instruction before it used - is described in
:doc:`../coverage/hazards_plan`. Its packages are in ``coverage_packages/hazards``.

The toggle coverage - every bit of every register an instruction reads or writes, clear and set, by type of instruction - is
described in :doc:`../coverage/toggles_plan`. Its package is in ``coverage_packages/toggles``.

Coverage of Sequences
---------------------

A trace element knows the element executed before it (``prev``) and after it (``next``), so a package can cover a sequence of
instructions. Coverage of a sequence is usually of types of instruction, not of every instruction:

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Function
     - Returns
   * - :any:`instruction_type`
     - The type of an encoding: computational, load, branch, float_divide ... (:any:`INSTRUCTION_TYPES`)
   * - :any:`register_operands`
     - The registers an encoding reads and writes, by the usual name of the operand (rs1, rs2, rd), those it implies included
   * - :any:`registers_used`
     - The registers an instruction reads and writes, as (register file, register number)
   * - :any:`memory_used`
     - The memory an instruction read and wrote, as (address, size)
   * - :any:`access_size`
     - The size of the memory access of a load, store or atomic instruction
   * - :any:`discontinuity`
     - What an instruction is the first instruction after: a taken branch, a jump, a trap or a trap return
   * - :any:`transfer`
     - The same, more finely (:any:`TRANSFERS`): the kind of a jump (call, return, co-routine swap ...), an exception or
       an interrupt. :any:`transfer_class` is its class, without the kinds of jump
   * - :any:`flow`
     - How control left an instruction which completed: sequential, or the transfer it made
   * - :any:`transfer_made`
     - The transfer an encoding makes, when it makes one
   * - :any:`branch_taken`
     - Whether a conditional branch was taken
   * - :any:`successor`
     - The address of the instruction which follows an instruction in execution, from its operands: where an interrupt
       taken after it interrupted the program
   * - :any:`not_executed`
     - The instruction which would have been executed after an instruction, and was not

Coverage of Memory Accesses
---------------------------

A trace element holds every access to memory it made (``accesses``), each an :any:`Access`: what the access was for, the privilege
it was made with, how its address was translated (:any:`Walk` - the page table entries read, the leaf, the reason for a page
fault) and how physical memory protection decided it (:any:`Pmp` - the entry which matched, its region and permissions). They are
worked out from the CSRs and the contents of memory, as :doc:`../coverage/memory_plan` describes.

.. code-block:: python

    from avl_riscv_coverage import COVERPACKAGES, AccessCoverPackage

    class Superpages(AccessCoverPackage):
        """Stores to a superpage which were not allowed"""

        def __init__(self):
            super().__init__("Superpages")
            self.group("Custom/superpage_store", {"result": ["stored", "page_fault", "access_fault"]})

        def sample(self, trace):
            for access in trace.accesses:
                # known : the model and the trace agree on what the access did
                if access.known and access.kind == "store" and access.walk is not None and access.walk.leaf and access.walk.level > 0:
                    self.hit("Custom/superpage_store", result=access.fault or "stored")

    COVERPACKAGES.append(Superpages())

:any:`AccessCoverPackage` adds a covergroup from the bins of each coverpoint (``group``), and samples it by naming the bin
each coverpoint hits (``hit``). It is a :any:`NamedCoverPackage`, which any coverage whose bins have names can be written
with: the discontinuity coverage is.

Coverage of CSRs
----------------

Coverage of a CSR is not written as a package. The CSR is defined - its name, its address, the section of the specification
and its fields - and :any:`add_csr_coverage` makes the covergroups of a list of them, named ``CSR/<group>/<csr>``
(:any:`CsrCoverPackage`):

.. code-block:: python

    from avl_riscv_coverage import Csr, add_csr_coverage, bit, csr_plan, enum, number

    CSRS = [
        Csr("mycontrol", 0x7c0, "Control of the accelerator.", "Accelerator specification, *Control*", [
            bit("EN", 0, "The accelerator is enabled."),
            enum("MODE", 2, 1, {0: "idle", 1: "encrypt", 2: "decrypt"}, "What it does.", other="reserved"),
            number("LENGTH", 31, 16, "The length of the block."),
        ]),
        Csr("mykey", {0x7c8 + i: f"mykey{i}" for i in range(4)}, "The key, in four registers.", "Accelerator specification, *Key*",
            requires="ZKNE", any_value=True),
    ]

    __doc__ += csr_plan("Custom", CSRS)
    add_csr_coverage("Custom", CSRS)

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Function
     - Makes
   * - :any:`_csrs.Csr`
     - A CSR: a covergroup, with the coverpoints every CSR has (access, mode, write). An address for each of several CSRs
       which are the same but for a number makes one covergroup of them, with a register coverpoint. ``requires`` is the
       extension the processor must have, ``view`` the CSR it is a view of, ``any_value`` says it holds whatever is written,
       ``denied`` names a reason an access is illegal beyond privilege and a write of a read-only CSR, and ``entries`` makes a
       covergroup of the fields for each entry of 8 bits
   * - :any:`_csrs.bit`
     - A field of one bit: bins 0 and 1
   * - :any:`_csrs.enum`
     - A field with a name for each value: a bin for each, and one for the values with no name if ``other`` is given
   * - :any:`_csrs.number`
     - A field which holds a number or an address: bins zero and non_zero, or with ``ones`` zero, all_ones and other
   * - :any:`_csrs.cause`
     - The cause of a trap: a bin for each exception and interrupt, hit as the trap is taken to the level of the CSR
   * - :any:`_csrs.vector`
     - How each trap taken to the level of a trap vector CSR was vectored: direct or vectored, exception or interrupt
   * - :any:`Field`
     - Any other field: the names of its bins, and a function of the value of the CSR which returns the bin hit
   * - :any:`csr_plan`
     - The documentation of the CSRs, in the form the packages are documented in, to add to that of the file

The privilege level which can access a CSR, and whether it is read-only, are taken from its address. A field can require an
extension, as can a value of an :any:`enum`: ``"S"``, any of ``("F", "S")``, both of ``"RV32+ZICNTR"``, or a processor without
one, ``"!C"``.

Coverage of Instructions
------------------------

Most coverage is of one instruction at a time. :any:`_coverage.InstructionCoverPackage` creates a covergroup for each of a list of instructions
which the ISA has, and calls ``build`` to add its coverpoints. It provides the coverpoints which are asked of many instructions, each
taking a function of the trace element being sampled:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Method
     - Coverpoint
   * - point
     - A bin for each of a list of names. The function returns the name of the bin hit, or None for none
   * - value
     - The class of an integer value (:any:`_coverage.value_class`), signed or unsigned
   * - flags
     - A bin for each bit of a value, any number of which can be hit
   * - registers
     - Which of two or three register operands are the same register
   * - alignment
     - The alignment of the address of a load or store
   * - exception
     - none, or the exception the instruction raised

A function returns None when what it needs is not in the trace (there is no commit log, or the instruction trapped), and no bin is hit.

.. literalinclude:: ../../../avl_riscv_coverage/coverage_packages/isa/_m.py
    :language: python

Operands
--------

The bins of an operand are added by :any:`_coverage.add_operand_bins`, which can be used in any package:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Operand
     - Bins
   * - Register
     - A bin for each register the operand can select, named after the register (zero, ra ... / ft0 ... / v0 ...)
   * - Immediate with up to 64 legal values
     - A bin for each value (shift amounts, rounding modes, most compressed immediates)
   * - Signed immediate
     - min, negative, zero, positive, max
   * - Unsigned immediate
     - min, mid, max
   * - CSR address
     - Read / write and read only, for each privilege level of the address

Only values the specification defines have a bin, and fields the specification reserves (rd and rs1 of fence) have no coverpoint.

.. literalinclude:: ../../../avl_riscv_coverage/coverage_packages/isa/_operands.py
    :language: python

Adding Coverage
---------------

The user can add --packages to the command line to add directories to the list of included coverage packages

.. code-block:: bash

    avl_riscv_coverage --packages dir1 dir2

All python files in the provided directories will be included, searched for recursively.

Covergroups are reported in the order they are created, which is the order the files are loaded in: alphabetical, unless the directory
holds an ``order.txt`` naming files or directories one to a line, which are then loaded first in that order.

Every package must be documented so that its documentation is both the plan of its coverage and the reference to it: the sections of the
specification it covers, what it requires, and for every coverpoint its bins and why they are there. See any file of ``coverage_packages/isa``.

Describing Coverage
-------------------

The report describes every level, covergroup and coverpoint (:doc:`../overview/report`). The descriptions are read from the
documentation of the package - the docstring of its file - when it is written in the form of the provided packages:

.. code-block:: rst

    Coverage
    --------

    ``pipeline/forwarding/<mnemonic>``
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    What the covergroup is for, in a paragraph.

    :Section: The section of the specification

    .. list-table::

       * - Coverpoint
         - Applies to
         - Bins
         - Purpose
       * - distance
         - All
         - 1, 2, 3
         - The number of instructions between the write of a register and its read

The paragraph describes each covergroup the heading names and the level above it, and the Purpose of a row its coverpoint.
``<...>`` in a name stands for any one level, and a heading can name several covergroups separated by commas.

A description can also be given directly, which takes precedence:

.. code-block:: python

    from avl_riscv_coverage import describe

    describe("pipeline", "Coverage of the pipeline : what one instruction does to the next.")
    describe("pipeline/forwarding/add", "The number of instructions between the write and the read.", coverpoint="distance")

Coverage with no description is reported without one.
