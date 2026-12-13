ISA Coverage Plan
=================

This is the plan for the ISA coverage provided with the tool (``avl_riscv_coverage/coverage_packages/isa``), and the
reference to it: what is covered, which part of the specification each covergroup comes from, what every coverpoint and
bin means, and what is not covered yet.

Scope
-----

The coverage is of the **architecture**, one instruction at a time:

- every instruction, and every value of its operands
- for each instruction, the cases its section of the specification singles out: the special values, the rows of
  its tables, the encodings it reserves or makes a hint, and the exceptions it can raise
- the privilege **mode** each of these happened in, where the specification makes the mode matter

It is not coverage of an implementation. Nothing here depends on the sequence of instructions (branch prediction,
interrupts arriving at a particular instruction). The only use made of the next instruction is to tell where a branch
or a trap return went. An instruction which depends on the one before it is the hazard coverage, which has its own
plan (:doc:`hazards_plan`). The CSR instructions are covered here; the CSRs they access, and their fields, are the CSR
coverage (:doc:`csr_plan`).

The plan follows these versions of the specification, section titles being those of the
`RISC-V ISA manual <https://github.com/riscv/riscv-isa-manual>`_:

- *The RISC-V Instruction Set Manual, Volume I: Unprivileged Architecture*
  (`20260120 <https://docs.riscv.org/reference/isa/v20260120/unpriv/unpriv-index.html>`_)
- *The RISC-V Instruction Set Manual, Volume II: Privileged Architecture*
- `riscv-opcodes <https://github.com/riscv/riscv-opcodes>`_ for the encodings (:doc:`../overview/isa`)

Structure
---------

The coverage is a hierarchy, and the name of a covergroup is its place in it - levels separated by ``/``, as a mnemonic
can contain a dot. Beneath ``ISA`` there is a level for each extension, and every extension has the same structure:

.. code-block:: text

    ISA
      <extension>                       I, M, A, F, D, C, Zicsr ... Machine, S
        instructions                    which instructions have been executed, and in which modes
        operands / <mnemonic>           the encoding of each instruction : its registers and immediates
        <section> / <mnemonic>          what each instruction does, by section of the specification

    ISA/M/division/div          covergroup
        case                        coverpoint
            normal, divide_by_zero, overflow    bins

``instructions`` and ``operands`` exist for every extension of the processor. The sections are those of the chapter of the
specification, for the extensions which have a file below:

.. code-block:: text

    I             computational, control_transfer, load_store, memory_ordering, environment
    M             multiplication, division
    A             load_reserved_store_conditional, atomic_memory_operation
    F, D          load_store, computational, conversion_move, compare, classify
    C             alignment; encoding, load_store, control_transfer, computational, breakpoint
    Zicsr         csr_instructions
    Machine, S    trap_return, wait_for_interrupt, memory_management_fence; exceptions

The unprivileged extensions come first, in the order of the ISA string, and the privileged levels last. ``Machine`` holds
the instructions riscv-opcodes files under ``system`` (mret, wfi) and the exceptions.

The report (:doc:`../overview/report`) shows this tree, with the coverage of every level: ``ISA/M`` is the coverage of
multiplication and division, ``ISA`` that of everything. Every level, covergroup and coverpoint is described in the
report, in the words of the pages below.

There is one python file for each chapter of the specification, and in it one coverage package for each section. Two
more files give every extension its ``instructions`` and ``operands``.

Each file is documented with the sections it covers and, for every coverpoint, its bins and why they are there. That
documentation is the plan and the reference - the pages below are generated from it, so they are always what the
code does:

.. toctree::
   :maxdepth: 1

   isa/instructions
   isa/operands
   isa/rv_i
   isa/m
   isa/a
   isa/f_d
   isa/c
   isa/zicsr
   isa/privileged

Only what the processor has is covered. The base and extensions come from the elf file and ``--extensions``
(:doc:`../overview/elf`): an RV32 processor has no ``addw``, one without M has no ``ISA/M``, and the
coverpoints for modes have a bin for S or U only if ``--extensions S`` or ``U`` is given.

.. list-table::
   :header-rows: 1
   :widths: 18 22 60

   * - File
     - Level
     - Specification
   * - :doc:`_instructions.py <isa/instructions>`
     - ISA/<extension>/instructions
     - Every instruction of the ISA; every instruction which can be executed in each mode
   * - :doc:`_operands.py <isa/operands>`
     - ISA/<extension>/operands
     - The encoding of every instruction: each of its operands
   * - :doc:`_rv_i.py <isa/rv_i>`
     - ISA/I
     - *RV32I Base Integer Instruction Set*, *RV64I Base Integer Instruction Set*
   * - :doc:`_m.py <isa/m>`
     - ISA/M
     - *"M" Extension for Integer Multiplication and Division*
   * - :doc:`_a.py <isa/a>`
     - ISA/A
     - *"A" Extension for Atomic Instructions* (Zalrsc, Zaamo)
   * - :doc:`_f_d.py <isa/f_d>`
     - ISA/F, ISA/D
     - *"F" Extension for Single-Precision Floating-Point*, *"D" Extension for Double-Precision Floating-Point*
   * - :doc:`_c.py <isa/c>`
     - ISA/C
     - *"C" Extension for Compressed Instructions* (Zca, Zcf, Zcd)
   * - :doc:`_zicsr.py <isa/zicsr>`
     - ISA/Zicsr
     - *"Zicsr" Extension for Control and Status Register (CSR) Instructions*; *CSR Address Mapping Conventions*
   * - :doc:`_privileged.py <isa/privileged>`
     - ISA/Machine, ISA/S
     - *Machine-Level ISA*: privileged instructions, exception causes; *Supervisor-Level ISA*: sfence.vma

Common Coverpoints
------------------

The same questions are asked of many instructions, and are always answered with the same bins.

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Coverpoint
     - Bins
   * - Signed value
     - min, negative, minus_one, zero, one, positive, max - at the width of the operation
   * - Unsigned value
     - zero, one, other, max
   * - Floating point value
     - The ten classes of the classify instruction (negative_infinity ... quiet_nan). A single-precision source in a
       wider register can also be not_nan_boxed
   * - registers
     - Which register operands are the same register: same / different, or for three operands all_different,
       each pair, all_same
   * - comparison
     - less, equal, greater - signed or unsigned as the instruction compares
   * - alignment
     - The address of a memory access is aligned, or each offset from a multiple of the size of the access
   * - exception
     - none, and each exception the instruction can raise
   * - mode
     - M, and S and U where the processor has them

What the Trace Must Hold
------------------------

``spike -l`` logs the address and encoding of each instruction. That is enough for the instructions, the operands and
whatever follows from the encoding alone (registers, hints, directions, orderings, alignment of instructions).

Everything else - values, flags, memory addresses, exceptions and modes - needs to know what the instruction did,
which is logged by ``spike -l --log-commits`` (:doc:`../overview/trace`). Without it those bins are simply not hit.

Limits
------

- **Floating point flags.** The log shows fflags after an instruction, so only a flag which was clear before can be
  seen to be raised. A test covering flags must clear fflags first.
- **Fetch exceptions.** An instruction address misaligned, access fault or page fault has no instruction, and is not
  covered.
- **Mode of an instruction which traps.** A trap has no commit line. The mode is that of the instruction before, or
  after a trap return the mode held in mstatus, which is followed from the log. It is unknown, and the instruction is
  left out of the mode coverage, if an instruction traps immediately after an interrupt was taken.
- **Reasons for an exception.** That mret was illegal in U is covered; that it was illegal *because of* TSR is not, as
  that is the state of a CSR.
- **Impossible bins.** Coverage is not reduced to what an implementation supports. A processor which handles
  misaligned accesses never raises address misaligned, one without PMP may never raise an access fault. Such bins
  are left for the user to waive.

Not Yet Covered
---------------

These have instruction and operand coverage (``ISA/<extension>/instructions``, ``ISA/<extension>/operands``) but no coverage of what they do.
The plan is to add a file for each in the same form.

- "B" (Zba, Zbb, Zbs), Zbc, Zbkb, Zbkc, Zbkx and the scalar cryptography extensions
- "V" and the vector cryptography extensions
- Zfh, Zfa, "Q", Zfinx
- Zcb, Zcmp, Zcmt, Zcmop, Zimop
- Zicond, Zicbom / Zicbop / Zicboz, Zawrs, Zacas, Zabha, Zicfilp, Zicfiss
- Privileged: address translation (Sv39 ...), whether PMP allowed an access, the hypervisor extension, Svinval. The
  CSRs and their fields, and the exceptions and interrupts taken to each level, are the CSR coverage (:doc:`csr_plan`)
