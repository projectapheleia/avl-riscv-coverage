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
      <extension>                       I, M, A, F, D, C, Zicsr ... Machine, S, H
        instructions                    which instructions have been executed, and in which modes
        operands / <mnemonic>           the encoding of each instruction : its registers and immediates
        same_registers / <mnemonic>     which register two operands both named, on each register
        <section> / <mnemonic>          what each instruction does, by section of the specification

    ISA/M/division/div          covergroup
        case                        coverpoint
            normal, divide_by_zero, overflow    bins

``instructions`` and ``operands`` exist for every extension of the processor. ``same_registers`` exists for an instruction
whose section covers its operands naming the same register (the coverpoint ``registers`` : rd_rs1, rs1_rs2, all_same ...),
and has a coverpoint, ``register``, of that case on each register : ``rd_rs1_a0``, ``rs1_rs2_sp``, ``all_same_t6``. Its
bins are the registers every operand of the case can name - eight for a compressed operand, the even ones for vmv2r.v - so
a register which is wired differently, or forwarded differently to itself, is seen to work. It is a level of its own as it
is coverage of the encoding, as ``operands`` is, and as a directed test of a section need not close it. The sections are
those of the chapter of the specification, for the extensions which have a file below:

.. code-block:: text

    I             computational, control_transfer, load_store, memory_ordering, environment
    M             multiplication, division
    A             load_reserved_store_conditional, atomic_memory_operation
    Zabha, Zacas  atomic_memory_operation; compare_and_swap
    Zalasr        load_acquire_store_release
    Zawrs         wait_on_reservation_set
    F, D, Q, Zfh, load_store, computational, conversion_move, compare, classify
    Zfhmin        (Zfinx, Zdinx, Zhinx, Zhinxmin : the same, on the integer registers)
    Zfa           load_immediate, minimum_maximum, round_to_integer, modular_convert, move, comparison
    Zfbfmin       conversion
    C             alignment; encoding, load_store, control_transfer, computational, breakpoint
    Zcb           load_store, computational
    Zcmp, Zcmt    push_pop, move; table_jump
    Zba           address_generation
    Zbb, Zbkb     logical_with_negate, count, minimum_maximum, extension, rotation, or_combine, byte_reverse;
                  pack, bit_reverse, interleave
    Zbc, Zbkc     carry_less_multiplication
    Zbs           single_bit
    Zbkx          crossbar_permutation
    Zkn, Zks      aes (Zkne, Zknd), sha2 (Zknh); sm4 (Zksed), sm3 (Zksh)
    V             configuration, load_store, segment_load_store, integer_arithmetic, fixed_point,
                  floating_point, reduction, mask, permutation
    Zvfbfmin,     conversion; multiply_add
    Zvfbfwma
    Zvbb, Zvbc    logical, reverse, count, rotate, widening_shift; carry_less_multiply
    Zvkg, Zvkned, ghash, aes, sha2, sm4, sm3
    Zvknh, Zvksed,
    Zvksh
    Zicsr         csr_instructions
    Zicond        conditional_zero
    Zicbom,       cache_block_management; cache_block_zero
    Zicboz
    H             hypervisor_load_store, hypervisor_fence, trap_return, wait_for_interrupt,
                  memory_management_fence, environment_call; exceptions
    Machine, S    trap_return, wait_for_interrupt, memory_management_fence; exceptions; illegal
    Svinval       memory_management_fence
    Zifencei      instruction_fetch_fence

The unprivileged extensions come first, in the order of the ISA string, and the privileged levels last. ``Machine`` holds
the instructions riscv-opcodes files under ``system`` (mret, wfi), the exceptions, and why an instruction was illegal.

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
   isa/za
   isa/f_d
   isa/zfa
   isa/bf16
   isa/c
   isa/zc
   isa/b
   isa/zk
   isa/v
   isa/zvb
   isa/zvk
   isa/zicsr
   isa/zicond
   isa/zicbo
   isa/privileged
   isa/h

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
   * - :doc:`_zfa.py <isa/zfa>`
     - ISA/Zfa
     - *"Zfa" Extension for Additional Floating-Point Instructions*
   * - :doc:`_c.py <isa/c>`
     - ISA/C
     - *"C" Extension for Compressed Instructions* (Zca, Zcf, Zcd)
   * - :doc:`_zc.py <isa/zc>`
     - ISA/Zcb, ISA/Zcmp, ISA/Zcmt
     - *"Zc\*" Extensions for Code Size Reduction*
   * - :doc:`_b.py <isa/b>`
     - ISA/Zba, ISA/Zbb, ISA/Zbc, ISA/Zbkc, ISA/Zbs
     - *"B" Extension for Bit Manipulation*. The instructions Zbkb and Zbkc share with it are covered the same,
       beneath ``ISA/Zbkb`` and ``ISA/Zbkc``, on a processor which has only those
   * - :doc:`_zk.py <isa/zk>`
     - ISA/Zbkb, ISA/Zbkx, ISA/Zkne, ISA/Zknd, ISA/Zknh, ISA/Zksed, ISA/Zksh
     - *Scalar Cryptography Extensions*
   * - :doc:`_v.py <isa/v>`
     - ISA/V
     - *"V" Extension for Vector Operations*
   * - :doc:`_zicsr.py <isa/zicsr>`
     - ISA/Zicsr
     - *"Zicsr" Extension for Control and Status Register (CSR) Instructions*; *CSR Address Mapping Conventions*
   * - :doc:`_zicond.py <isa/zicond>`
     - ISA/Zicond
     - *"Zicond" Extension for Integer Conditional Operations*
   * - :doc:`_zicbo.py <isa/zicbo>`
     - ISA/Zicbom, ISA/Zicboz
     - *"CMO" Extensions for Base Cache Management Operation ISA*
   * - :doc:`_privileged.py <isa/privileged>`
     - ISA/Machine, ISA/S
     - *Machine-Level ISA*: privileged instructions, exception causes, illegal instructions; *Supervisor-Level ISA*: sfence.vma
   * - :doc:`_h.py <isa/h>`
     - ISA/H
     - *"H" Extension for Hypervisor Support*: the hypervisor instructions, and the privileged instructions and
       exceptions with virtualisation

Common Coverpoints
------------------

The same questions are asked of many instructions, and are always answered with the same bins.

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Coverpoint
     - Bins
   * - Signed value
     - min, min_plus_one, negative, minus_one, zero, one, positive, max_minus_one, max - at the width of the operation
   * - Unsigned value
     - zero, one, other, max_minus_one, max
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

Illegal Instructions
--------------------

An instruction which raises an illegal instruction exception is covered in three places:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Covergroup
     - Covers
   * - ``ISA/Machine/illegal``
     - Why it was illegal, for each mode it was executed in: the encodings of all zeros and all ones, an encoding which
       is not an instruction, a reserved encoding of one, a CSR refused for its privilege, as read-only, as not present
       or by the state of the processor, a privileged instruction, and the floating point or vector state. And the trap
       value it left: the encoding or zero (:doc:`isa/privileged`)
   * - ``ISA/Machine/exceptions``
     - That an illegal instruction was raised in each mode
   * - ``ISA/<extension>/<section>/<mnemonic>``
     - The ``exception`` coverpoint of an instruction which can be illegal: the floating point instructions (the state
       off, a rounding mode which is reserved or not valid), the vector, privileged, CSR, cache block and hypervisor
       instructions, and the reserved encodings of C, Zcmp and Zk

The first is of every illegal instruction, whatever it is: an encoding which is not an instruction has no covergroup of
its own. The reason is told from the instruction and its mode, not from the state of the processor, and is the first
which is true of it.

An illegal instruction need not be code in the elf file. One written as data (``.word``, as all ones must be) is traced
from the encoding the log gives (:doc:`../overview/elf`). The illegal example is the directed test.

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
  that is the state of a CSR. ``ISA/Machine/illegal`` gives the kind of reason (a privileged instruction, the floating
  point state), not the field which made it so.
- **Illegal instructions from the RVFI.** The RVFI of a core does not give the cause of a trap, so no illegal
  instruction is covered from one.
- **Impossible bins.** Coverage is not reduced to what an implementation supports. A processor which handles
  misaligned accesses never raises address misaligned, one without PMP may never raise an access fault. Such bins
  are left for the user to waive.

Not Yet Covered
---------------

These have instruction and operand coverage (``ISA/<extension>/instructions``, ``ISA/<extension>/operands``) but no coverage of what they do.
The plan is to add a file for each in the same form.

- The vector cryptography extensions
- "Q", Zfinx
- Zcmop, Zimop
- Zicbop, Zawrs, Zacas, Zabha, Zicfilp, Zicfiss
- Svinval (hinval.vvma, hinval.gvma, sinval.vma)
- Privileged: address translation (Sv39 ...), whether PMP allowed an access, the hypervisor extension, Svinval. The
  CSRs and their fields, and the exceptions and interrupts taken to each level, are the CSR coverage (:doc:`csr_plan`)
