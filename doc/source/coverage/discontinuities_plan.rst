Discontinuity Coverage Plan
===========================

This is the plan for the coverage of transfers of control provided with the tool
(``avl_riscv_coverage/coverage_packages/discontinuities``), and the reference to it: what is covered, what every
coverpoint and bin means, and what is not covered.

Scope
-----

A **discontinuity** is an instruction which is not the one after the instruction executed before it: the program was
sent somewhere else, by a taken branch, a jump, a trap or a trap return. The ISA coverage (:doc:`isa_plan`) covers the
instructions which do it - that a branch was taken, the registers which make a jump a call - and the CSR coverage
(:doc:`csr_plan`) the cause of each trap. The hazard coverage (:doc:`hazards_plan`) covers a value used on the far side
of one. None of them covers the transfer itself, as something which happened in the order of execution:

- **each transfer**: its kind, how far it went and in which direction, whether it left the page, the instruction it
  reached, and the instruction which was not executed because of it
- **one transfer after another**: a transfer made by the first instruction another reached, the number of instructions
  between two of them, and the outcomes of the conditional branches in the order they were executed
- **traps as transfers**: the modes a trap was taken between, a trap taken before the handler of the one before it had
  begun, what an interrupt was taken after, how an address which could not be fetched was reached, and where a trap
  return went

The specification says where each transfer goes, and no more. These are the cases in which an implementation has work to
do for that to be all that happens: throwing away what it fetched after a branch, predicting a target and a return
address, recovering when the prediction was wrong, stopping for an interrupt wherever it is. The coverage says that a
test put the implementation in each of those positions. It does not know what the implementation did about it.

Nothing here depends on a particular implementation, and nothing is predicted: the coverage has no branch predictor,
no return-address stack and no pipeline of its own. Which of the cases matter - a run of three instructions between two
branches, a return 4KiB away - is for the user to decide.

Kinds of Transfer
-----------------

A transfer is known by the first instruction after it (:any:`transfer`):

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Kind
     - Is
   * - taken_branch
     - A conditional branch which was taken
   * - jump, call
     - A jump to an address of the instruction (jal, c.j, c.jal): a call if it writes a link register, ra or t0
   * - indirect_jump, indirect_call, return, coroutine_swap
     - A jump to an address in a register (jalr, c.jr, c.jalr), told apart by which of its registers are link registers:
       the table of return-address stack prediction hints of the unprivileged specification. The jumps of Zcmt
       (cm.jt, cm.jalt) and the returns of Zcmp (cm.popret, cm.popretz) are among them
   * - exception
     - An exception of an instruction, or of the fetch of one. The instruction after it is the first of the handler
   * - interrupt
     - An interrupt
   * - trap_return
     - mret, sret, mnret, dret

Where the kind of jump does not matter - in a sequence, and at a trap - the coverage is of **classes** of transfer
(:any:`TRANSFER_CLASSES`): an indirect jump is a jump, and an indirect call and a co-routine swap are a call.

Structure
---------

.. code-block:: text

    Discontinuities
      transfers                         every kind of transfer, and the mode it led to
      transfer / <kind>                 a transfer of the kind : direction, distance, page, the instruction
                                        reached and the instruction not executed
      sequence
        consecutive                     two transfers with one instruction between them
        run                             the instructions executed from one transfer to the next
        branches                        the outcomes of the last three branches, and of two side by side
      trap
        taken                           the modes a trap was taken between; one trap straight after another
        interrupted                     what was executed before an interrupt
        fetch                           how an address which could not be fetched was reached
        return                          where a trap return went, against the trap it returned from

Each file is documented with its covergroups, their coverpoints and bins. That documentation is the plan and the
reference - the pages below are generated from it:

.. toctree::
   :maxdepth: 1

   discontinuities/transfers
   discontinuities/sequences
   discontinuities/traps

.. list-table::
   :header-rows: 1
   :widths: 20 24 56

   * - File
     - Level
     - Covers
   * - :doc:`_transfers.py <discontinuities/transfers>`
     - Discontinuities/transfers, Discontinuities/transfer
     - Each kind of transfer: that it was made, in each mode; its direction and distance, and whether it left the
       page; the type of the instruction it reached, and of the one which was not executed
   * - :doc:`_sequences.py <discontinuities/sequences>`
     - Discontinuities/sequence
     - A transfer made by the first instruction after another; the number of instructions from one transfer to the
       next; every pattern of three branch outcomes, and of two branches executed one after the other
   * - :doc:`_traps.py <discontinuities/traps>`
     - Discontinuities/trap
     - The mode a trap was taken from and to; a trap taken with no instruction since the one before; the instruction
       or transfer an interrupt followed; an instruction access fault or page fault by how its address was reached;
       a trap return to the instruction which trapped, the next, the one interrupted, or elsewhere

Only what the processor has is covered. A type of instruction with no instruction in the ISA is not a bin, a mode it
does not have is not one either, and the instruction address misaligned exception is only there without the compressed
instructions.

The Instruction Not Executed
----------------------------

Every transfer leaves an instruction which would have been executed, and was not (:any:`not_executed`):

.. code-block:: text

    beq   a0, a1, target      taken
    sd    a5, 0(s0)           not executed : the next in the program
    ...
    target:
    add   a4, a5, a2

After a branch, a jump, a trap return or an instruction which raised an exception it is the next in the program. After
an interrupt it is the instruction the interrupt was taken in place of, which is where the instruction before it was
going (:any:`successor`). An implementation has usually fetched it, and may have decoded it or begun to execute it: a
store, a CSR write or an environment call there must leave nothing behind. The coverage is of its type.

The hazard coverage looks at the same instruction for one thing only, a register it would have written
(``read_after_squashed_write``). This is every instruction, whatever it would have done.

What the Trace Must Hold
------------------------

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - Trace
     - Covers
   * - The instruction log (``spike -l``)
     - The branches, jumps and trap returns: every kind, direction, distance and page, the sequences and the branch
       outcomes. Traps as the log gives them
   * - The commit log (``spike -l --log-commits``), or QEMU with ``cpu``
     - The modes; the outcome of a branch which a trap followed, or which is to the next instruction; where an
       interrupt was taken, from the values of a jump to an address in a register
   * - The RVFI of a core
     - As the instruction log. An instruction which trapped is an exception, without its cause; no interrupt is traced,
       so ``Discontinuities/trap`` has only ``return``

A branch or a jump to an address of the instruction is only counted if the instruction executed next is at that
address. Where it is not, something was executed between the two which the trace does not have - an interrupt, in a
trace which does not give them - and nothing is counted. The hazard coverage finds its discontinuities the same way
(:any:`discontinuity`), without the kinds of jump and without the traps which no instruction raised.

Limits
------

What is not covered, so that the report is not read as saying more than it does. The limits of each part are given with
it; those of the whole are:

- **Prediction.** Nothing is predicted. That a branch was taken after not being taken twice is covered; that a
  predictor of some kind got it wrong is not, and cannot be without the implementation.
- **Each address.** The coverage is not kept for each branch or jump of the program: that every branch was both taken
  and not taken, that a jump went to more than one address, or that a return went to the address its call wrote, is
  not covered.
- **Timing.** The coverage is of the order instructions were executed in. A simulator takes an interrupt where it
  finds it convenient - spike before a CSR instruction, not after the store which made it pending - and a core takes
  it where its pipeline can. What an interrupt was taken after is what the trace says, not every place one could be.
- **Instructions outside the elf file.** They are not traced, so a transfer through one is seen as a transfer between
  the instructions traced on either side of it.
- **Virtualisation.** The modes are M, S and U. Those of a guest are counted as S and U.
- **Closing the coverage.** The discontinuities example (:doc:`../examples/examples`) shows the directed way: every
  kind of transfer near and far, a handler whose first instruction is a jump, and interrupts made pending by a store,
  by a handler as it returns, and by a timer during wfi. What an interrupt is taken after, beyond those, needs
  interrupts which arrive at any time: a testbench, not a simulator.
