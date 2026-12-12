Coverage Packages
=================

All coverage packages should be extended from :any:`_coverage.CoverPackage`.

In the constructor the user must declare the variables to be sampled and create the AVL Coverage Groups, Points and Crosses.

The user can use the global :any:`_isa.ISA` dictionary and :any:`_isa.Encoding` class to declare the bins.

Once delcared an instance of the class must be added to the :any:`_coverage.COVERPACKAGES` list. As this is called later, Extensions can be used to filter.

.. literalinclude:: ../../../avl_riscv_coverage/coverage_packages/_opcodes.py
    :language: python

Provided Coverage
-----------------

The following packages are provided, and are loaded unless --no-default-packages is given.

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Covergroup
     - Coverage
   * - opcodes
     - All instructions executed. A coverpoint for each extension, with a bin for each of its instructions.
   * - operands.<mnemonic>
     - All operands of each instruction. A covergroup for each instruction, with a coverpoint for each operand.
   * - compression
     - Compressed and not compressed instructions executed.
   * - jump
     - The distance of each type of jump.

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

.. literalinclude:: ../../../avl_riscv_coverage/coverage_packages/_operands.py
    :language: python

Adding Coverage
---------------

The user can add --packages to the command line to add directories to the list of included coverage packages

.. code-block:: bash

    avl_riscv_coverage --packages dir1 dir2

All python files in the provided directories will be included.
