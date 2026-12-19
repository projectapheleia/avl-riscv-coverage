Memory Coverage Plan
====================

This is the plan for the coverage of memory protection and address translation provided with the tool
(``avl_riscv_coverage/coverage_packages/memory``), and the reference to it: what is covered, which part of the
specification it comes from, what every coverpoint and bin means, and what is not covered.

Scope
-----

The ISA coverage (:doc:`isa_plan`) covers the loads and stores: their operands, their alignment, and that each raised an
access fault or a page fault. The CSR coverage (:doc:`csr_plan`) covers what was written to the PMP entries, to satp and to
mstatus. Neither says what the configuration was *used* for. The memory coverage is of the **accesses** - every fetch of an
instruction, every load and every store:

- **physical memory protection**: each entry was the one to match an access, as each kind of region (TOR, NA4, NAPOT); it
  permitted and refused a read, a write and execution; it was locked and so applied to machine mode; it took priority
  over another; an access lay on each edge of a region, and across one
- **Smepmp**: with mseccfg.MML set, each setting of L, R, W and X of an entry read, written and executed from machine mode
  and from below it; memory no entry matches, with MML, MMWP and both
- **address translation**: each scheme (Sv32; Sv39, Sv48, Sv57) translated a fetch, a load and a store, from supervisor
  and user mode, to a page of each size; a leaf of each permission was reached; each reason for a **page fault** was
  raised, at each level of the table
- the bits of mstatus which change an access: **MPRV**, **SUM** and **MXR**
- the **accessed and dirty** bits: set, clear and faulting, clear and set by the processor (Svadu)
- **two-stage translation** (the hypervisor extension): the address of a guest translated by the guest (vsatp) and by
  the hypervisor (hgatp), with every scheme of each; a leaf of each stage at each level, permissions, U bit, MXR and
  accessed and dirty bits; each reason for a page fault and a **guest page fault**, at each level, of the address and of
  an entry of the first stage

The plan follows the *Physical Memory Protection* section of the *Machine-Level ISA* chapter, and the *Sv32*, *Sv39*, *Sv48*
and *Sv57* sections of the *Supervisor-Level ISA* chapter, the *Two-Stage Address Translation* section of the *"H"
Extension for Hypervisor Support* chapter, of *The RISC-V Instruction Set Manual, Volume II: Privileged Architecture*,
and the specification of Smepmp (*PMP Enhancements for memory access and execution prevention on Machine
mode*).

Structure
---------

.. code-block:: text

    Memory
    ├── PMP                     Physical memory protection
    │   ├── access              Every access to physical memory : the rule which decided it
    │   ├── pmp0 ... pmp15      The accesses each entry decided
    │   └── smepmp              The accesses while mseccfg.MML or MMWP was set (Smepmp)
    └── Translation             Address translation
        ├── access              Every access : whether it was translated, and MPRV
        ├── sv39, sv48, sv57    The accesses each scheme translated (sv32 in RV32)
        ├── two_stage           The accesses of a guest, translated in two stages (with H)
        └── cross
            ├── sv39, sv48, sv57    The access, its mode, the size of the page and the result, crossed
            └── two_stage           The access and the sizes of the pages of both stages, crossed

Each file is documented with its covergroups, their coverpoints and bins. That documentation is the plan and the
reference - the pages below are generated from it:

.. toctree::
   :maxdepth: 1

   memory/pmp
   memory/translation

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - File
     - Level
     - Covers
   * - :doc:`_pmp.py <memory/pmp>`
     - Memory/PMP
     - The rule which decided each access (no match, not locked, permitted, denied, a partial match), where the access
       lay in the region, the size of a NAPOT region, and for each entry: how it matched, what it permitted and refused,
       whether it was locked, and its priority; with Smepmp, each setting of an entry against each mode and access, and
       memory no entry matches with each policy
   * - :doc:`_translation.py <memory/translation>`
     - Memory/Translation
     - Whether an access was translated, and for each scheme: the access and its mode, the size of the page, the
       permissions of the leaf, SUM and MXR, the accessed and dirty bits, each reason for a page fault and the level it
       was found at, both halves of the address space, and an instruction which lies across two pages; and crossed,
       each access from each mode to each size of page, translated, refused by the leaf and refused by PMP. With H, the
       same of both stages of the translation of an address of a guest, each guest page fault, and the sizes of the
       pages of both stages crossed

How an Access Is Known
----------------------

A trace gives the address of an access, and the exception it raised if it raised one. It does not say which PMP entry
matched, which page table entries were read, or why a page fault was raised: a load page fault is the same exception
whether the page was not valid, not readable, or a page of user mode.

So the tool **works it out**, as the processor does (:any:`pmp_check`, :any:`translate`, :any:`translate_guest`), for
every fetch, load and store of the trace:

- the **CSRs** - the pmpcfg and pmpaddr registers, satp, mstatus, menvcfg - are those the trace has seen written
  (:any:`Trace`, ``state``). One which has not been written is zero, as it is from reset
- the **page tables** are read from the contents of memory: those of the elf file, changed by every store of the trace.
  Where the processor sets an accessed or dirty bit itself, which is not a store, the model sets it too
- the **privilege** of a load or store of machine mode is that of mstatus.MPP while mstatus.MPRV is set. That of an access
  made with virtualisation on is that of the guest : the mode of the instruction (VS, VU), hstatus.SPVP for a hypervisor
  load or store, or mstatus.MPP with MPRV and MPV. Virtualisation is followed from the traps and trap returns

The result is an :any:`Access` for each, held by the trace element (``accesses``): the privilege it was made with, the
translation (:any:`Walk`) with every entry read, the leaf and the reason for a fault, the physical address, and the PMP check
(:any:`Pmp`) of the memory and of each page table entry.

What the model expects - no fault, a page fault or an access fault - is then **compared with what the trace says
happened**. Only an access on which they agree is covered. Where they do not, something is not as the model has it - a
CSR holds a value from reset, the memory does not exist, the processor has protection of its own, a translation was
cached - and nothing can be said of why the access did what it did, so nothing is. The coverage is never of something the
processor did not do.

A package of the user's can use the same: every coverpoint here is made from the attributes of :any:`Access`.

What the Trace Must Hold
------------------------

- **The commit log** (``spike -l --log-commits``). Without it there are no addresses, modes or CSR writes, and none of this
  coverage is collected.
- **The configuration being written.** A program which runs with the PMP entries and page tables of a boot loader which
  is not in the trace has accesses the model cannot follow: they disagree with it, and are not covered.
- **The page tables in the elf file or stored by the trace.** Memory loaded any other way is not known.

What the trace cannot say is given to the tool:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Given
     - For
   * - ``--extensions S``
     - Supervisor mode, and so address translation
   * - ``--extensions SV39 SV48 SV57``
     - The schemes an RV64 processor has, if not all three
   * - ``--extensions SVADU``
     - The bins of an accessed or dirty bit set by the processor
   * - ``--extensions H``
     - The hypervisor extension, and so two-stage translation
   * - ``AVL_RISCV_PMP_ENTRIES`` (environment)
     - The number of PMP entries, if not 16: 8 to 64, or 0 for none

Limits
------

What is not covered, so that the report is not read as saying more than it does. The limits of each part are given with
it (:doc:`memory/pmp`, :doc:`memory/translation`); those of the whole are:

- **Agreement.** An access the model and the trace disagree on is left out, not reported. A test whose accesses are all
  left out covers nothing here, and the report does not say why.
- **Instructions at a virtual address.** The instructions of the elf file are found by their address, so code which is
  executed through a mapping other than the identity is not traced.
- **Translation caches and address spaces.** When a translation is cached, sfence.vma and the ASID of satp are not
  covered: the model reads the page table for every access.
- **Svnapot and Svpbmt.** Not modelled: with these, their bits of an entry are not reserved.
- **The trap values of a guest page fault.** htval, mtval2 and htinst are not compared with the model
  (:doc:`memory/translation`).
- **Sequences.** Each access is covered alone: not the same page reached twice, nor an entry changed between two
  accesses.
