Coverage Closure
================

A test never covers everything. ``avl-riscv-coverage-generate`` reads the coverage of the tests which have been run, and
writes the test which completes it: an assembly file with a snippet for each bin which was not hit.

.. code-block:: bash

    # The coverage of a test, or of a regression
    avl-riscv-coverage --elf test.elf --trace test.log --output output/test

    # A snippet for each bin it missed
    avl-riscv-coverage-generate output/test/coverage.json --output closure.S --missing missing.txt

    # Run closure.S as another test, then report the two merged
    avl-riscv-coverage-report output/test/coverage.json output/closure/coverage.json --output html

.. code-block:: text

    usage: avl-riscv-coverage-generate [-h] [--output OUTPUT] [--scope [SCOPE ...]] [--generators [GENERATORS ...]] [--entry ENTRY]
                                       [--missing MISSING] [--no-default-generators] [--clint CLINT] [--ref REF] [--verbose]
                                       coverage [coverage ...]

    positional arguments:
      coverage              coverage.json files, or directories of them. They are merged

    options:
      --output OUTPUT       Assembly file to write (default: closure.S)
      --scope [SCOPE ...]   Levels of the hierarchy to close (e.g. ISA/M ISA/I/operands). Default: all
      --generators [GENERATORS ...]
                            List of directories of python files containing generators, in addition to those provided
      --entry ENTRY         Name of the function the test is (default: main)
      --missing MISSING     File to write the bins which have no snippet to, each with the reason
      --no-default-generators
                            Do not load the generators provided with the tool
      --clint CLINT         Address of the core local interruptor, whose timer ends a wfi (default: 0x2000000)
      --ref REF             Pointer to instr_dict.json
      --verbose             List the bins which have no snippet

The report is all it needs. The ISA is found from it: the extensions are its levels (``ISA/M``, ``ISA/Zba``), the base is RV64
if it has an instruction only RV64 has, and the privilege modes are those it has a coverpoint for. Several reports are merged,
so the test is for what a whole regression missed.

Snippets
--------

There is one snippet for each missing bin, and no attempt to share them. A snippet is the least which hits its bin, so it can
be read, moved to a directed test or deleted on its own. It starts with the bin it is for:

.. code-block:: text

    # ISA/I/operands/add : rd : t3
        .insn   4, 0x00b50e33             # add rd=t3 rs1=a0 rs2=a1

    # ISA/M/division/div : case : overflow
        li      a1, -9223372036854775808
        li      a2, -1
        .insn   4, 0x02c5c533             # div rd=a0 rs1=a1 rs2=a2

    # ISA/I/load_store/lw : exception : address_misaligned
        la      a1, gen_data + 4097
        .insn   4, 0x0005a503             # lw rd=a0 rs1=a1 imm12=0

The instruction a snippet is for is written as its encoding (``.insn``), so it is exactly what was asked for - a HINT or a
reserved encoding included, which an assembler does not write - and it needs nothing of the assembler but the base. What it
decodes to is in the comment. The instructions which set it up are ordinary assembly.

A snippet relies on nothing before it and leaves nothing for what follows. :any:`Generator.execute` makes an instruction safe
to execute, whatever its operands:

.. list-table::
   :header-rows: 1
   :widths: 26 74

   * - Instruction
     - What is put in place
   * - Load, store, atomic
     - The base register is given an address in the data of the test, less the offset of the instruction. Asked for an
       exception, it is given an address which is misaligned, has no memory, or - with address translation turned on for the
       instruction - has no page
   * - Conditional branch
     - Its registers are loaded with values for which it is not taken. If it must be taken, it is to the instruction after it
   * - Jump
     - It lands on the instruction after it, whatever its offset: padding is placed between the two (1MiB, for the largest
       offset of jal) or, for a jump backwards, the instruction which follows is placed before it. A jump to itself is ended by
       the timer
   * - mret, sret
     - The exception pc is the instruction after, and the previous privilege the mode asked for
   * - wfi
     - The timer is set to interrupt
   * - CSR instruction
     - A CSR nothing depends on: mtval in machine mode, fflags below it
   * - Anything else
     - Executed as it is

The Test
--------

The file defines one function (``main``, or ``--entry``) and its trap handler. It is called in machine mode, keeps the
registers a function must and returns 0, so it is linked with the startup code of any other test - the examples use the same
``crt0.S`` for it as for every other program. It is compiled for the architecture of the tests it was generated from.

- An instruction which traps is stepped over by the handler. An instruction the processor does not have, or which is not legal
  in the mode, does not stop the test: it is how the illegal instruction bins are hit.
- Each snippet is run in the mode its bin needs: those of machine mode first, then supervisor and user mode. The mode is
  changed with an environment call. One region of physical memory protection gives the modes below machine mode all of memory.
- Every integer register is an operand of some snippet, the stack pointer included. The registers a function must keep are
  saved on entry and restored before it returns.
- The timer of the core local interruptor is used to end a wfi (``--clint`` if it is not where spike has it).

What Has a Snippet
------------------

The ISA coverage (:doc:`../coverage/isa_plan`) has a generator for every covergroup. Their files are in
``coverage_generators/isa``, one for each file of ``coverage_packages/isa``.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Coverage
     - Snippets
   * - ``ISA/<extension>/instructions``
     - Each instruction, in each mode
   * - ``ISA/<extension>/operands``
     - Each register and each value of each operand
   * - I, M, C
     - Registers which are the same, classes of source value, results, overflow and carry, shift amounts, the cases of
       division, idioms, branches taken in each direction, link registers, alignment, loads and stores of each value, the
       exceptions, HINTs and reserved encodings
   * - A
     - Orderings, store conditional which succeeds and fails, the value in memory and its comparison
   * - F, D
     - Rounding modes, static and dynamic, the class of each source, each class of result, each flag, the special cases of
       minimum and maximum, comparison and classification
   * - Zicsr, privileged
     - The access a CSR instruction makes, the privilege of the CSR from each mode, trap returns to each mode, wfi,
       sfence.vma, each exception in each mode
   * - ``Hazards/{integer, floating_point}``
     - Two instructions with nothing between them which share a register, one instruction standing for each type: read after
       write, write after write and write after read for each operand, each register, and across each discontinuity - a
       taken branch, a jump, a trap and a trap return - with an instruction which was, and one which was not, executed
   * - ``Hazards/memory``
     - A load after a store, a store after a store and a store after a load of the same memory, for each type of
       instruction, each overlap and across each discontinuity
   * - ``Hazards/csr``
     - A CSR written and read, used as the rounding mode or returned from by the instruction after; the flags a floating
       point instruction raised, read by the instruction after

The result and the flags of an instruction are those of operands chosen for what the operation is. For the integer
instructions they are found by trying the values at the edges of the ranges against :any:`compute`; for floating point they
are known (a value added to zero is that value, one divided by three is inexact).

What Has None
-------------

A bin without a snippet is left out of the test, counted in the summary and - with ``--missing`` or ``--verbose`` - listed
with the reason:

.. code-block:: text

    ISA/I/computational/slt : result : minus_one : no operands were found for the bin
    ISA/F/computational/fadd.s : flags : UF : no operands of fadd raise UF
    CSR/Machine/mstatus : MPP : S : no generator for the covergroup

- **It cannot be hit.** No operands give the result: a comparison is never -1, an addition never underflows, no square root is
  negative. These are bins to exclude from the coverage, not to write a test for.
- **There is no generator for the covergroup.** See the limits below. Write one, as the next section shows.

After the generated test has been run, generating again from the merged coverage gives a test with no snippets for the ISA
coverage: what is left is what has none.

Limits
------

The test is the best that can be written from a report alone. It is not a promise of 100%:

- **The CSR coverage** (``CSR/...``) **and the memory protection and translation coverage** (``Memory/...``) **have no
  generators.** Their bins need the state of the processor changed - delegation, PMP entries which may be locked, page tables
  of each scheme, interrupts - in ways the test could not undo for the snippets which follow. They are hit only by what the
  other snippets happen to do, and are left to directed tests (the csr and memory examples).
- **Coverage added with** ``--packages`` has none either, until one is written.
- **The sections of the extensions beyond I, M, A, F, D, C and Zicsr have no generators**: bit manipulation, scalar
  cryptography, half precision (Zfh, Zfhmin), Zfa, Zcb, Zcmp, Zcmt, Zicond, the cache block operations, the vector and
  the hypervisor extensions. What their instructions do is left to the directed examples. Their ``instructions`` and
  ``operands`` are generated as for any extension, but for the instructions the test cannot make safe to execute - the
  vector instructions, Zcmp, Zcmt and the cache block operations - which are reported with the reason.
- **A snippet may not hit its bin on every processor.** The overlap ``partial`` of the memory hazards, and the misaligned
  accesses of the ISA coverage, depend on whether a misaligned access is supported or raises an exception. A field which is
  read-only, or an exception the processor never raises, is not hit by asking for it.
- **Bins which cannot be hit** are part of the total, so the coverage of a level stays below 100% until they are excluded.
- **Platform.** The test expects memory at 0x80000000 and none at 0x40000000, a core local interruptor (``--clint``) for the
  snippets which need a timer, and the machine mode CSRs to be writable: those of spike.

Generators
----------

A generator is to ``avl-riscv-coverage-generate`` what a coverage package is to ``avl-riscv-coverage``: a python file, in a
directory given on the command line (``--generators``). It registers a function for the covergroups a regular expression
matches. The function is given the :any:`Generator` and the :any:`Target` - covergroup, coverpoint and bin - and returns the
:any:`Snippet`, or None for a bin it has no snippet for. It can raise :any:`NoSnippet` to say why there is none. A user's
generators are tried before those provided.

.. literalinclude:: ../../../examples/closure_custom/generators/_branch.py
    :language: python

A snippet can also be written as it is, where the coverage is of more than one instruction:

.. literalinclude:: ../../../examples/closure_custom/generators/_dependency.py
    :language: python

.. list-table::
   :header-rows: 1
   :widths: 26 74

   * - Function
     - Returns
   * - :any:`Generator.execute`
     - The snippet which executes an instruction: with operands, values in its registers, a value in memory, an address, a
       mode
   * - :any:`Generator.find`
     - The snippet of an integer instruction whose operands and result meet a condition
   * - :any:`Generator.registers`
     - The operands which make registers the same, for a bin of the registers coverpoint of :any:`InstructionCoverPackage`
   * - :any:`Generator.memory_exception`
     - The snippet of a load, store or atomic instruction which raises an exception
   * - :any:`Generator.enter`
     - The assembly which changes privilege mode
   * - :any:`operand_value`
     - A value of an operand in a bin of :any:`add_operand_bins`
   * - :any:`class_value`, :any:`float_bits`
     - A value of a class of :any:`value_class` and :any:`fp_class`
   * - :any:`compute`
     - The result of an integer computational, multiply or divide instruction
   * - :any:`encode`, :any:`encoding_of`
     - The encoding of an instruction, checked to be that instruction or not

From python:

.. code-block:: python

    from avl_riscv_coverage import Generator, flen, modes, xlen
    from avl_riscv_coverage._generate import generate, infer_isa, load_generators, read_bins, write_test

    bins = read_bins(["output/test/coverage.json"])
    infer_isa(bins, "instr_dict.json")
    load_generators(["avl_riscv_coverage/coverage_generators"])

    snippets, without = generate(bins, Generator(xlen(), flen(), modes()), scope=["ISA/M"])
    write_test("closure.S", snippets, modes(), "main", "ISA/M")
