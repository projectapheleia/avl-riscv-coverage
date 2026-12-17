"""
Address Translation
===================

Every fetch, load and store whose address was translated : the page table entries the translation
read, the size of the page, what the page permits against the access and its mode (SUM, MXR), the
accessed and dirty bits, and each reason for a page fault.

Specification
-------------

- Privileged Architecture, *Sv32: Page-Based 32-bit Virtual-Memory Systems* : *Addressing and
  Memory Protection* and *Virtual Address Translation Process*, which the other schemes share
- Privileged Architecture, *Sv39: Page-Based 39-bit Virtual-Memory System*, *Sv48: Page-Based
  48-bit Virtual-Memory System* and *Sv57: Page-Based 57-bit Virtual-Memory System*
- Privileged Architecture, *Supervisor Address Translation and Protection (satp) Register*
- Privileged Architecture, *Machine Status (mstatus and mstatush) Registers* : *Memory Privilege
  in mstatus Register* (MPRV, SUM and MXR)
- Privileged Architecture, *"Svadu" Extension for Hardware Updating of A/D Bits*

Requires
--------

- S, which an elf file does not record : it is given with --extensions
- The commit log (spike -l --log-commits) : the addresses, modes and CSR writes are not in the
  instruction log
- The scheme : sv32 in RV32. In RV64 sv39, sv48 and sv57 are all covered, unless --extensions
  names those the processor has (SV39 SV48 SV57)
- SVADU, given with --extensions, for the bins of an accessed or dirty bit set by the processor

Coverage
--------

The trace gives the virtual address of an access, and no more. The translation is repeated
(:any:`translate`) : from satp and mstatus as the trace has seen them written, and from the page
tables, which are read from the contents of memory - those of the elf file, changed by every store
of the trace. That gives the entries read, the leaf, the physical address and, for a page fault,
the reason.

What that expects is compared with what happened. An access is only covered if they agree : a page
fault where none is expected, or none where one is, is left out.

The physical address is then checked by physical memory protection, as is the read of each page
table entry : that is covered in ``Memory/PMP``.

``Memory/Translation/access``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each access, by whether its address is translated at all.

:Section: *Supervisor Address Translation and Protection (satp) Register*, *Memory Privilege in
          mstatus Register*

.. list-table::
   :header-rows: 1
   :widths: 14 14 30 42

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - translation
     - All
     - machine, bare, sv32, sv39, sv48, sv57
     - How the address was translated. machine : not at all, the access has the privilege of
       machine mode. bare : an access of supervisor or user mode while satp selects no
       translation. Otherwise the scheme satp selects
   * - mprv
     - All
     - fetch_unaffected, as_m, as_s, as_u
     - An access of machine mode while mstatus.MPRV is set. A load or store is translated and
       protected as the mode in mstatus.MPP. A fetch is not : it is made as machine mode

``Memory/Translation/<scheme>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The accesses translated by a scheme. One covergroup for each scheme (sv32, sv39, sv48, sv57).

:Section: *Sv32: Page-Based 32-bit Virtual-Memory Systems* : *Addressing and Memory Protection*,
          *Virtual Address Translation Process*

.. list-table::
   :header-rows: 1
   :widths: 14 14 30 42

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - access
     - All
     - fetch, load, store
     - What the access is for
   * - mode
     - All
     - S, U
     - The privilege the access is made with : the mode of the instruction or, for a load or
       store of machine mode with mstatus.MPRV set, the mode in mstatus.MPP
   * - result
     - All
     - translated, page_fault, access_fault
     - What came of the access. An access fault is of physical memory protection : of a page
       table entry which could not be read, or of the memory the address was translated to
   * - page_size
     - All
     - 4K, 4M (sv32); 4K, 2M, 1G, 512G, 256T (the others, as far as they have levels)
     - The size of the page of an address which was translated : the level at which the leaf
       was found. All but 4K are superpages
   * - pte
     - All
     - r, rw, x, rx, rwx
     - The permissions of the leaf the translation reached : each encoding of R, W and X
       which is a leaf
   * - permission
     - All
     - fetch_allowed, fetch_denied, load_allowed, load_denied, store_allowed, store_denied
     - Whether R, W and X of the leaf permit the access : X a fetch, R a load (or X, with
       mstatus.MXR), R and W a store
   * - privilege
     - All
     - user_page_from_u, user_page_from_s_sum, user_page_from_s, user_page_fetch_from_s,
       supervisor_page_from_s, supervisor_page_from_u
     - The U bit of the leaf against the privilege of the access, for an access the leaf
       permits. A page of user mode may be loaded and stored from supervisor mode only with
       mstatus.SUM (from_s_sum; without, from_s is a page fault) and never executed from it
       (fetch_from_s, a page fault). A page of supervisor mode accessed from user mode is a
       page fault
   * - mxr
     - All
     - execute_only, execute_only_mxr, readable_mxr
     - mstatus.MXR, for a load : of a page which is executable and not readable without it
       (a page fault) and with it (loaded), and of a readable page with it
   * - accessed
     - All
     - set, clear_fault, clear_updated
     - The A bit of the leaf, for an access the page permits : already set, or clear - a page
       fault, or with SVADU and menvcfg.ADUE, set by the processor (clear_updated)
   * - dirty
     - All
     - store_set, store_clear_fault, store_clear_updated, load_clear
     - The D bit of the leaf. For a store : already set, or clear - a page fault, or with
       SVADU and menvcfg.ADUE, set by the processor (store_clear_updated). load_clear : a load
       or fetch of a page which is not dirty, which must not make it so
   * - global
     - All
     - not_global, global
     - The G bit of the leaf of an address which was translated
   * - fault
     - All
     - non_canonical, invalid, reserved, no_leaf, permission, user_page, supervisor_page,
       misaligned_superpage, accessed, dirty
     - Why the translation raised a page fault. non_canonical (not sv32) : the upper bits of
       the address are not copies of the highest bit translated. invalid : an entry with V
       clear. reserved : an entry which is writable and not readable, has a reserved bit set,
       or points to the next level with D, A or U set. no_leaf : the entry of the last level
       points to another. permission, user_page, supervisor_page : as the coverpoints above.
       misaligned_superpage : a leaf above the last level whose low address bits are not
       zero. accessed, dirty : A or D is clear and is not updated
   * - fault_level
     - All
     - level_0, level_1 ... up to the first level of the scheme
     - The level of the entry at which a page fault was found. Level 0 is the last, whose
       leaves are pages of 4K
   * - address
     - sv39, sv48, sv57
     - low, high
     - The half of the virtual address space : the highest bit translated, and all those
       above it, clear or set
   * - fetch
     - All
     - one_page, two_pages, second_page_fault
     - A fetch against the pages. With C an instruction of four bytes can lie across two
       pages, each translated : both translated (two_pages), or a fault of the second, whose
       address is not that of the instruction

``Memory/Translation/cross/<scheme>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The access, its mode, the size of the page and the result, crossed : each kind of access from each
mode to a page of each size, translated and faulting. One covergroup for each scheme. It is a level
of its own, as a directed test of a scheme need not close it.

:Section: *Sv32: Page-Based 32-bit Virtual-Memory Systems* : *Virtual Address Translation Process*

.. list-table::
   :header-rows: 1
   :widths: 14 14 30 42

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - accessXmodeXpage_sizeXresult
     - The translation reached a leaf
     - <access>_<mode>_<page size>_<result> : fetch, load or store; S or U; each page size of
       the scheme; translated, page_fault or access_fault. 36 bins for sv32, 54 for sv39, 72
       for sv48, 90 for sv57
     - A superpage is translated by fewer levels, and a processor may cache and check it apart
       from a page of 4K : each access is made from each mode to each size, and is translated,
       refused by the leaf (a page fault), and refused by physical memory protection after it
       (an access fault). A page fault found before a leaf, and an access fault of a page table
       entry, have no page size, and so no bin : they are covered by fault and fault_level

Limits
------

- **Reset values.** satp and mstatus are taken to be zero until the trace sees them written.
- **Instructions at a virtual address.** The instructions of the elf file are found by their
  address. An instruction executed through a mapping which is not the identity is not found, and is
  not traced : the accesses of the instructions which are traced are still translated.
- **Translation caches.** A processor may hold a translation after the page table has changed,
  until sfence.vma. The model always reads the page table, as spike does, so an access made between
  the two may disagree with it : it is then not covered. Nothing is covered of when a translation
  is cached, or of address space identifiers.
- **Two stage translation.** The hypervisor extension is not modelled : nothing is covered while
  virtualisation is on.
- **Svnapot and Svpbmt.** With these (given with --extensions) their bits of an entry are not
  reserved. What they do is not modelled.
- **Misaligned accesses.** A load or store which lies across two pages is translated once, by its
  first byte.
- **The reason for a page fault.** Where an entry is wrong in more than one way, the reason is the
  first which the specification looks for. A processor may find another, and raises the same
  exception.
"""

from avl_riscv_coverage import COVERPACKAGES, EXTENSIONS, PAGE_FAULTS, PAGE_SIZES, SCHEMES, AccessCoverPackage, Trace, modes, schemes

GROUP = "Memory/Translation"

# The encodings of X, W and R which are a leaf
LEAVES = {0b001: "r", 0b011: "rw", 0b100: "x", 0b101: "rx", 0b111: "rwx"}

PRIVILEGES = ["user_page_from_u", "user_page_from_s_sum", "user_page_from_s", "user_page_fetch_from_s", "supervisor_page_from_s", "supervisor_page_from_u"]

# The reasons for a page fault which are found at a leaf, in the order they are looked for
AT_LEAF = ["permission", "user_page", "supervisor_page", "misaligned_superpage", "accessed", "dirty"]

ACCESSES = ["fetch", "load", "store"]
RESULTS = ["translated", "page_fault", "access_fault"]
CROSS = "accessXmodeXpage_sizeXresult"


class Translation(AccessCoverPackage):

    def __init__(self) -> None:
        super().__init__("Address Translation")

        if not schemes():
            return

        svadu = "SVADU" in EXTENSIONS
        self.group(f"{GROUP}/access", {
            "translation": ["machine", "bare"] + schemes(),
            "mprv": ["fetch_unaffected"] + [f"as_{m.lower()}" for m in modes()],
        })

        for scheme in schemes():
            levels, _, _, width = SCHEMES[scheme]
            self.group(f"{GROUP}/{scheme}", {
                "access": ["fetch", "load", "store"],
                "mode": ["S", "U"],
                "result": ["translated", "page_fault", "access_fault"],
                "page_size": PAGE_SIZES[scheme],
                "pte": list(LEAVES.values()),
                "permission": [f"{kind}_{result}" for kind in ("fetch", "load", "store") for result in ("allowed", "denied")],
                "privilege": PRIVILEGES,
                "mxr": ["execute_only", "execute_only_mxr", "readable_mxr"],
                "accessed": ["set", "clear_fault"] + (["clear_updated"] if svadu else []),
                "dirty": ["store_set", "store_clear_fault"] + (["store_clear_updated"] if svadu else []) + ["load_clear"],
                "global": ["not_global", "global"],
                "fault": [f for f in PAGE_FAULTS if f != "non_canonical" or scheme != "sv32"],
                "fault_level": [f"level_{i}" for i in range(levels)],
                "address": ["low", "high"] if scheme != "sv32" else [],
                "fetch": ["one_page"] + (["two_pages", "second_page_fault"] if "C" in EXTENSIONS else []),
            })

            self.group(f"{GROUP}/cross/{scheme}", {
                CROSS: [f"{kind}_{mode}_{size}_{result}" for kind in ACCESSES for mode in ("S", "U") for size in PAGE_SIZES[scheme] for result in RESULTS],
            })

    def sample(self, trace : Trace) -> None:
        if not self.cgs:
            return

        mprv = bool(trace.state.get("mstatus", 0) & (1 << 17))

        for access in trace.accesses:
            if not access.known:
                continue

            self.hit(f"{GROUP}/access", translation=access.translation,
                     mprv=None if access.mode != "M" or not mprv else "fetch_unaffected" if access.kind == "fetch" else f"as_{access.privilege.lower()}")

            walk = access.walk
            if walk is None:
                continue

            kind, pte, fault = access.kind, walk.pte, walk.fault
            values = {
                "access": kind,
                "mode": access.privilege,
                "result": access.fault or "translated",
                "fault": fault,
                "fault_level": f"level_{walk.level}" if fault in PAGE_FAULTS and walk.level is not None else None,
            }

            if fault != "non_canonical":
                values["address"] = "high" if (access.address >> (SCHEMES[walk.scheme][3] - 1)) & 1 else "low"

            if kind == "fetch":
                values["fetch"] = ("second_page_fault" if access.fault else "two_pages") if access.part == "second_half" else \
                                  "one_page" if access.part == "whole" and not access.fault else None

            # What the leaf says of the access, as far as the translation looked : each check is made only if those before it passed
            if walk.leaf and (fault is None or fault in AT_LEAF):
                passed = AT_LEAF if fault is None else AT_LEAF[:AT_LEAF.index(fault)]
                user = "user_page" if pte & 0x10 else "supervisor_page"

                values["pte"] = LEAVES.get((pte >> 1) & 7, None)
                values["permission"] = f"{kind}_{'denied' if fault == 'permission' else 'allowed'}"

                if kind == "load" and pte & 0x8:
                    if not pte & 0x2:
                        values["mxr"] = "execute_only_mxr" if access.mxr else "execute_only"
                    elif access.mxr:
                        values["mxr"] = "readable_mxr"

                if "permission" in passed:
                    values["privilege"] = f"{user}_from_{access.privilege.lower()}"
                    if user == "user_page" and access.privilege == "S":
                        values["privilege"] = "user_page_fetch_from_s" if kind == "fetch" else "user_page_from_s_sum" if access.sum else "user_page_from_s"

                if "misaligned_superpage" in passed:
                    values["accessed"] = "set" if pte & 0x40 else "clear_fault" if fault == "accessed" else "clear_updated"

                if "accessed" in passed:
                    if kind == "store":
                        values["dirty"] = "store_set" if pte & 0x80 else "store_clear_fault" if fault == "dirty" else "store_clear_updated"
                    elif not pte & 0x80:
                        values["dirty"] = "load_clear"

            if fault is None:
                values["page_size"] = PAGE_SIZES[walk.scheme][walk.level]
                values["global"] = "global" if pte & 0x20 else "not_global"

            self.hit(f"{GROUP}/{walk.scheme}", **values)

            # The size of the page is that of the leaf : a fault found before a leaf has none
            if walk.leaf and (fault is None or fault in AT_LEAF) and access.fault in (None, "page_fault", "access_fault"):
                self.hit(f"{GROUP}/cross/{walk.scheme}",
                         **{CROSS: f"{kind}_{access.privilege}_{PAGE_SIZES[walk.scheme][walk.level]}_{access.fault or 'translated'}"})


COVERPACKAGES.append(Translation())
