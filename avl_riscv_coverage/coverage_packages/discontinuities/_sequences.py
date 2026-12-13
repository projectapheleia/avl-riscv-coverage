"""
Sequences of Transfers
======================

One transfer of control after another : a transfer whose target itself makes a transfer, the
number of instructions executed between two of them, and the outcomes of the conditional branches
one after the other.

Specification
-------------

As for a single transfer, the specification defines each one alone. What a second transfer finds
is an implementation which has not finished with the first : instructions of the wrong path
still being thrown away, a prediction made before the last was checked, a history of outcomes
which a predictor has learned. The transfers are those of

- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Control Transfer Instructions*
- Privileged Architecture, *Machine-Level ISA* : *Traps* and *Trap-Return Instructions*

Requires
--------

- Any ISA
- The instruction log. A trap is in a sequence only if the log gives it (spike, QEMU)
- The commit log (spike -l --log-commits) for the outcome of a branch which a trap followed, or
  which is to the instruction after it

Classes of Transfer
-------------------

A sequence is of classes of transfer (:any:`TRANSFER_CLASSES`), which are the kinds of
``Discontinuities/transfer`` without what is particular to a jump : an indirect jump is a jump,
and an indirect call and a co-routine swap are a call.

Coverage
--------

``Discontinuities/sequence/consecutive``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Two transfers with one instruction between them : the instruction a transfer reached was the
only one executed before the next. A taken branch to a jump, a call of a function which only
returns, a handler whose first instruction is its trap return, an instruction returned to which
raises an exception.

:Section: *Control Transfer Instructions*; *Traps*
:Instructions: The first instruction after a transfer, where it is also the last before one

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - after_taken_branch, after_jump, after_call, after_return, after_exception,
       after_interrupt, after_trap_return
     - A coverpoint for each class of the first transfer
     - taken_branch, jump, call, return, exception, interrupt, trap_return
     - The class of the second transfer. The implementation is redirected again by the first
       instruction of the path it was redirected to. An exception is of that instruction; an
       interrupt is taken after it

``Discontinuities/sequence/run``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The number of instructions executed from one transfer to the next : those which follow each
other in the program.

:Section: *Control Transfer Instructions*; *Traps*
:Instructions: The first instruction after a transfer, and the transfer before that

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - taken_branch, jump, call, return, exception, interrupt, trap_return
     - A coverpoint for each class of the transfer which ends the run
     - 1, 2, 3, 4, 5_to_8, over_8
     - The instructions executed since the transfer before, the instruction which made this
       one included : 1 is the sequence of ``consecutive``. A short run ends while an
       implementation is still recovering from the transfer which began it, a long one after
       it has

``Discontinuities/sequence/branches``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The outcomes of the conditional branches, in the order they were executed. T is a branch which
was taken and N one which was not; the oldest is first.

:Section: *Conditional Branches*
:Instructions: The conditional branches

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - history
     - All
     - NNN, NNT, NTN, NTT, TNN, TNT, TTN, TTT
     - The outcomes of the last three branches executed, whatever was executed between them :
       every pattern a predictor which keeps a history is asked to follow
   * - adjacent
     - A branch executed immediately after a branch
     - NN, NT, TN, TT
     - The outcomes of the two. The second is fetched, and usually predicted, before the first
       is resolved. After N it is the next instruction of the program, and after T it is the
       target of the first

Limits
------

- **Traps with no instruction between them.** They are one transfer here, which ends a run as
  the first of them and begins one as the last : ``Discontinuities/trap/taken`` covers them.
- **The start of the trace.** The instructions before the first transfer are not a run.
- **The history.** It is of the branches of a hart in the order they were executed, in every
  mode and in handlers : it is not kept for each branch, nor for each mode. A branch which
  raised an exception has no outcome.
- **Longer runs.** A run of more than eight instructions is not told from any other.
"""

from avl_riscv_coverage import COVERPACKAGES, TRANSFER_CLASSES, NamedCoverPackage, Trace, branch_taken, transfer, transfer_class

GROUP = "Discontinuities/sequence"

RUNS = ["1", "2", "3", "4", "5_to_8", "over_8"]

OUTCOMES = {False: "N", True: "T"}


class Sequences(NamedCoverPackage):

    def __init__(self) -> None:
        super().__init__("Sequences of Transfers")

        classes = list(TRANSFER_CLASSES)

        # The class of the last transfer, and the instructions executed since. A hart at a time
        self.first = None
        self.run = 0
        # The outcomes of the branches, oldest first
        self.history = ""

        self.group(f"{GROUP}/consecutive", {f"after_{c}": classes for c in classes})
        self.group(f"{GROUP}/run", {c: RUNS for c in classes})
        self.group(f"{GROUP}/branches", {
            "history": [a + b + c for a in "NT" for b in "NT" for c in "NT"],
            "adjacent": [a + b for a in "NT" for b in "NT"],
        })

    def sample(self, trace : Trace) -> None:
        before = trace.prev

        # The trace of another hart
        if before is None:
            self.first, self.run, self.history = None, 0, ""

        # The branch before : its outcome is known now that what followed it is
        taken = branch_taken(before) if before is not None else None
        if taken is not None:
            self.history = (self.history + OUTCOMES[taken])[-3:]
            earlier = branch_taken(before.prev) if before.prev is not None and not before.traps else None
            self.hit(f"{GROUP}/branches",
                     history=self.history if len(self.history) == 3 else None,
                     adjacent=OUTCOMES[earlier] + OUTCOMES[taken] if earlier is not None else None)

        kind = transfer(trace)
        if kind is not None:
            # Of several traps with no instruction between them, the first ended the run
            ended = ("interrupt" if trace.traps[0][0] else "exception") if trace.traps else transfer_class(kind)

            if self.first is not None:
                run = self.run
                self.hit(f"{GROUP}/run", **{ended: str(run) if run <= 4 else "5_to_8" if run <= 8 else "over_8"})
                if run == 1:
                    self.hit(f"{GROUP}/consecutive", **{f"after_{self.first}": ended})

            self.first, self.run = transfer_class(kind), 0

        self.run += 1


COVERPACKAGES.append(Sequences())
