"""
Physical Memory Protection
==========================

Every access to physical memory - the fetch of an instruction, a load, a store, and the read of a
page table entry - as the PMP entries decided it : which entry matched, how it matches, what it
permits, and whether it applied to the mode.

Specification
-------------

- Privileged Architecture, *Physical Memory Protection* : *Physical Memory Protection CSRs*
  (address matching, locking and privilege mode) and *Priority and Matching Logic*
- Privileged Architecture, *Machine Status (mstatus and mstatush) Registers* : *Memory Privilege
  in mstatus Register* (MPRV, by which a load or store of machine mode is checked as another mode)
- Privileged Architecture, *Supervisor-Level ISA* : the reads of page table entries are checked
  as accesses of supervisor mode

Requires
--------

- The commit log (spike -l --log-commits) : the addresses, modes and CSR writes are not in the
  instruction log
- The number of entries, which an elf file does not record : 16, or as the environment variable
  AVL_RISCV_PMP_ENTRIES gives (8 to 64, or 0 for a processor without PMP)

Coverage
--------

The trace does not say which entry matched an access. It is worked out (:any:`pmp_check`) from
the pmpcfg and pmpaddr CSRs as the trace has seen them written - an entry which has not been
written is off, as it is from reset - and from the physical address, which for a translated access
is that of the translation (:any:`translate`).

What that expects is compared with what happened. An access is only covered if they agree : an
access fault where none is expected (memory which does not exist), or none where one is, is left
out.

The configuration of the entries - every value of every field written, entry by entry - is
covered with the CSRs, in ``CSR/Machine/pmpcfg``. Here it is the entries *in use*.

``Memory/PMP/access``
~~~~~~~~~~~~~~~~~~~~~

Each access to physical memory, and the rule which decided it.

:Section: *Physical Memory Protection* : *Priority and Matching Logic*

.. list-table::
   :header-rows: 1
   :widths: 14 14 30 42

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - access
     - All
     - fetch, load, store, page_table
     - What the access is for. page_table (with S) is the read of a page table entry by a
       translation, which is checked as a load of supervisor mode whatever the access being
       translated
   * - mode
     - All
     - M, S, U
     - The privilege the access is made with : the mode of the instruction or, for a load or
       store of machine mode with mstatus.MPRV set, the mode in mstatus.MPP
   * - rule
     - All
     - m_no_match, m_unlocked, m_locked_permitted, m_locked_denied, su_no_match, su_permitted,
       su_denied, partial
     - How the access was decided. In machine mode : no entry matches, or the entry is not
       locked (allowed whatever it permits), or it is locked and permits or denies. In
       supervisor and user mode (su, with S or U) : no entry matches (refused), or the entry
       permits or denies. partial : the entry matches some bytes of the access and not others,
       which is refused in any mode
   * - position
     - All
     - whole, first, last, inside, below, above
     - Where the access lies : the edges of a region, at which a comparison is one out. In the
       region which matched : all of it, from its first byte, to its last byte, or inside.
       Outside every region : ending where one begins (below), or beginning where one ends
       (above)
   * - napot_size
     - All
     - minimum, below_page, page, above_page, all
     - The size of the region of a NAPOT entry which matched : 8 bytes (the smallest), less
       than 4K, 4K, more, or all of memory (pmpaddr of all ones)

``Memory/PMP/<entry>``
~~~~~~~~~~~~~~~~~~~~~~

The accesses which an entry decided : it is the lowest numbered entry to match any byte of the
access. One covergroup for each entry (pmp0, pmp1 ...), as an entry which is never the one to
match has not been shown to work.

:Section: *Physical Memory Protection* : *Physical Memory Protection CSRs*, *Priority and
          Matching Logic*

.. list-table::
   :header-rows: 1
   :widths: 14 14 30 42

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - matching
     - All
     - tor, na4, napot
     - How the entry matches an address : from the address of the entry before it (or zero,
       for pmp0) up to its own, a region of four bytes, or a region of a power of two
   * - match
     - All
     - whole, partial
     - Whether the entry matches every byte of the access, or only some
   * - permission
     - All
     - read_allowed, read_denied, write_allowed, write_denied, execute_allowed, execute_denied
     - R, W and X of the entry, where they decided an access : every byte matched, and the
       entry applied to the mode. A read is a load or the read of a page table entry
   * - applies
     - All
     - machine_unlocked, machine_locked, below_machine_unlocked, below_machine_locked
     - The L bit of the entry against the mode of the access. An entry which is not locked
       does not apply to machine mode, and one which is applies to every mode
   * - priority
     - All
     - only, over_another
     - Whether an entry of lower priority (a higher number) also matched the access : the
       lowest numbered decides, and the other is ignored. The last entry has none below it

Limits
------

- **Reset values.** An entry which the trace has not seen written is taken to be off. A processor
  which resets its entries to anything else is not modelled until they are written.
- **Smepmp.** While mseccfg.MML or mseccfg.MMWP is set the rules are different, and no access is
  covered.
- **Empty and reserved regions.** A TOR entry whose address is not above the one before it matches
  nothing, and is never seen to. The reserved combination of W without R is covered where it is
  written (``CSR/Machine/pmpcfg``), not where it is used.
- **Granularity.** The regions are those the CSRs hold. A processor with a granularity coarser
  than the addresses written reads them back changed, which the trace shows as the value written.
- **The memory map.** An access fault raised by memory which does not exist, or by a device, is
  not one of PMP : the model expects none, so the access is not covered.
- **Faults of a fetch.** A fetch which raises a fault is not an instruction. It is covered, but has
  no size : it is taken to be of two bytes.
"""

from avl_riscv_coverage import COVERPACKAGES, PMP_RULES, AccessCoverPackage, Trace, describe, modes, pmp_count

GROUP = "Memory/PMP"

MATCHING = ["tor", "na4", "napot"]
POSITIONS = ["whole", "first", "last", "inside", "below", "above"]
NAPOT_SIZES = ["minimum", "below_page", "page", "above_page", "all"]
PERMISSIONS = {"fetch": "execute", "load": "read", "page_table": "read", "store": "write"}


def napot_size(size : int) -> str:
    """
    Class of the size of a NAPOT region (``NAPOT_SIZES``)

    :param size: Bytes of the region
    :return: Class
    """
    if size >= 1 << 56:
        return "all"
    return "minimum" if size == 8 else "below_page" if size < 4096 else "page" if size == 4096 else "above_page"


class PhysicalMemoryProtection(AccessCoverPackage):

    def __init__(self) -> None:
        super().__init__("Physical Memory Protection")

        describe("Memory", "The protection and translation of memory : every fetch, load and store as physical memory protection decided it, and as "
                           "its address was translated.")

        if pmp_count() == 0:
            return

        below = len(modes()) > 1

        self.group(f"{GROUP}/access", {
            "access": ["fetch", "load", "store"] + (["page_table"] if "S" in modes() else []),
            "mode": modes(),
            "rule": [r for r in PMP_RULES if below or not r.startswith("su_")],
            "position": POSITIONS,
            "napot_size": NAPOT_SIZES,
        })

        for entry in range(pmp_count()):
            self.group(f"{GROUP}/pmp{entry}", {
                "matching": MATCHING,
                "match": ["whole", "partial"],
                "permission": [f"{p}_{result}" for p in ("read", "write", "execute") for result in ("allowed", "denied")],
                "applies": [f"{mode}_{lock}" for mode in ["machine"] + (["below_machine"] if below else []) for lock in ("unlocked", "locked")],
                # The last entry has none of lower priority
                "priority": ["only"] + (["over_another"] if entry < pmp_count() - 1 else []),
            })

    def sample(self, trace : Trace) -> None:
        if not self.cgs:
            return

        for access in trace.accesses:
            if not access.known:
                continue

            for check in access.checks:
                self.hit(f"{GROUP}/access", access=check.kind, mode=check.mode, rule=check.rule, position=check.position,
                         napot_size=napot_size(check.top - check.base) if check.matching == "napot" else None)

                if check.entry is None:
                    continue

                applies = check.mode != "M" or check.locked
                self.hit(f"{GROUP}/pmp{check.entry}",
                         matching=check.matching,
                         match="partial" if check.partial else "whole",
                         permission=f"{PERMISSIONS[check.kind]}_{'allowed' if check.allowed else 'denied'}" if applies and not check.partial else None,
                         applies=f"{'machine' if check.mode == 'M' else 'below_machine'}_{'locked' if check.locked else 'unlocked'}",
                         priority="over_another" if check.others else "only")


COVERPACKAGES.append(PhysicalMemoryProtection())
