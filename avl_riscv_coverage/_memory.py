"""
Memory protection and address translation

A trace gives the address of each access, and whether it raised an exception. It does not say which
PMP entry matched it, which page table entries were read to translate it, or why it was refused :
those are worked out here, from the CSRs as the trace has seen them written and from the contents of
memory, which is followed from the elf file through every store.

The result is an :any:`Access` for every fetch, load and store, held by the trace element
(:any:`Trace`, ``accesses``). What the model expects of an access is compared with what the trace
says happened : an access they disagree about is marked (``known`` is False), and is not covered.
"""

from __future__ import annotations

import functools
import os
from collections.abc import Callable

from ._coverage import NamedCoverPackage, xlen

PAGE = 4096

SCHEMES = {
    # name : levels, bits of the address translated by each, bytes of an entry, bits of a virtual address
    "sv32": (2, 10, 4, 32),
    "sv39": (3, 9, 8, 39),
    "sv48": (4, 9, 8, 48),
    "sv57": (5, 9, 8, 57),
}
"""The translation schemes : levels, bits of each index, size of a page table entry and width of a virtual address"""

_SATP_MODES_ = {8: "sv39", 9: "sv48", 10: "sv57"}

PAGE_SIZES = {"sv32": ["4K", "4M"], "sv39": ["4K", "2M", "1G"], "sv48": ["4K", "2M", "1G", "512G"], "sv57": ["4K", "2M", "1G", "512G", "256T"]}
"""The size of the page mapped by a leaf at each level of a scheme, from level 0"""

PAGE_FAULTS = ["non_canonical", "invalid", "reserved", "no_leaf", "permission", "user_page", "supervisor_page", "misaligned_superpage", "accessed", "dirty"]
"""
Why a translation raises a page fault, in the order they are looked for

- non_canonical : the bits of the address above those translated are not copies of the highest translated
- invalid : an entry is not valid (V is clear)
- reserved : an entry is writable but not readable, has a reserved bit set, or points to the next level with D, A or U set
- no_leaf : the entry of the last level points to another level
- permission : the page does not permit the access (R, W, X, and MXR for a load)
- user_page : a page of user mode, accessed from supervisor mode without SUM, or executed from it
- supervisor_page : a page of supervisor mode, accessed from user mode
- misaligned_superpage : a leaf above the last level, whose low address bits are not zero
- accessed : the page has not been accessed (A is clear), and the entry is not updated
- dirty : the page is stored to and is not dirty (D is clear), and the entry is not updated
"""

MML_PERMISSIONS = {
    #  L R W X     machine   supervisor and user
    0b0000: ("",    ""),
    0b0001: ("",    "x"),
    0b0010: ("rw",  "r"),      # Shared data : read and write for machine mode, read only below
    0b0011: ("rw",  "rw"),     # Shared data
    0b0100: ("",    "r"),
    0b0101: ("",    "rx"),
    0b0110: ("",    "rw"),
    0b0111: ("",    "rwx"),
    0b1000: ("",    ""),       # Locked and inaccessible
    0b1001: ("x",   ""),
    0b1010: ("x",   "x"),      # Shared code : execute only
    0b1011: ("rx",  "x"),      # Shared code
    0b1100: ("r",   ""),
    0b1101: ("rx",  ""),
    0b1110: ("rw",  ""),
    0b1111: ("r",   "r"),      # Shared read only
}
"""
What an entry permits while mseccfg.MML is set (Smepmp, *Machine Mode Lockdown*), by its L, R, W and X
bits : r, w and x for machine mode, and for supervisor and user mode. An entry which is not locked is a
rule of supervisor and user mode, one which is locked a rule of machine mode, and W without R makes a
region shared by both
"""

PMP_RULES = ["m_no_match", "m_unlocked", "m_locked_permitted", "m_locked_denied", "su_no_match", "su_permitted", "su_denied", "partial"]
"""
How physical memory protection decides an access

- m_no_match : machine mode, no entry matches : allowed
- m_unlocked : machine mode, the entry is not locked : allowed, whatever it permits
- m_locked_permitted, m_locked_denied : machine mode, the entry is locked and so applies to it
- su_no_match : supervisor or user mode, no entry matches : refused
- su_permitted, su_denied : supervisor or user mode, as the entry permits
- partial : the entry matches some bytes of the access and not others : refused, in any mode
"""

_PRIVILEGES_ = {0: "U", 1: "S", 3: "M"}

V, R, W, X, U, G, A, D = (1 << i for i in range(8))


@functools.cache
def pmp_count() -> int:
    """
    The number of PMP entries covered : 16, or as the environment variable AVL_RISCV_PMP_ENTRIES gives
    (0, or 8 to 64). It is not something an elf file records. Read once, on the first call.

    :return: Number of entries
    :rtype: int
    """
    count = int(os.environ.get("AVL_RISCV_PMP_ENTRIES", 16))
    return 0 if count <= 0 else min(64, max(8, count // 8 * 8))


class AccessCoverPackage(NamedCoverPackage):
    """
    Coverage of the accesses to memory (:any:`Access`) : covergroups whose coverpoints each have a
    list of named bins, and are hit by naming one (:any:`NamedCoverPackage`)
    """


def _has_(extension : str) -> bool:
    from ._elf import EXTENSIONS
    return extension in EXTENSIONS


def schemes() -> list[str]:
    """
    The translation schemes of the processor : none without supervisor mode, sv32 in RV32, and in
    RV64 sv39, sv48 and sv57 - or those of them given with --extensions (SV39 SV48 SV57), as an elf
    file does not record which a processor has.

    :return: Schemes
    :rtype: list[str]
    """
    if not _has_("S"):
        return []
    if xlen() == 32:
        return ["sv32"]
    given = [s for s in ("sv39", "sv48", "sv57") if _has_(s.upper())]
    return given or ["sv39", "sv48", "sv57"]


def pmp_regions(state : dict[str, int]) -> list[tuple[int, str, int, int, int]]:
    """
    The regions of the PMP entries which are on

    :param state: CSRs, by name (:any:`Trace`, ``state``). One which is not there is zero
    :type state: dict[str, int]
    :return: (entry, address matching - tor, na4 or napot, configuration, first address, address after the last)
    :rtype: list[tuple]
    """
    regions = []
    per = xlen() // 8
    count = pmp_count()
    # Every pmpcfg holding an entry (0, 1, 2 ... on RV32; 0, 2, 4 ... on RV64) is zero, so no entry is on : the usual case,
    # checked first as every access asks
    if not any(state.get(f"pmpcfg{n}", 0) for n in range(0, count // 4, per // 4)):
        return regions
    previous = 0
    for i in range(count):
        cfg = (state.get(f"pmpcfg{i // per * (per // 4)}", 0) >> (8 * (i % per))) & 0xff
        address = state.get(f"pmpaddr{i}", 0)
        matching = (cfg >> 3) & 3
        if matching == 1:
            regions.append((i, "tor", cfg, previous << 2, address << 2))
        elif matching == 2:
            regions.append((i, "na4", cfg, address << 2, (address << 2) + 4))
        elif matching == 3:
            ones = 0
            while (address >> ones) & 1 and ones < 64:
                ones += 1
            base = (address >> (ones + 1)) << (ones + 3)
            regions.append((i, "napot", cfg, base, base + (1 << (ones + 3))))
        previous = address
    return regions


class Pmp:
    """
    How physical memory protection decided an access to physical memory

    - kind : fetch, load, store or page_table (the read of a page table entry)
    - mode : the privilege the access was made with (M, S or U)
    - address, size : the physical memory accessed
    - entry : the entry which decided - the lowest numbered to match any byte. None if none matches
    - matching : how the entry matches (tor, na4 or napot)
    - r, w, x, locked : what the entry permits, and whether it is locked
    - base, top : the region of the entry : its first address, and the address after its last
    - partial : the entry matches some bytes of the access and not others
    - others : an entry of lower priority also matches
    - position : where the access lies. In the region which matched : whole (all of it), first (from its
      first byte), last (to its last byte) or inside. With no match : below (it ends where a region
      begins) or above (it begins where a region ends), otherwise None
    - rule : how the access was decided (:any:`PMP_RULES`). None while mseccfg.MML or MMWP is set
    - policy : which of mseccfg.MML and MMWP (Smepmp) were set : mml, mmwp or mml_mmwp. None for neither
    - lrwx : the L, R, W and X bits of the entry which matched, as an index of :any:`MML_PERMISSIONS`
    - allowed : the access is permitted
    """

    def __init__(self, kind : str, mode : str, address : int, size : int) -> None:
        self.kind = kind
        self.mode = mode
        self.address = address
        self.size = size
        self.entry = None
        self.matching = None
        self.r = self.w = self.x = self.locked = False
        self.base = self.top = None
        self.partial = False
        self.others = False
        self.position = None
        self.rule = None
        self.policy = None
        self.lrwx = None
        self.allowed = True


def pmp_check(state : dict[str, int], kind : str, mode : str, address : int, size : int) -> Pmp | None:
    """
    Check an access to physical memory against the PMP entries (Privileged Architecture, *Physical
    Memory Protection* : *Priority and Matching Logic*)

    With Smepmp, mseccfg changes the rules (*Machine Mode Lockdown*, *Machine Mode Whitelist Policy*).
    With MMWP set, machine mode is refused memory which no entry matches. With MML set, it may not
    execute it, and an entry which matches permits what :any:`MML_PERMISSIONS` gives.

    :param state: CSRs, by name (:any:`Trace`, ``state``)
    :type state: dict[str, int]
    :param kind: fetch, load, store or page_table
    :type kind: str
    :param mode: Privilege the access is made with (M, S or U)
    :type mode: str
    :param address: Physical address
    :type address: int
    :param size: Bytes accessed
    :type size: int
    :return: How it was decided. None if there is no PMP
    :rtype: Pmp | None
    """
    if pmp_count() == 0:
        return None

    pmp = Pmp(kind, mode, address, size)
    end = address + size
    mseccfg = state.get("mseccfg", 0)
    mml, mmwp = bool(mseccfg & 1), bool(mseccfg & 2)
    pmp.policy = "mml_mmwp" if mml and mmwp else "mml" if mml else "mmwp" if mmwp else None

    regions = pmp_regions(state)
    matches = [r for r in regions if min(end, r[4]) > max(address, r[3])]

    if not matches:
        if pmp.policy is None:
            pmp.rule = "m_no_match" if mode == "M" else "su_no_match"
        pmp.allowed = mode == "M" and not mmwp and not (mml and kind == "fetch")
        pmp.position = "below" if any(r[3] == end for r in regions) else "above" if any(r[4] == address for r in regions) else None
        return pmp

    pmp.entry, pmp.matching, cfg, pmp.base, pmp.top = matches[0]
    pmp.r, pmp.w, pmp.x, pmp.locked = bool(cfg & 1), bool(cfg & 2), bool(cfg & 4), bool(cfg & 0x80)
    pmp.lrwx = pmp.locked << 3 | pmp.r << 2 | pmp.w << 1 | pmp.x
    pmp.others = len(matches) > 1
    pmp.partial = address < pmp.base or end > pmp.top

    if pmp.partial:
        pmp.rule = "partial" if pmp.policy is None else None
        pmp.allowed = False
        return pmp

    first, last = address == pmp.base, end == pmp.top
    pmp.position = "whole" if first and last else "first" if first else "last" if last else "inside"

    permitted = {"fetch": pmp.x, "load": pmp.r, "page_table": pmp.r, "store": pmp.w}[kind]
    if mml:
        letter = {"fetch": "x", "load": "r", "page_table": "r", "store": "w"}[kind]
        pmp.allowed = letter in MML_PERMISSIONS[pmp.lrwx][0 if mode == "M" else 1]
    elif mode != "M":
        pmp.rule, pmp.allowed = ("su_permitted" if permitted else "su_denied"), permitted
    elif pmp.locked:
        pmp.rule, pmp.allowed = ("m_locked_permitted" if permitted else "m_locked_denied"), permitted
    else:
        pmp.rule = "m_unlocked"
    # MMWP alone leaves what an entry which matches permits as it was, but the rules are named without it
    if mmwp and not mml:
        pmp.rule = None
    return pmp


class Walk:
    """
    The translation of a virtual address

    - scheme : sv32, sv39, sv48 or sv57
    - entries : the page table entries read, as (physical address, value, level), from the root
    - checks : the PMP check (:any:`Pmp`) of the read of each
    - level : the level of the last entry read. 0 is the last level, whose leaves are 4K pages
    - pte : the last entry read : the leaf, or the entry which stopped the translation. None if none was
    - fault : why the translation raised a page fault (:any:`PAGE_FAULTS`), or pte_access if an entry
      could not be read (an access fault). None if the address was translated
    - physical : the physical address, None if there was a fault
    - updated : the bits the translation set in the leaf (accessed, dirty)
    """

    def __init__(self, scheme : str) -> None:
        self.scheme = scheme
        self.entries = []
        self.checks = []
        self.level = None
        self.pte = None
        self.fault = None
        self.physical = None
        self.updated = (False, False)

    @property
    def leaf(self) -> bool:
        """The last entry read is a leaf : valid, and readable or executable"""
        return self.pte is not None and bool(self.pte & V) and bool(self.pte & (R | X))


def scheme_of(state : dict[str, int]) -> str | None:
    """
    The translation scheme satp selects

    :param state: CSRs, by name
    :type state: dict[str, int]
    :return: Scheme, None for no translation (bare)
    :rtype: str | None
    """
    satp = state.get("satp", 0)
    if xlen() == 32:
        return "sv32" if satp >> 31 else None
    return _SATP_MODES_.get(satp >> 60, None)


def translate(state : dict[str, int], kind : str, mode : str, address : int, read : Callable[[int, int], int],
              write : Callable[[int, int, int], None] | None = None) -> Walk | None:
    """
    Translate a virtual address (Privileged Architecture, *Sv32: Page-Based 32-bit Virtual-Memory
    Systems* : *Virtual Address Translation Process*)

    :param state: CSRs, by name (:any:`Trace`, ``state``)
    :type state: dict[str, int]
    :param kind: fetch, load or store
    :type kind: str
    :param mode: Privilege the access is made with : S or U
    :type mode: str
    :param address: Virtual address
    :type address: int
    :param read: Function of (address, size) which reads physical memory
    :type read: Callable
    :param write: Function of (address, size, value) which writes physical memory, used where the
                  accessed and dirty bits are updated (menvcfg.ADUE). None to leave memory as it is
    :type write: Callable | None
    :return: The translation, None if satp selects none
    :rtype: Walk | None
    """
    scheme = scheme_of(state)
    if scheme is None:
        return None

    levels, bits, size, width = SCHEMES[scheme]
    register_width = xlen()
    mstatus = state.get("mstatus", 0)
    walk = Walk(scheme)

    # The bits above the virtual address must be copies of its highest bit
    if width < register_width:
        upper = address >> (width - 1)
        if upper not in (0, (1 << (register_width - width + 1)) - 1):
            walk.fault = "non_canonical"
            return walk

    ppn_mask = (1 << 22) - 1 if scheme == "sv32" else (1 << 44) - 1
    # Bits 63:54 of an entry are reserved without the extensions which define them
    reserved = 0 if scheme == "sv32" else (0x3ff << 54) & ~((1 << 63 if _has_("SVNAPOT") else 0) | (3 << 61 if _has_("SVPBMT") else 0))
    table = (state.get("satp", 0) & ppn_mask) * PAGE

    for level in reversed(range(levels)):
        entry = table + ((address >> (12 + bits * level)) & ((1 << bits) - 1)) * size

        check = pmp_check(state, "page_table", "S", entry, size)
        if check is not None:
            walk.checks.append(check)
            if not check.allowed:
                walk.level, walk.fault = level, "pte_access"
                return walk

        pte = read(entry, size)
        walk.entries.append((entry, pte, level))
        walk.level, walk.pte = level, pte

        if not pte & V:
            walk.fault = "invalid"
        elif (pte & W and not pte & R) or pte & reserved:
            walk.fault = "reserved"
        elif not pte & (R | X):
            # A pointer to the next level
            if pte & (D | A | U):
                walk.fault = "reserved"
            elif level == 0:
                walk.fault = "no_leaf"
            else:
                table = ((pte >> 10) & ppn_mask) * PAGE
                continue
        if walk.fault is not None:
            return walk

        # A leaf
        mxr = bool(mstatus & (1 << 19))
        permitted = {"fetch": pte & X, "load": pte & R or (mxr and pte & X), "store": pte & R and pte & W}[kind]
        ppn = (pte >> 10) & ppn_mask
        adue = (state.get("menvcfg", 0) >> 61) & 1 if register_width == 64 else (state.get("menvcfgh", 0) >> 29) & 1

        if not permitted:
            walk.fault = "permission"
        elif pte & U and mode == "S" and (kind == "fetch" or not mstatus & (1 << 18)):
            walk.fault = "user_page"
        elif not pte & U and mode == "U":
            walk.fault = "supervisor_page"
        elif ppn & ((1 << (bits * level)) - 1):
            walk.fault = "misaligned_superpage"
        elif not pte & A and not adue:
            walk.fault = "accessed"
        elif kind == "store" and not pte & D and not adue:
            walk.fault = "dirty"
        if walk.fault is not None:
            return walk

        # The accessed and dirty bits, set by the translation
        update = pte | A | (D if kind == "store" else 0)
        if update != pte:
            walk.updated = (not pte & A, kind == "store" and not pte & D)
            if write is not None:
                write(entry, size, update)

        offset = address & ((1 << (12 + bits * level)) - 1)
        walk.physical = (ppn >> (bits * level) << (12 + bits * level)) | offset
        return walk

    return walk


class Access:
    """
    An access to memory : the fetch of an instruction, a load or a store

    - kind : fetch, load or store
    - address, size : the address as the instruction gives it (virtual, where it is translated), and the
      bytes accessed
    - mode : the privilege mode of the instruction (M, S or U)
    - privilege : the privilege the access is made with. That of the instruction, or for a load or store
      of machine mode with mstatus.MPRV set, the mode held in mstatus.MPP
    - mprv : the access is of machine mode, with mstatus.MPRV set
    - translation : machine (the access has the privilege of machine mode, and is not translated), bare
      (satp selects no translation) or the scheme (sv32, sv39, sv48, sv57). two_stage for an access
      made with virtualisation on, which is not modelled : nothing more is known of it
    - walk : the translation (:any:`Walk`), None if there was none
    - sum, mxr : mstatus.SUM and mstatus.MXR, as the access was made
    - physical : the physical address, None if the translation raised a fault
    - pmp : the PMP check (:any:`Pmp`) of the physical memory, None if it was not reached or there is none
    - part : for a fetch. whole, or for an instruction of four bytes which lies across two pages,
      first_half and second_half : each is translated
    - fault : page_fault or access_fault if the trace says the access raised one, otherwise None
    - expected : the same, as the model expects
    - known : the two agree. Where they do not - a CSR holds a value from reset which the trace has not
      seen, the processor has protection which is not modelled - nothing can be said of why
    """

    def __init__(self, kind : str, address : int, size : int, mode : str) -> None:
        self.kind = kind
        self.address = address
        self.size = size
        self.mode = mode
        self.privilege = mode
        self.mprv = False
        self.translation = "machine"
        self.walk = None
        self.sum = self.mxr = False
        self.physical = None
        self.pmp = None
        self.part = "whole"
        self.fault = None
        self.expected = None
        self.known = True

    @property
    def checks(self) -> list[Pmp]:
        """Every PMP check made for the access : of the page table entries read, then of the memory itself"""
        return (self.walk.checks if self.walk is not None else []) + ([self.pmp] if self.pmp is not None else [])

    def __repr__(self) -> str:
        return f"Access({self.kind} {self.address:#x} {self.size} {self.mode} as {self.privilege} {self.translation} fault={self.fault} expected={self.expected})"


def access(state : dict[str, int], kind : str, address : int, size : int, mode : str, fault : str | None, read : Callable[[int, int], int],
           write : Callable[[int, int, int], None] | None = None, virtual : bool = False) -> Access:
    """
    Work out how an access was translated and protected

    :param state: CSRs before the instruction, by name (:any:`Trace`, ``state``)
    :type state: dict[str, int]
    :param kind: fetch, load or store
    :type kind: str
    :param address: Address, as the instruction gives it
    :type address: int
    :param size: Bytes accessed
    :type size: int
    :param mode: Privilege mode of the instruction (M, S or U)
    :type mode: str
    :param fault: page_fault or access_fault if the access raised one, otherwise None
    :type fault: str | None
    :param read: Function of (address, size) which reads physical memory
    :type read: Callable
    :param write: Function of (address, size, value) which writes physical memory, None to leave it
    :type write: Callable | None
    :param virtual: The access is made with virtualisation on : by a virtual mode, a hypervisor load or
                    store, or machine mode with mstatus.MPRV and MPV set
    :type virtual: bool
    :return: The access
    :rtype: Access
    """
    mstatus = state.get("mstatus", 0)
    a = Access(kind, address, size, mode)
    a.fault = fault
    a.sum, a.mxr = bool(mstatus & (1 << 18)), bool(mstatus & (1 << 19))

    # Two stage translation is not modelled
    if virtual:
        a.translation = "two_stage"
        a.known = False
        return a

    # MPRV : the loads and stores of machine mode are made as the mode of MPP
    if kind != "fetch" and mode == "M" and mstatus & (1 << 17):
        a.mprv = True
        a.privilege = _PRIVILEGES_.get((mstatus >> 11) & 3, "M")

    a.physical = address
    if a.privilege != "M":
        # A fault is not allowed to change memory : the bits are only set by an access which is made
        a.walk = translate(state, kind, a.privilege, address, read, write if fault is None else None)
        a.translation = "bare" if a.walk is None else a.walk.scheme
        if a.walk is not None:
            a.physical = a.walk.physical
            if a.walk.fault is not None:
                a.expected = "access_fault" if a.walk.fault == "pte_access" else "page_fault"

    if a.physical is not None:
        a.pmp = pmp_check(state, kind, a.privilege, a.physical, size)
        if a.pmp is not None and not a.pmp.allowed:
            a.expected = "access_fault"

    a.known = a.expected == a.fault
    return a


__all__ = [
    "PAGE",
    "SCHEMES",
    "PAGE_SIZES",
    "PAGE_FAULTS",
    "PMP_RULES",
    "MML_PERMISSIONS",
    "pmp_count",
    "schemes",
    "pmp_regions",
    "Pmp",
    "pmp_check",
    "Walk",
    "scheme_of",
    "translate",
    "Access",
    "access",
    "AccessCoverPackage",
]
