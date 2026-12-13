"""
Traps as Discontinuities
========================

A trap as a transfer of control : the modes it was taken between, traps taken one straight after
another, what an interrupt was taken after, how the address of an instruction which could not be
fetched was reached, and where a trap return went.

Specification
-------------

The cause of each trap, the level it is taken to and the CSRs it writes are covered with the CSRs
(``CSR/<level>/mcause``, ``mtvec`` ...), and the exceptions of each instruction with the
instruction (``ISA``). This is the trap in the order of execution : where the program was as it
was taken, and where it went on.

- Privileged Architecture, *Machine-Level ISA* : *Traps*; *Machine Trap Delegation (medeleg and
  mideleg) Registers*; *Machine Interrupt (mip and mie) Registers* (an interrupt is taken between
  instructions, whatever the last one was); *Machine Exception Program Counter (mepc) Register*;
  *Trap-Return Instructions*; *Wait for Interrupt*
- Privileged Architecture, *Supervisor-Level ISA* : *Supervisor Exception Program Counter (sepc)
  Register*
- Unprivileged ISA, *RV32I Base Integer Instruction Set* : *Control Transfer Instructions* (an
  instruction-address-misaligned exception is of the branch or jump, not of its target)

Requires
--------

- Any ISA. S and U are modes of the processor only if given with ``--extensions``
- A log which gives the traps : spike or QEMU. The RVFI of a core gives neither the cause of a
  trap nor an interrupt, and has no coverage here but ``Discontinuities/trap/return``, of an
  instruction which trapped
- The commit log (spike -l --log-commits) for the modes, and for where an interrupt or the
  exception of a fetch was taken after a branch or a jump to an address in a register

Coverage
--------

``Discontinuities/trap/taken``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each trap taken : the mode it was taken from and the mode it was taken to, and a trap taken
before any instruction of the handler of the trap before it was executed.

:Section: *Traps*; *Machine Trap Delegation (medeleg and mideleg) Registers*
:Instructions: The first instruction after a trap

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - exception, interrupt
     - A coverpoint for each
     - M_to_M, S_to_M, U_to_M; with S : S_to_S, U_to_S
     - Each pair of the mode a trap was taken from and the mode it was taken to. A trap is
       never taken to a mode of less privilege, and is taken to supervisor mode only where it
       is delegated
   * - back_to_back
     - With S
     - exception_then_exception, exception_then_interrupt, interrupt_then_exception,
       interrupt_then_interrupt
     - A second trap was taken with no instruction executed since the first : the fetch of
       the first instruction of its handler raised an exception, or an interrupt of a more
       privileged mode was waiting. Without supervisor mode a handler which cannot be fetched
       is never left, and there is no coverpoint

``Discontinuities/trap/interrupted``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the last instruction to complete before an interrupt was. An interrupt is taken between
two instructions, whatever they are : an implementation has to stop cleanly wherever it is.

:Section: *Machine Interrupt (mip and mie) Registers*; *Wait for Interrupt*
:Instructions: The instruction executed before an interrupt was taken

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - after
     - All
     - taken_branch, not_taken_branch, jump, call, return, trap_return, wfi, and the other
       types of instruction (:any:`instruction_type`)
     - The transfer the instruction made, so that the interrupt was taken in place of its
       target; or wfi; or the type of an instruction which made none. After a trap return the
       interrupt is taken as it is enabled again, and after a csr instruction as that enables
       it

``Discontinuities/trap/fetch``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

How the address of an instruction which could not be fetched was reached.

:Section: *Traps*; *Control Transfer Instructions*
:Instructions: The first instruction after an exception of a fetch

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - access_fault
     - All
     - sequential, taken_branch, jump, call, return, trap_return, exception, interrupt
     - An instruction access fault. sequential is the instruction after one which completed :
       execution ran on into memory which cannot be executed. exception and interrupt are the
       first instruction of a handler. The fetch of an entry of the jump table of Zcmt is
       counted as a jump (cm.jt) or a call (cm.jalt)
   * - page_fault
     - With S
     - As access_fault
     - An instruction page fault
   * - address_misaligned
     - Without C
     - taken_branch, jump, call, return
     - An instruction address misaligned exception, by the branch or jump which raised it.
       With the compressed instructions no address is misaligned

``Discontinuities/trap/return``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Where a trap return went, against the trap it returned from : the last taken to its level which
has not been returned from.

:Section: *Trap-Return Instructions*; *Machine Exception Program Counter (mepc) Register*;
 *Supervisor Exception Program Counter (sepc) Register*
:Instructions: mret; S : sret

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - mret, sret
     - A coverpoint for each
     - retried, skipped, resumed, elsewhere, no_trap
     - retried : to the instruction which raised the exception, which is executed again.
       skipped : to the instruction after it. resumed : after an interrupt, to the instruction
       it was taken in place of. elsewhere : to any other address. no_trap : no trap has been
       taken to the level which was not returned from, and the return is a way into a mode

Limits
------

- **Virtualisation.** A trap taken to VS mode is counted as taken to supervisor mode, and the
  modes of a guest as S and U : ``ISA/H`` covers the modes of the hypervisor extension. A guest
  page fault of a fetch is not covered.
- **The mode before an interrupt.** After a trap return it is the mode returned to, which is
  taken from the mode held in mstatus (MPP, SPP) : it is not known, and the interrupt is not
  counted in ``taken``, until the trace has seen mstatus written.
- **Where an interrupt was taken.** It is worked out from the instruction before it
  (:any:`successor`). After a trap return, a jump through a table or cm.popret it is not known,
  and the return from the interrupt is not counted.
- **Handlers which do not return.** A trap whose handler never returns from it stays the trap of
  its level, and the next return from the level is compared with it.
- **Other returns.** mnret and dret are not covered.
"""

from avl_riscv_coverage import (
    COVERPACKAGES,
    EXTENSIONS,
    INSTRUCTION_TYPES,
    ISA,
    NamedCoverPackage,
    Trace,
    flow,
    instruction_type,
    modes,
    successor,
    transfer_class,
    transfer_made,
)

GROUP = "Discontinuities/trap"

PRIVILEGE = {"U": 0, "S": 1, "M": 3}

# The exceptions of a fetch, by their code
FETCH = {0: "address_misaligned", 1: "access_fault", 12: "page_fault"}

REACHED = ["sequential", "taken_branch", "jump", "call", "return", "trap_return", "exception", "interrupt"]

RETURNS = {"mret": "M", "sret": "S"}


def level(mode : str | None) -> str | None:
    """The mode a trap was taken to, without virtualisation : VS is S"""
    return "S" if mode in ("VS", "HS") else mode


def returned_to(trace : Trace) -> str | None:
    """
    The mode a trap return went to, from the mode held in mstatus as it was executed : the next
    instruction would say, but an interrupt was taken in place of it

    :param trace: Trace element of the mret or sret
    :return: M, S or U. None if mstatus has not been seen written, or virtualisation is on
    """
    status = trace.state.get("mstatus", None)
    if status is None or trace.virtual:
        return None
    if trace.instr.encoding.mnemonic == "mret":
        return {0: "U", 1: "S", 3: "M"}.get((status >> 11) & 3, None)
    return "S" if (status >> 8) & 1 else "U"


class Traps(NamedCoverPackage):

    def __init__(self) -> None:
        super().__init__("Traps as Discontinuities")

        supervisor = "S" in modes()
        compressed = any(e in EXTENSIONS for e in ("C", "ZCA"))

        present = {instruction_type(enc) for enc in ISA.values()}
        types = [t for t in INSTRUCTION_TYPES if t in present and t not in ("branch", "jump")]

        # Type of each instruction : it is executed many times
        self.types = {}

        # The traps taken to each level which have not been returned from, as (interrupt, address, size of the
        # instruction which raised an exception). A hart at a time
        self.taken = {"M": [], "S": []}

        transitions = [f"{a}_to_{b}" for b in ("M", "S") if b in modes() for a in modes() if PRIVILEGE[a] <= PRIVILEGE[b]]
        kinds = ("exception", "interrupt")

        self.group(f"{GROUP}/taken", {
            "exception": transitions,
            "interrupt": transitions,
            "back_to_back": [f"{a}_then_{b}" for a in kinds for b in kinds] if supervisor else [],
        })

        self.group(f"{GROUP}/interrupted", {
            "after": ["taken_branch", "not_taken_branch", "jump", "call", "return", "trap_return", "wfi"] + types,
        })

        self.group(f"{GROUP}/fetch", {
            "access_fault": REACHED,
            "page_fault": REACHED if supervisor else [],
            "address_misaligned": ["taken_branch", "jump", "call", "return"] if not compressed else [],
        })

        self.group(f"{GROUP}/return", {m: ["retried", "skipped", "resumed", "elsewhere", "no_trap"] for m in RETURNS if m in ISA})

    def position(self, before : Trace) -> str | None:
        """What an instruction which completed was, for an interrupt taken after it : the transfer it made, wfi or its type"""
        made = flow(before)
        if made != "sequential":
            return transfer_class(made)

        instr = before.instr
        if instr.encoding.mnemonic == "wfi":
            return "wfi"
        if instr not in self.types:
            self.types[instr] = instruction_type(instr.encoding)
        return "not_taken_branch" if self.types[instr] == "branch" else self.types[instr]

    def sample(self, trace : Trace) -> None:
        before = trace.prev

        # The trace of another hart
        if before is None:
            self.taken = {"M": [], "S": []}
            return

        completed = before.committed is not False
        mnemonic = before.instr.encoding.mnemonic

        # A trap return : where it went, against the trap it returned from
        if completed and mnemonic in RETURNS:
            waiting = self.taken[RETURNS[mnemonic]]
            trap = waiting.pop() if waiting else None

            # Where it went is not known if the instruction there was not executed
            if not trace.traps:
                pc, went = trace.instr.pc, None
                if trap is None:
                    went = "no_trap"
                elif trap[1] is not None:
                    interrupt, address, size = trap
                    went = ("resumed" if interrupt else "retried") if pc == address else \
                           "skipped" if size is not None and pc == address + size else "elsewhere"
                self.hit(f"{GROUP}/return", **{mnemonic: went})

        # Each trap taken to reach the instruction
        for i, (interrupt, code, mode) in enumerate(trace.traps):
            kind = "interrupt" if interrupt else "exception"
            to = level(mode)

            # The mode it was taken from, where it was taken, and how that address was reached
            address, size, reached, after = None, None, None, None
            if i > 0:
                # In place of the first instruction of the handler of the trap before
                left = level(trace.traps[i - 1][2])
                reached = "interrupt" if trace.traps[i - 1][0] else "exception"
            elif not completed:
                # The exception of the instruction before
                left = before.mode
                address, size = before.instr.pc, before.instr.size
                # ... which is of a fetch only where it was a branch or a jump : to a misaligned address, or through a table
                reached = transfer_class(transfer_made(before.instr))
            else:
                # An interrupt or the exception of a fetch, in place of the instruction which was next
                left = before.mode if mnemonic not in RETURNS else returned_to(before)
                address = successor(before)
                reached = transfer_class(flow(before))
                after = self.position(before) if interrupt else None

            self.hit(f"{GROUP}/taken",
                     **{kind: f"{left}_to_{to}" if left is not None else None},
                     back_to_back=f"{'interrupt' if trace.traps[i - 1][0] else 'exception'}_then_{kind}" if i > 0 else None)

            if interrupt:
                self.hit(f"{GROUP}/interrupted", after=after)
            elif code in FETCH:
                self.hit(f"{GROUP}/fetch", **{FETCH[code]: reached})

            if to in self.taken:
                self.taken[to].append((interrupt, address, size))

        # An instruction which trapped, in a trace which does not give the trap (the RVFI of a core)
        if not completed and not trace.traps and trace.mode in self.taken:
            self.taken[trace.mode].append((False, before.instr.pc, before.instr.size))


COVERPACKAGES.append(Traps())
