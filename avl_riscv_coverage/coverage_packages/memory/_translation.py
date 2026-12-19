"""
Address Translation
===================

Every fetch, load and store whose address was translated : the page table entries the translation
read, the size of the page, what the page permits against the access and its mode (SUM, MXR), the
accessed and dirty bits, and each reason for a page fault. With the hypervisor extension, the same of
both stages of the translation of an address of a guest.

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
- Privileged Architecture, *"H" Extension for Hypervisor Support* : *Two-Stage Address Translation*
  (*Guest Physical Address Translation*, *Guest-Page Faults*, *Memory-Management Fences*),
  *Hypervisor Guest Address Translation and Protection Register (hgatp)*, *Virtual Supervisor
  Address Translation and Protection Register (vsatp)*, *Virtual Supervisor Status Register
  (vsstatus)* (SUM, MXR), *Hypervisor Status Register (hstatus)* (SPVP), and *Hypervisor
  Virtual-Machine Load and Store Instructions* (HLVX)

Requires
--------

- S, which an elf file does not record : it is given with --extensions
- The commit log (spike -l --log-commits) : the addresses, modes and CSR writes are not in the
  instruction log
- The scheme : sv32 in RV32. In RV64 sv39, sv48 and sv57 are all covered, unless --extensions
  names those the processor has (SV39 SV48 SV57)
- SVADU, given with --extensions, for the bins of an accessed or dirty bit set by the processor
- H, given with --extensions, for the translation of a guest (``Memory/Translation/two_stage``)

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
     - machine, bare, sv32, sv39, sv48, sv57; two_stage (with H)
     - How the address was translated. machine : not at all, the access has the privilege of
       machine mode. bare : an access of supervisor or user mode while satp selects no
       translation. two_stage : an access made with virtualisation on, translated by vsatp and
       hgatp. Otherwise the scheme satp selects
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
     - set, clear_fault, clear_updated, clear_update_refused
     - The A bit of the leaf, for an access the page permits : already set, or clear - a page
       fault, or with SVADU and menvcfg.ADUE, set by the processor (clear_updated). Setting it
       stores to the entry, which physical memory protection must permit : clear_update_refused
       (with a PMP) is the access fault where it does not
   * - dirty
     - All
     - store_set, store_clear_fault, store_clear_updated, store_clear_update_refused, load_clear
     - The D bit of the leaf. For a store : already set, or clear - a page fault, or with
       SVADU and menvcfg.ADUE, set by the processor (store_clear_updated), or the store to the
       entry refused, as for accessed (store_clear_update_refused). load_clear : a load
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

``Memory/Translation/two_stage``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The accesses made with virtualisation on : those of an instruction of VS or VU, the hypervisor loads
and stores (hlv, hlvx, hsv), and the loads and stores of machine mode with mstatus.MPRV and MPV. Each
is translated in two stages (:any:`translate_guest`) :

- the first, of the guest : by vsatp, as satp translates an address, with vsstatus.SUM, mstatus.MXR or
  vsstatus.MXR, and henvcfg.ADUE. Its page tables are at guest physical addresses : the address of
  each entry it reads is translated by the second stage, as a load (and as a store, to set A or D)
- the second, of the hypervisor : by hgatp, of the guest physical address the first gave, as the
  access. Its scheme translates two bits more than that of satp (Sv39x4 : 41), its root table is 16K,
  and every access of it is of user mode : a leaf must have U set. Only mstatus.MXR applies to it, and
  menvcfg.ADUE

A fault of the first stage is a page fault, of the second a guest page fault, and of physical memory
protection - of an entry of either stage, or of the memory - an access fault. As for one stage, an
access is only covered where what the model expects of it is what happened.

The access is made with the privilege of the mode of the guest : the mode of the instruction, that of
hstatus.SPVP for a hypervisor load or store (VS if set, VU if not), and that of mstatus.MPP for machine
mode with MPRV.

:Section: *Two-Stage Address Translation*, *Hypervisor Guest Address Translation and Protection
          Register (hgatp)*, *Hypervisor Virtual-Machine Load and Store Instructions*

.. list-table::
   :header-rows: 1
   :widths: 14 14 30 42

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - made_by
     - All
     - guest, hypervisor_load_store, mprv
     - What made the access : an instruction of VS or VU, a hypervisor load or store from M, HS
       or U, or machine mode with MPRV and MPV
   * - access
     - All
     - fetch, load, store, execute_read
     - What the access is for. execute_read : hlvx, which needs X of both stages in place of R
   * - mode
     - All
     - VS, VU
     - The mode of the guest the access is made with
   * - schemes
     - All
     - <first>_<second> : bare, sv39, sv48, sv57 against bare, sv39x4, sv48x4, sv57x4 (sv32 and
       sv32x4 in RV32)
     - The schemes vsatp and hgatp select, together. Either may be bare : the address is then that
       of the stage before
   * - result
     - All
     - translated, page_fault, guest_page_fault, access_fault
     - What came of the access : a fault of the first stage, of the second, or of physical memory
       protection
   * - vs_page_size, g_page_size
     - Translated by the stage
     - 4K, 2M, 1G, 512G, 256T (as far as the schemes have levels)
     - The size of the page of each stage : the level of its leaf
   * - gpa
     - Translated by the second stage
     - low, widened
     - The guest physical address against the two bits the second stage translates beyond a
       virtual address : clear, or one of them set (bit 39 or 40 of Sv39x4), which only the
       wider root table holds
   * - vs_permission, g_permission
     - The leaf of the stage was reached
     - fetch, load, store, execute_read : each allowed, denied
     - Whether R, W and X of the leaf permit the access : X a fetch or hlvx, R a load (or X, with
       MXR), R and W a store. That of the second stage is looked at after its U bit
   * - vs_privilege
     - The leaf of the first stage permits the access
     - user_page_from_vu, user_page_from_vs_sum, user_page_from_vs, user_page_fetch_from_vs,
       supervisor_page_from_vs, supervisor_page_from_vu
     - The U bit of the leaf of the first stage against the mode, as for one stage with VS and VU
       for S and U, and vsstatus.SUM for mstatus.SUM
   * - vs_mxr
     - A load of a page of the first stage which is executable and not readable
     - execute_only, execute_only_vsmxr, execute_only_mxr
     - Refused (a page fault), or loaded by vsstatus.MXR or by mstatus.MXR : either applies to the
       first stage
   * - g_user
     - The leaf of the second stage was reached
     - user_page, supervisor_page
     - The U bit of the leaf of the second stage. Every access of the second stage is of user mode :
       a page of supervisor mode is a guest page fault, whatever the mode of the guest
   * - g_mxr
     - A load of a page of the second stage which is executable and not readable
     - execute_only, execute_only_vsmxr, execute_only_mxr
     - Refused (a guest page fault), refused with vsstatus.MXR, which does not apply to the
       second stage, or loaded by mstatus.MXR
   * - vs_accessed, g_accessed
     - The leaf of the stage permits the access
     - set, clear_fault, clear_updated, clear_update_refused
     - The A bit of the leaf : set, or clear - a fault, or with SVADU set by the processor (with
       henvcfg.ADUE for the first stage, menvcfg.ADUE for the second). clear_update_refused : the
       store to the entry was refused, by physical memory protection (an access fault) or, for an
       entry of the first stage, by the second stage (a guest page fault). The entry is unchanged
   * - vs_dirty, g_dirty
     - The leaf of the stage permits the access
     - store_set, store_clear_fault, store_clear_updated, store_clear_update_refused, load_clear
     - The D bit of the leaf, as accessed. load_clear : a load or fetch of a page which is not
       dirty
   * - vs_fault, vs_fault_level
     - A page fault
     - As fault and fault_level of one stage
     - Why the first stage raised a page fault, and the level of the entry at which it was found
   * - guest_fault
     - A guest page fault
     - out_of_range, invalid, reserved, no_leaf, supervisor_page, permission,
       misaligned_superpage, accessed, dirty
     - Why the second stage raised a guest page fault. out_of_range : the guest physical address
       has a bit set above those the scheme translates, which are not copies of its highest bit
       as those of a virtual address may be. supervisor_page : the leaf has U clear. The others as
       for one stage
   * - guest_fault_level
     - A guest page fault
     - level_0, level_1 ... up to the first level of the scheme
     - The level of the entry of the second stage at which it was found
   * - guest_fault_of
     - A guest page fault
     - address, vs_page_table
     - What the second stage was translating : the address the first stage gave, or the address of
       an entry of the first stage, which raises the guest page fault of the access
   * - execute_read_pmp
     - hlvx, with a PMP, where an entry which permits reading or executing matched (without
       Smepmp's MML or MMWP)
     - rx, r_only, x_only
     - The entry against the physical address of hlvx, which must permit both reading and
       executing : rx is loaded, r_only and x_only are access faults

``Memory/Translation/cross/two_stage``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The access and the sizes of the pages of both stages, crossed, for each address of a guest which was
translated. It is a level of its own, as for one stage.

:Section: *Two-Stage Address Translation*

.. list-table::
   :header-rows: 1
   :widths: 14 14 30 42

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - accessXvs_page_sizeXg_page_size
     - Translated
     - <access>_<first>_<second> : fetch, load or store; bare or each page size of the first stage;
       bare or each of the second. 108 bins with Sv57 and Sv57x4
     - A processor may hold a translation of both stages as one, of the smaller of the two pages :
       each access is made through each size of each stage against each of the other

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
- **Two-stage translation.** The trap value registers of a guest page fault (htval, mtval2, the
  guest physical address, and htinst) are not compared with the model : what a fault is, and where,
  is covered from the translation alone. Of the translations of the second stage of the entries of
  the first, only those which fail are covered, as guest_fault_of; the rest are covered in
  ``Memory/PMP`` as the reads of entries. hfence.vvma and hfence.gvma are covered as instructions
  (``ISA/H/hypervisor_fence``) : nothing is covered of what they flush.
- **Svnapot and Svpbmt.** With these (given with --extensions) their bits of an entry are not
  reserved. What they do is not modelled.
- **Misaligned accesses.** A load or store which lies across two pages is translated once, by its
  first byte.
- **The reason for a page fault.** Where an entry is wrong in more than one way, the reason is the
  first which the specification looks for. A processor may find another, and raises the same
  exception.
"""

from avl_riscv_coverage import (
    COVERPACKAGES,
    EXTENSIONS,
    G_SCHEMES,
    GUEST_PAGE_FAULTS,
    PAGE_FAULTS,
    PAGE_SIZES,
    SCHEMES,
    AccessCoverPackage,
    Trace,
    g_schemes,
    modes,
    pmp_count,
    schemes,
)

GROUP = "Memory/Translation"

# The encodings of X, W and R which are a leaf
LEAVES = {0b001: "r", 0b011: "rw", 0b100: "x", 0b101: "rx", 0b111: "rwx"}

PRIVILEGES = ["user_page_from_u", "user_page_from_s_sum", "user_page_from_s", "user_page_fetch_from_s", "supervisor_page_from_s", "supervisor_page_from_u"]

# The reasons for a page fault which are found at a leaf, in the order they are looked for
AT_LEAF = ["permission", "user_page", "supervisor_page", "misaligned_superpage", "accessed", "dirty"]

ACCESSES = ["fetch", "load", "store"]
RESULTS = ["translated", "page_fault", "access_fault"]
CROSS = "accessXmodeXpage_sizeXresult"

# The reasons for a guest page fault which are found at a leaf of the second stage, in the order they are looked for
AT_G_LEAF = ["supervisor_page", "permission", "misaligned_superpage", "accessed", "dirty"]

# An access of a guest : what it is for. A hypervisor load which reads what may be executed (hlvx) needs X
GUEST_ACCESSES = ["fetch", "load", "store", "execute_read"]
GUEST_CROSS = "accessXvs_page_sizeXg_page_size"

GUEST_PRIVILEGES = ["user_page_from_vu", "user_page_from_vs_sum", "user_page_from_vs", "user_page_fetch_from_vs", "supervisor_page_from_vs", "supervisor_page_from_vu"]


def updated(walk) -> str:
    """The end of a bin of A or D which was clear and not a fault : set by the processor, or its write refused"""
    return "update_refused" if walk.update == "refused" else "updated"


def leaf_values(prefix : str, kind : str, walk, fault : str | None, at_leaf : list[str]) -> dict[str, str | None]:
    """The permission, accessed and dirty bits of a leaf against an access, as far as the translation looked"""
    values, pte = {}, walk.pte
    passed = at_leaf if fault is None else at_leaf[:at_leaf.index(fault)]
    values[f"{prefix}permission"] = f"{kind}_{'denied' if fault == 'permission' else 'allowed'}" if "permission" in passed + [fault] else None
    if "misaligned_superpage" in passed:
        values[f"{prefix}accessed"] = "set" if pte & 0x40 else "clear_fault" if fault == "accessed" else f"clear_{updated(walk)}"
    if "accessed" in passed:
        if kind == "store":
            values[f"{prefix}dirty"] = "store_set" if pte & 0x80 else "store_clear_fault" if fault == "dirty" else f"store_clear_{updated(walk)}"
        elif not pte & 0x80:
            values[f"{prefix}dirty"] = "load_clear"
    return values


def ad_bins(svadu : bool, refused : bool) -> tuple[list[str], list[str]]:
    """The bins of accessed and dirty : with SVADU, set by the processor, and where a write can be refused, refused"""
    ends = (["updated"] if svadu else []) + (["update_refused"] if svadu and refused else [])
    return ["set", "clear_fault"] + [f"clear_{e}" for e in ends], ["store_set", "store_clear_fault"] + [f"store_clear_{e}" for e in ends] + ["load_clear"]


class Translation(AccessCoverPackage):

    def __init__(self) -> None:
        super().__init__("Address Translation")

        if not schemes():
            return

        svadu = "SVADU" in EXTENSIONS
        # The write of A and D can be refused by physical memory protection, and in a guest by the second stage
        accessed, dirty = ad_bins(svadu, pmp_count() > 0)
        self.group(f"{GROUP}/access", {
            "translation": ["machine", "bare"] + schemes() + (["two_stage"] if g_schemes() else []),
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
                "accessed": accessed,
                "dirty": dirty,
                "global": ["not_global", "global"],
                "fault": [f for f in PAGE_FAULTS if f != "non_canonical" or scheme != "sv32"],
                "fault_level": [f"level_{i}" for i in range(levels)],
                "address": ["low", "high"] if scheme != "sv32" else [],
                "fetch": ["one_page"] + (["two_pages", "second_page_fault"] if "C" in EXTENSIONS else []),
            })

            self.group(f"{GROUP}/cross/{scheme}", {
                CROSS: [f"{kind}_{mode}_{size}_{result}" for kind in ACCESSES for mode in ("S", "U") for size in PAGE_SIZES[scheme] for result in RESULTS],
            })

        if g_schemes():
            # The sizes of a page and the levels of the largest scheme : those of the others are among them
            largest = max(schemes(), key=lambda s: SCHEMES[s][0])
            sizes, levels = PAGE_SIZES[largest], SCHEMES[largest][0]
            accessed, dirty = ad_bins(svadu, True)
            permissions = [f"{kind}_{result}" for kind in GUEST_ACCESSES for result in ("allowed", "denied")]
            mxr = ["execute_only", "execute_only_vsmxr", "execute_only_mxr"]
            self.group(f"{GROUP}/two_stage", {
                "made_by": ["guest", "hypervisor_load_store"] + (["mprv"] if "U" in modes() else []),
                "access": GUEST_ACCESSES,
                "mode": ["VS", "VU"],
                "schemes": [f"{vs}_{g}" for vs in ["bare"] + schemes() for g in ["bare"] + g_schemes()],
                "result": ["translated", "page_fault", "guest_page_fault", "access_fault"],
                "vs_page_size": sizes,
                "g_page_size": sizes,
                "gpa": ["low", "widened"],
                "vs_permission": permissions,
                "vs_privilege": GUEST_PRIVILEGES,
                "vs_mxr": mxr,
                "vs_accessed": accessed,
                "vs_dirty": dirty,
                "vs_fault": PAGE_FAULTS,
                "vs_fault_level": [f"level_{i}" for i in range(levels)],
                "g_user": ["user_page", "supervisor_page"],
                "g_permission": permissions,
                "g_mxr": mxr,
                "g_accessed": accessed,
                "g_dirty": dirty,
                "guest_fault": GUEST_PAGE_FAULTS,
                "guest_fault_level": [f"level_{i}" for i in range(levels)],
                "guest_fault_of": ["address", "vs_page_table"],
                "execute_read_pmp": ["rx", "r_only", "x_only"] if pmp_count() > 0 else [],
            })
            self.group(f"{GROUP}/cross/two_stage", {
                GUEST_CROSS: [f"{kind}_{vs}_{g}" for kind in ACCESSES for vs in ["bare"] + sizes for g in ["bare"] + sizes],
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

            if access.guest is not None:
                self.sample_guest(access)
                continue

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

            # What the leaf says of the access, as far as the translation looked : each check is made only if those before it
            # passed. A write of A and D which was refused (an access fault) comes after them all
            at_leaf = walk.leaf and (fault is None or fault in AT_LEAF or walk.update == "refused")
            if at_leaf:
                fault = fault if fault in AT_LEAF else None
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
                    values["accessed"] = "set" if pte & 0x40 else "clear_fault" if fault == "accessed" else f"clear_{updated(walk)}"

                if "accessed" in passed:
                    if kind == "store":
                        values["dirty"] = "store_set" if pte & 0x80 else "store_clear_fault" if fault == "dirty" else f"store_clear_{updated(walk)}"
                    elif not pte & 0x80:
                        values["dirty"] = "load_clear"

            if walk.fault is None:
                values["page_size"] = PAGE_SIZES[walk.scheme][walk.level]
                values["global"] = "global" if pte & 0x20 else "not_global"

            self.hit(f"{GROUP}/{walk.scheme}", **values)

            # The size of the page is that of the leaf : a fault found before a leaf has none
            if at_leaf and access.fault in (None, "page_fault", "access_fault"):
                self.hit(f"{GROUP}/cross/{walk.scheme}",
                         **{CROSS: f"{kind}_{access.privilege}_{PAGE_SIZES[walk.scheme][walk.level]}_{access.fault or 'translated'}"})


    def sample_guest(self, access) -> None:
        """An access with virtualisation on : both stages of its translation"""
        guest, kind = access.guest, "execute_read" if access.execute else access.kind
        values = {
            "made_by": access.made_by,
            "access": kind,
            "mode": f"V{access.privilege}",
            "schemes": f"{guest.vs_scheme or 'bare'}_{guest.g_scheme or 'bare'}",
            "result": access.fault or "translated",
        }

        # The first stage, as far as it went : its leaf, or the reason for its page fault
        vs = guest.vs
        if vs is not None and vs.leaf and (vs.fault is None or vs.fault in AT_LEAF or vs.update == "refused"):
            fault = vs.fault if vs.fault in AT_LEAF else None
            values.update(leaf_values("vs_", kind, vs, fault, AT_LEAF))
            passed = AT_LEAF if fault is None else AT_LEAF[:AT_LEAF.index(fault)]
            if access.kind == "load" and vs.pte & 0x8 and not vs.pte & 0x2 and not access.execute:
                values["vs_mxr"] = "execute_only_mxr" if access.mstatus_mxr else "execute_only_vsmxr" if access.mxr else "execute_only"
            if "permission" in passed:
                user = "user_page" if vs.pte & 0x10 else "supervisor_page"
                values["vs_privilege"] = f"{user}_from_v{access.privilege.lower()}"
                if user == "user_page" and access.privilege == "S":
                    values["vs_privilege"] = "user_page_fetch_from_vs" if access.kind == "fetch" else "user_page_from_vs_sum" if access.sum else "user_page_from_vs"
            if vs.fault is None:
                values["vs_page_size"] = PAGE_SIZES[vs.scheme][vs.level]
        if guest.stage == "vs" and vs.fault in PAGE_FAULTS:
            values["vs_fault"] = vs.fault
            values["vs_fault_level"] = f"level_{vs.level}" if vs.level is not None else None

        # The second stage of the address the first gave
        g = guest.g
        if g is not None and g.leaf and (g.fault is None or g.fault in AT_G_LEAF or g.update == "refused"):
            g_fault = g.fault if g.fault in AT_G_LEAF else None
            values.update(leaf_values("g_", kind, g, g_fault, AT_G_LEAF))
            values["g_user"] = "user_page" if g.pte & 0x10 else "supervisor_page"
            if g.fault != "supervisor_page" and access.kind == "load" and g.pte & 0x8 and not g.pte & 0x2 and not access.execute:
                values["g_mxr"] = "execute_only_mxr" if access.mstatus_mxr else "execute_only_vsmxr" if access.mxr else "execute_only"
            if g.fault is None:
                values["g_page_size"] = PAGE_SIZES[g.scheme][g.level]
                values["gpa"] = "widened" if guest.gpa >> (G_SCHEMES[g.scheme][3] - 2) else "low"

        # The load of hlvx needs physical memory protection to permit reading and executing : R and X of the entry which matched
        pmp = access.pmp
        if access.execute and pmp is not None and pmp.entry is not None and not pmp.partial and pmp.policy is None and (pmp.r or pmp.x):
            values["execute_read_pmp"] = "rx" if pmp.r and pmp.x else "r_only" if pmp.r else "x_only"

        # A guest page fault : of which stage's address, and why
        failed = guest.failed
        if guest.stage == "g" and failed is not None and failed.fault in GUEST_PAGE_FAULTS:
            values["guest_fault"] = failed.fault
            values["guest_fault_level"] = f"level_{failed.level}" if failed.level is not None else None
            values["guest_fault_of"] = guest.of

        self.hit(f"{GROUP}/two_stage", **values)

        # The sizes of both pages of an address which was translated
        if access.fault is None and guest.physical is not None:
            vs_size = PAGE_SIZES[vs.scheme][vs.level] if vs is not None else "bare"
            g_size = PAGE_SIZES[g.scheme][g.level] if g is not None else "bare"
            self.hit(f"{GROUP}/cross/two_stage", **{GUEST_CROSS: f"{access.kind}_{vs_size}_{g_size}"})


COVERPACKAGES.append(Translation())
