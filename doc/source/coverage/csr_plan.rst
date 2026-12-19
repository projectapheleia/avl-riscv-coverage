CSR Coverage Plan
=================

This is the plan for the CSR coverage provided with the tool (``avl_riscv_coverage/coverage_packages/csr``), and the
reference to it: what is covered, which part of the specification each CSR comes from, what every coverpoint and bin
means, and what is not covered.

Scope
-----

The ISA coverage (:doc:`isa_plan`) covers the six CSR instructions: that each was executed, and with which operands. It
does not know which CSR they were used on. The CSR coverage is of the **registers**:

- every CSR was **accessed** - read, written, set and cleared - from each privilege **mode** which can access it
- every CSR was **refused**, for each reason an access of it is illegal: the privilege of the mode, a write of a
  read-only CSR, state which is off or not enabled
- a write of all ones, of zero and of another value was asked for; it was **held as written**, and was **legalised**:
  the CSR held something other than what was written
- every **field** of the CSR has held each of its values
- every **trap** - each exception and each interrupt - was taken to each privilege level which can take it, with its
  trap vector direct and vectored

It is coverage of the architecture: the fields and values are those of the specification. A CSR or field which an
implementation does not have, or a value it does not hold, is a bin which stays open, and is for the user to waive.

The plan follows the *Machine-Level ISA* and *Supervisor-Level ISA* chapters of *The RISC-V Instruction Set Manual,
Volume II: Privileged Architecture*, and the *"F"*, *"V"* and *"Zicntr" and "Zihpm"* chapters of *Volume I*. The section
which defines each CSR is given with it.

Structure
---------

.. code-block:: text

    CSR
    ├── Unprivileged            The CSRs any mode can access
    │   ├── fflags
    │   ├── frm
    │   ├── fcsr
    │   ├── vstart, vxsat, vxrm, vcsr, vl, vtype, vlenb
    │   ├── cycle, time, instret
    │   ├── hpmcounter          hpmcounter3 ... hpmcounter31
    │   └── cycleh, timeh, instreth, hpmcounterh              RV32
    ├── Machine
    │   ├── misa, mvendorid, marchid, mimpid, mhartid, mconfigptr
    │   ├── mstatus, medeleg, mideleg, mie, mtvec, mcounteren
    │   ├── mscratch, mepc, mcause, mtval, mip
    │   ├── menvcfg, mstateen0, mstateen, mseccfg
    │   ├── pmpcfg
    │   │   ├── registers       The accesses of pmpcfg0 ...
    │   │   └── pmp0cfg ...     The fields of each entry
    │   ├── pmpaddr             pmpaddr0 ... pmpaddr15
    │   ├── mcycle, minstret, mhpmcounter, mhpmevent, mcountinhibit
    │   ├── tselect, tdata1, tdata, tinfo
    │   └── mstatush, menvcfgh, mcycleh, minstreth, mhpmcounterh   RV32
    └── Supervisor
        ├── sstatus, sie, stvec, scounteren, senvcfg
        ├── sscratch, sepc, scause, stval, sip
        ├── satp
        └── stimecmp, sstateen0

A level for the CSRs of each privilege level, and beneath it a **covergroup for each CSR**. CSRs which are the same but
for a number - the PMP addresses, the performance monitoring counters - share one covergroup, with a coverpoint for
which of them was accessed. A CSR which holds several entries of the same fields - the PMP configuration - is a level:
``registers`` for the accesses of the CSRs, and a covergroup for each entry with its fields, so that every entry must
itself be each kind of region and be locked.

Every covergroup has the same coverpoints, followed by one for each field of the CSR:

.. list-table::
   :header-rows: 1
   :widths: 14 24 62

   * - Coverpoint
     - Bins
     - Meaning
   * - register
     - The CSRs
     - Which of the CSRs was accessed. Only where the covergroup is of several
   * - access
     - read, write, set, clear
     - How a CSR instruction accessed it. **read**: the value was written to a register (``rd`` is not ``x0``).
       **write**: csrrw or csrrwi. **set**, **clear**: csrrs or csrrc, or their immediate forms, with a mask which is not
       zero. One instruction can be a read and one of the others. A read-only CSR has only **read**
   * - mode
     - M, S, U
     - The mode it was accessed from, of the modes which can access it and which the processor has. Not there for a
       machine CSR, or for a processor with only machine mode
   * - write
     - as_written, legalised
     - After a write, set or clear by a CSR instruction, the CSR holds the value the instruction asked for, or another:
       a WARL field took a legal value, or a field is read-only. Not there for a read-only CSR, or for a view of another
       CSR. A CSR which holds whatever is written (mscratch, mcycle) has only **as_written**
   * - value_written
     - zero, all_ones, other
     - The value a CSR instruction asked the CSR to hold: what csrrw wrote, or what a set or clear makes of the value
       read. All ones and zero are how software finds which bits of a CSR it can write. Not there for a read-only CSR
   * - denied
     - privilege, read_only, and a reason of the CSR
     - A CSR instruction which named the CSR was illegal, and why. **privilege**: the mode has not the privilege - a bin
       of a CSR above the least privileged mode of the processor. **read_only**: a write, set or clear of a read-only
       CSR. Then the reason some CSRs have of their own: **fs_off** (the floating point CSRs with mstatus.FS off),
       **vs_off**, **tvm** (satp in supervisor mode with mstatus.TVM set), **not_enabled** (a counter whose bit of
       mcounteren or scounteren is clear, stimecmp, sstateen0), **virtual** (a hypervisor CSR named in a guest,
       which is a virtual instruction exception), **not_permitted** (seed, by an instruction which would not write it or in a mode mseccfg does not allow)
   * - *field*
     - Its values
     - A coverpoint for each field: 0 and 1 for a bit, a name for each value of a field which has names (the privilege
       mode of MPP, the rounding mode of frm), and zero and non_zero for a number or an address. misa has a bit for
       each extension the processor has

Each file is documented with every CSR, its fields and their bins. That documentation is the plan and the reference - the
pages below are generated from it, and it is itself generated from the definitions of the CSRs, so that the plan and the
coverage cannot differ:

.. toctree::
   :maxdepth: 1

   csr/unprivileged
   csr/machine
   csr/supervisor
   csr/hypervisor

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - File
     - Level
     - Covers
   * - :doc:`_unprivileged.py <csr/unprivileged>`
     - CSR/Unprivileged
     - The floating point CSRs (fflags, frm, fcsr), the vector CSRs and the counters (cycle, time, instret,
       hpmcounter3-31)
   * - :doc:`_machine.py <csr/machine>`
     - CSR/Machine
     - Identification, mstatus, delegation, interrupt enable and pending, the trap vector, cause, address and value,
       the environment and security configuration, the state enables, physical memory protection entry by entry, the
       counters and their events, and the triggers
   * - :doc:`_supervisor.py <csr/supervisor>`
     - CSR/Supervisor
     - sstatus, interrupt enable and pending, the trap vector, cause, address and value, the environment configuration,
       address translation (satp), stimecmp and sstateen0
   * - :doc:`_hypervisor.py <csr/hypervisor>`
     - CSR/Hypervisor
     - hstatus, delegation, interrupt enable and pending, the counter enable, the environment configuration, the trap
       value and instruction, the translation of guest physical addresses (hgatp), and the virtual supervisor CSRs

Only what the processor has is covered. A CSR of an extension the processor does not have has no covergroup, a field of
one has no coverpoint, and a value of one (a page fault as a cause, without supervisor mode) has no bin. That includes
what an extension makes impossible: with compressed instructions an instruction address cannot be misaligned, so a
processor with C has no such cause in mcause or scause, and no bit to delegate it in medeleg.

When a CSR Is Sampled
---------------------

**A CSR instruction which completes** samples the CSR it names: how it was accessed, the mode, and the fields - with the
value it read, and again with the value the CSR holds after a write.

**A CSR instruction which is illegal** accessed nothing, and samples only ``denied``, with the reason. The reason is
found by elimination: the mode has not the privilege; otherwise it wrote a read-only CSR; otherwise it is the reason
the CSR has of its own. That the instruction trapped is also in the ISA coverage
(``ISA/Zicsr/csr_instructions/<instruction>``).

**Another instruction which changes a CSR** samples its fields with the new value: fflags and fcsr by a floating point
instruction which raises a flag that was clear (one which is already set is not a change), mstatus by a trap return, and by an instruction which makes the floating point state
dirty.

**A trap** samples the cause - and only a trap does. The ``cause`` coverpoint of mcause has a bin for each exception and
each interrupt, hit when that trap is taken to machine mode; that of scause is hit when the trap is taken to supervisor
mode, which is to say when it was delegated. Reading or writing the CSR does not hit them: a test which writes 3 to
mcause has not taken a breakpoint. So the two coverpoints together say which traps were taken, and to where:

.. code-block:: text

    CSR/Machine/mcause    : cause : ecall_from_u                    taken to machine mode : not delegated
    CSR/Supervisor/scause : cause : ecall_from_u                    taken to supervisor mode : delegated
    CSR/Machine/mcause    : cause : supervisor_software_interrupt   taken to machine mode
    CSR/Supervisor/scause : cause : supervisor_software_interrupt   taken to supervisor mode

The ``trap`` coverpoint of mtvec and stvec is sampled the same way: whether the vector was direct or vectored as each
trap was taken to the level, and whether the trap was an exception or an interrupt - only an interrupt goes to a
vector, and an exception with the vector vectored must not.

Every trap is counted, one whose handler never starts included: where the first instruction of a handler itself traps,
the mode the first trap was taken to is worked out from the delegation CSRs.

Views
-----

sstatus, sie and sip are the parts of mstatus, mie and mip which supervisor mode sees. They are covered as CSRs of their
own - the accesses made through their own addresses, with the fields supervisor mode has. A write of mstatus does not
sample sstatus. A write through sstatus is a write of mstatus, though: it changes the fields of mstatus, and samples
them with their new values, as any other change of mstatus does. It is not an access of mstatus.

fcsr is fflags and frm together. Each of the three is a CSR with its own address and its own covergroup; a floating point
instruction which raises a flag that was clear samples both fflags and fcsr.

What the Trace Must Hold
------------------------

All of the CSR coverage needs the commit log (``spike -l --log-commits``, :doc:`../overview/trace`): the value read is
that written to the destination register, the value held is the CSR write which is logged, and the mode and the traps
taken are only known from it. With ``spike -l`` alone the covergroups are there, and nothing is hit.

Supervisor mode, user mode and the counter extensions are not recorded in an elf file, and are given with
``--extensions`` (``S``, ``U``, ``ZICNTR``, ``ZIHPM``, ``SMEPMP``).

Three things about what spike logs matter to the coverage:

- A write of fcsr is logged as writes of fflags and frm. It is put back together, and is a write of fcsr.
- A write of sstatus or sip is logged as a write of mstatus or mip. Their fields are sampled from it, but whether the
  write was legalised is not known: they have no ``write`` coverpoint.
- A write which changes nothing may not be logged (a counter which is hardwired to zero). The CSR then holds what it was
  read with.

Limits
------

- **What a trap writes.** A trap is not an instruction, and what it wrote to mstatus, mepc and mtval (or sstatus, sepc
  and stval) is not logged. Those are covered when a handler reads them. Only the cause is covered from the trap itself.
- **What hardware writes.** An interrupt made pending by a device, or a counter which counts, is seen when the CSR is
  read: the MTIP bit of mip has been 1 if a CSR instruction read it as 1.
- **A read which discards the value.** csrrw and csrrwi with ``rd`` of ``x0`` do not read the CSR; the other CSR
  instructions do, and are covered as a read, but with ``rd`` of ``x0`` the value read is not known. csrw samples the
  fields with the value written only.
- **Values of numbers.** An address, a counter or a scratch register is covered as zero and non_zero. The alignment of
  an exception program counter, and the mode of a trap vector, have their own coverpoints.
- **PMP.** The configuration is covered for each entry - its permissions, its kind of region, its lock - and the
  addresses as registers. Whether an access was allowed or refused by an entry is not covered, only that the fault was
  taken (``cause``). The number of entries is not recorded in an elf file: 16 are covered, or the number given by the
  environment variable ``AVL_RISCV_PMP_ENTRIES`` (up to 64).
- **Cause and effect.** That TVM was set and that satp was refused for it are covered, as ``denied`` gives the reason.
  The same is not yet done for instructions: mstatus.TSR, TW and TVM are covered, and so are an illegal sret, wfi and
  sfence.vma in the ISA coverage, but nothing says the one was because of the other. That a floating point
  instruction was illegal is covered with the instruction (``exception``), and as ``floating_point`` in
  ``ISA/Machine/illegal``: with FS off, or with a rounding mode which is not valid.
- **CSRs which do not exist.** An access of an address with no CSR is illegal, and there is no CSR to count it against.
  It is covered as ``csr_not_present`` in ``ISA/Machine/illegal`` (:doc:`isa/privileged`), where a CSR is present if it
  has coverage here; an access refused by the state of the processor is ``csr_state``.
- **The reason an access is refused.** It is found by elimination, not from the state of the processor. Where a CSR can
  be refused for two reasons of its own (stimecmp, by menvcfg.STCE and by mcounteren.TM) they share a bin.
- **Not covered.** The debug CSRs, mtval2 and mtinst, the AIA and those of extensions not named above (Sscofpmf, Zicfiss
  ...), and the upper halves of mhpmevent, mstateen and mseccfg in RV32.
- **Impossible bins.** A bin is there if the specification allows the value, and is not removed because one
  implementation does not hold it: a hart number which is not zero, an extension of misa which cannot be turned off, a
  big-endian mode, a width of supervisor mode other than that of machine mode. Such bins are left for the user to
  waive.
- **Closing the coverage.** Compiled code accesses a handful of CSRs. The csr example (:doc:`../examples/examples`)
  shows the directed way: a sweep of each CSR - read, write all ones, clear, set, write zero - from each mode, an
  access of each from a mode which cannot, then each exception and interrupt, taken to machine mode and delegated,
  direct and vectored.

Adding CSRs
-----------

A CSR is a definition, not a coverage package: its name, address, the section which defines it and its fields. The
covergroup, the descriptions in the report and the documentation all come from it (:doc:`../packages/packages`).
