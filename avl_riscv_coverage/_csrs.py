# Copyright 2025 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : CSRs, their fields and the coverage of them

"""
CSRs, their fields, and coverage of them

A coverage package of CSRs is a list of definitions (:any:`Csr`), each with its fields
(:any:`bit`, :any:`enum`, :any:`number`, :any:`Field`), given to a :any:`CsrCoverPackage`. The
definitions are all there is to write : the covergroups, the descriptions for the report and the
documentation of the package (:any:`csr_plan`) are made from them, so the plan and the coverage
cannot differ.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

import avl

from ._coverage import COVERPACKAGES, CoverPackage, modes, xlen
from ._describe import describe
from ._trace import Trace

# Supervisor CSRs which a guest has a copy of its own of : vsstatus for sstatus ...
_VIRTUAL_COPY_ = ("sstatus", "sie", "stvec", "sscratch", "sepc", "scause", "stval", "sip", "satp", "stimecmp", "stimecmph")

CSR_INSTRUCTIONS = ("csrrw", "csrrs", "csrrc", "csrrwi", "csrrsi", "csrrci")

CSRS: dict[int, str] = {}
"""
The CSRs of the processor which have coverage, by address : each is added as its coverage is made
(:any:`CsrCoverPackage`). An address which is not here is of no CSR of the processor, once the
CSR packages are loaded
"""
"""The instructions which access a CSR by its address"""

_MODE_LEVEL_ = {"U": 0, "S": 1, "M": 3}
# The level a trap to a mode is recorded at : that of the cause CSR. vscause is a hypervisor CSR
_TRAP_LEVEL_ = {**_MODE_LEVEL_, "VS": 2}


def _privilege_(mode : str | None, virtual : bool | None = False) -> int:
    """
    The privilege a mode has of the CSRs. With the hypervisor extension supervisor mode is the
    hypervisor (HS), unless virtualisation is on, and has the hypervisor CSRs.

    :param mode: M, S or U. None is taken as M
    :param virtual: Virtualisation is on
    :return: Level, as bits 9:8 of a CSR address
    """
    if mode == "S" and not virtual and _has_("H"):
        return 2
    return _MODE_LEVEL_.get(mode, 3)
_LEVELS_ = ("user", "supervisor", "hypervisor", "machine")

TOP = -1
"""Position of the most significant bit of a CSR, whatever its width"""


def _has_(requires : str | Iterable[str] | None) -> bool:
    """Does the processor have what a CSR or field requires"""
    from ._elf import EXTENSIONS

    if requires is None:
        return True
    if isinstance(requires, str):
        requires = (requires,)

    def has(name : str) -> bool:
        if name.startswith("!"):
            return not has(name[1:])
        return name == EXTENSIONS.get("base", None) or name in EXTENSIONS

    # Any of them, each of which may be several joined by + : all of those
    return any(all(has(n) for n in r.split("+")) for r in requires)


def _requires_(requires : str | Iterable[str] | None) -> str:
    """What a CSR or field requires, as it is written in the documentation"""
    if requires is None:
        return "All"
    def named(n : str) -> str:
        if n.startswith("!"):
            return f"not {named(n[1:])}"
        return n if len(n) == 1 or n.startswith("RV") else n[0] + n[1:].lower()

    names = (requires,) if isinstance(requires, str) else tuple(requires)
    return " or ".join(" and ".join(named(n) for n in r.split("+")) for r in names)


class Field:

    def __init__(self, name : str, bins : list[str], decode : Callable[[int, int], str | None], about : str,
                 requires : str | Iterable[str] | None = None, where : str = "", msb : int | None = None) -> None:
        """
        Field of a CSR : a coverpoint of its covergroup

        :param name: Name of the field, as the specification writes it (MPP, FS)
        :type name: str
        :param bins: Names of the bins
        :type bins: list[str]
        :param decode: Function of the value of the CSR and its width, returning the name of the bin hit or None
        :type decode: Callable[[int, int], str | None]
        :param about: What the field is, for the report and the documentation
        :type about: str
        :param requires: Extension the processor must have for the field to exist (S, F, RV64), or several, any of which will do.
                         "RV32+ZICNTR" is both of them, and "!C" is a processor without C
        :type requires: str | Iterable[str] | None
        :param where: Position of the field in the CSR, for the documentation
        :type where: str
        :param msb: Most significant bit of the field. A field above the width of the CSR does not exist
        :type msb: int | None
        """
        self.name = name
        self.bins = bins
        self.decode = decode
        self.about = about
        self.requires = requires
        self.where = where
        self.msb = msb

        # A field which is sampled with each trap taken to the level of the CSR, not with the values read and
        # written : a function of the trap (interrupt, code), the value of the CSR if it is known, and its width
        self.trap = None

        # The bins as the documentation lists them : all of them, whatever the processor has
        self.plan = ", ".join(bins)

    def exists(self) -> bool:
        """Does the processor have the field"""
        return _has_(self.requires) and (self.msb is None or self.msb < xlen())


def _position_(position : int, width : int) -> int:
    """Position of a bit in a CSR of a width"""
    return width - 1 if position == TOP else position


def bit(name : str, position : int, about : str, requires : str | Iterable[str] | None = None) -> Field:
    """
    A field of one bit : bins 0 and 1

    :param name: Name of the field
    :param position: Bit of the CSR. :any:`TOP` is its most significant bit
    :param about: What the field is
    :param requires: Extension the field requires
    :return: Field
    """
    where = "the top bit" if position == TOP else f"bit {position}"
    return Field(name, ["0", "1"], lambda v, w: str((v >> _position_(position, w)) & 1), about, requires, where, None if position == TOP else position)


def enum(name : str, msb : int, lsb : int, values : dict[int, str | tuple[str, str]], about : str,
         requires : str | Iterable[str] | None = None, other : str | None = None) -> Field:
    """
    A field with a name for each value : a bin for each

    :param name: Name of the field
    :param msb: Most significant bit
    :param lsb: Least significant bit
    :param values: Name of each value. A value which requires an extension is (name, extension), and has a bin only with it
    :param about: What the field is
    :param requires: Extension the field requires
    :param other: Name of a bin for every value which has no name. None for no such bin
    :return: Field
    """
    names = {}
    for value, named in values.items():
        named, needs = (named, None) if isinstance(named, str) else named
        if _has_(needs):
            names[value] = named
    mask = (1 << (msb - lsb + 1)) - 1
    bins = list(dict.fromkeys(names.values())) + ([other] if other else [])
    where = f"bits {msb}:{lsb}" if msb != lsb else f"bit {msb}"
    field = Field(name, bins, lambda v, w: names.get((v >> lsb) & mask, other), about, requires, where, msb)

    every = [n if isinstance(n, str) else f"{n[0]} ({_requires_(n[1])})" for n in values.values()] + ([other] if other else [])
    field.plan = ", ".join(dict.fromkeys(every))
    return field


def number(name : str, msb : int, lsb : int, about : str, requires : str | Iterable[str] | None = None, ones : bool = False) -> Field:
    """
    A field which holds a number or an address : bins zero and non_zero

    :param name: Name of the field
    :param msb: Most significant bit. :any:`TOP` is that of the CSR
    :param lsb: Least significant bit
    :param about: What the field is
    :param requires: Extension the field requires
    :param ones: The bins are zero, all_ones and other : for a field whose width is found by writing all ones to it
    :return: Field
    """
    def decode(v : int, w : int) -> str:
        mask = (1 << (_position_(msb, w) - lsb + 1)) - 1
        value = (v >> lsb) & mask
        if ones:
            return "zero" if value == 0 else "all_ones" if value == mask else "other"
        return "non_zero" if value else "zero"

    where = ("all of it" if lsb == 0 else f"bit {lsb} and above") if msb == TOP else f"bits {msb}:{lsb}"
    return Field(name, ["zero", "all_ones", "other"] if ones else ["zero", "non_zero"], decode, about, requires, where, None if msb == TOP else msb)


EXCEPTIONS = {
    0: ("instruction_address_misaligned", "!C"), 1: "instruction_access_fault", 2: "illegal_instruction", 3: "breakpoint",
    4: "load_address_misaligned", 5: "load_access_fault", 6: "store_address_misaligned", 7: "store_access_fault",
    8: ("ecall_from_u", "U"), 9: ("ecall_from_s", "S"), 10: ("ecall_from_vs", "H"), 11: "ecall_from_m",
    12: ("instruction_page_fault", "S"), 13: ("load_page_fault", "S"), 15: ("store_page_fault", "S"),
    20: ("instruction_guest_page_fault", "H"), 21: ("load_guest_page_fault", "H"), 22: ("virtual_instruction", "H"),
    23: ("store_guest_page_fault", "H"),
}
"""
Exception codes of the cause CSRs. One which requires an extension is (name, extension). An
instruction address cannot be misaligned where instructions are aligned to two bytes, so that
exception is one of a processor without C.
"""

INTERRUPTS = {
    1: ("supervisor_software", "S"), 2: ("virtual_supervisor_software", "H"), 3: "machine_software",
    5: ("supervisor_timer", "S"), 6: ("virtual_supervisor_timer", "H"), 7: "machine_timer",
    9: ("supervisor_external", "S"), 10: ("virtual_supervisor_external", "H"), 11: "machine_external",
    12: ("supervisor_guest_external", "H"),
}
"""Interrupt codes of the cause CSRs. One which requires an extension is (name, extension)"""


def cause(name : str, exceptions : Iterable[int], interrupts : Iterable[int], about : str) -> Field:
    """
    The field of a cause CSR : a bin for each exception, and for each interrupt (named <interrupt>_interrupt)

    A bin is hit when the trap is taken to the privilege level of the CSR, not when the CSR is
    read or written : a test which writes a cause has not raised it.

    :param name: Name of the field
    :param exceptions: Exception codes the CSR can hold (:any:`EXCEPTIONS`)
    :param interrupts: Interrupt codes the CSR can hold (:any:`INTERRUPTS`)
    :param about: What the field is
    :return: Field
    """
    tables = []
    every = []
    for codes, table, suffix in ((exceptions, EXCEPTIONS, ""), (interrupts, INTERRUPTS, "_interrupt")):
        names = {}
        for code in codes:
            named, needs = (table[code], None) if isinstance(table[code], str) else table[code]
            every.append(f"{named}{suffix}" + (f" ({_requires_(needs)})" if needs else ""))
            if _has_(needs):
                names[code] = f"{named}{suffix}"
        tables.append(names)

    def decode(v : int, w : int) -> str | None:
        return tables[(v >> (w - 1)) & 1].get(v & ((1 << (w - 1)) - 1), None)

    field = Field(name, list(tables[0].values()) + list(tables[1].values()), decode, about, None, "all of it : the top bit is set for an interrupt")
    field.plan = ", ".join(every)
    field.trap = lambda interrupt, code, value, width: tables[int(interrupt)].get(code, None)
    return field


def vector(name : str, about : str) -> Field:
    """
    How each trap taken to the level of a trap vector CSR was vectored : the mode of the CSR (its low
    two bits) as the trap was taken, with whether it was an exception or an interrupt. Bins
    direct_exception, direct_interrupt, vectored_exception and vectored_interrupt.

    Hit as a trap is taken, and only if the trace has seen the CSR written.

    :param name: Name of the coverpoint
    :param about: What it is
    :return: Field
    """
    def taken(interrupt : bool, code : int, value : int | None, width : int) -> str | None:
        if value is None or value & 3 > 1:
            return None
        return ("vectored" if value & 1 else "direct") + ("_interrupt" if interrupt else "_exception")

    field = Field(name, ["direct_exception", "direct_interrupt", "vectored_exception", "vectored_interrupt"], lambda v, w: None, about, None,
                  "the mode, as a trap is taken")
    field.trap = taken
    return field


class Csr:

    def __init__(self, name : str, address : int | dict[int, str], about : str, section : str, fields : list[Field] | None = None,
                 requires : str | Iterable[str] | None = None, view : str | None = None, entries : int = 1, entry : str = "entry{}",
                 any_value : bool = False, denied : tuple[str, str] | None = None) -> None:
        """
        A CSR, or several which are the same but for a number (pmpaddr0 ... pmpaddr15) : a covergroup

        :param name: Name of the CSR, or of the several
        :type name: str
        :param address: Address. For several, the name of each by its address
        :type address: int | dict[int, str]
        :param about: What the CSR is, for the report and the documentation
        :type about: str
        :param section: Section of the specification which defines it
        :type section: str
        :param fields: Fields
        :type fields: list[Field]
        :param requires: Extension the processor must have for the CSR to exist, or several, any of which will do
        :type requires: str | Iterable[str] | None
        :param view: Name of the CSR this one is a view of, with its fields at the same bits (sstatus of mstatus)
        :type view: str | None
        :param entries: Number of entries of the same fields the CSR holds, each of 8 bits (pmpcfg). Each entry is a
                        covergroup of its own, CSR/<group>/<csr>/<entry>, and the accesses are CSR/<group>/<csr>/registers
        :type entries: int
        :param entry: Name of an entry, of its number (pmp{}cfg)
        :type entry: str
        :param any_value: The CSR holds whatever is written to it (mscratch), so a write is never legalised
        :type any_value: bool
        :param denied: A reason an access is illegal other than the privilege of the mode and a write of a read-only
                       CSR, as (name of the bin, what it is) : ("fs_off", "The floating point state is off")
        :type denied: tuple[str, str] | None
        """
        self.name = name
        self.members = address if isinstance(address, dict) else {address: name}
        self.about = about
        self.section = section
        self.fields = fields or []
        self.requires = requires
        self.view = view
        self.entries = entries
        self.entry = entry
        self.any_value = any_value
        self.denied = denied

        first = next(iter(self.members))
        self.read_only = (first >> 10) & 3 == 3
        self.level = (first >> 8) & 3

    def exists(self) -> bool:
        """Does the processor have the CSR"""
        return _has_(self.requires)


_ACCESS_ = "How a CSR instruction accessed the CSR. read : it read the CSR, as all but csrrw and csrrwi with rd of x0 do. "
_WRITTEN_ = "The value a CSR instruction asked the CSR to hold : what was written, or what a set or clear makes of the value read. all_ones " \
            "and zero are how software finds which bits of a CSR can be written."
_DENIED_ = {
    "privilege": "from a mode without the privilege",
    "read_only": "a write, set or clear of a CSR which is read-only",
}


def _denials_(csr : Csr, every : bool = False) -> dict[str, str]:
    """
    The reasons a CSR instruction naming a CSR is illegal, and what each is

    :param csr: CSR
    :param every: Those of any processor, not only of the one covered
    :return: What each reason is, by the name of its bin
    """
    reasons = {}
    if csr.level > 0 and (every or any(_MODE_LEVEL_[m] < csr.level for m in modes())):
        reasons["privilege"] = _DENIED_["privilege"]
    if csr.read_only:
        reasons["read_only"] = _DENIED_["read_only"]
    if csr.denied is not None:
        reasons[csr.denied[0]] = csr.denied[1][0].lower() + csr.denied[1][1:].rstrip(".")
    return reasons


class CsrCoverPackage(CoverPackage):

    def __init__(self, group : str, csrs : list[Csr]) -> None:
        """
        Coverage of a group of CSRs : a covergroup for each, named CSR/<group>/<csr>

        Only the CSRs and fields the processor has are covered. A CSR is sampled when a CSR
        instruction which names it completes or is refused, and when another instruction changes it
        (a trap return mstatus, a floating point instruction fflags). Its coverpoints are

        - register : which of several CSRs, where the covergroup is of several
        - access : read, write, set, clear - how a CSR instruction accessed it
        - mode : the privilege mode it was accessed from, of those which can
        - write : as_written or legalised - whether it holds the value a CSR instruction wrote. Not for
          a view of another CSR, which is logged as the other
        - value_written : zero, all_ones, other - the value a CSR instruction asked it to hold
        - denied : why a CSR instruction which named it was illegal
        - a coverpoint for each field : the values it has been read with and has been given. The
          cause of a trap (:any:`cause`, :any:`vector`) is instead sampled as each trap is taken to the
          level of the CSR

        A CSR of several entries (pmpcfg) has those coverpoints in CSR/<group>/<csr>/registers, and
        its fields in a covergroup for each entry, CSR/<group>/<csr>/<entry>.

        :param group: Name of the group : a level of the hierarchy
        :type group: str
        :param csrs: CSRs
        :type csrs: list[Csr]
        """
        super().__init__(f"CSR {group}")

        self.value = None

        # Address -> (CSR, name), name -> CSR, and the coverpoints of each covergroup : by the name of the CSR, or
        # by (name, entry)
        self.addresses = {}
        self.names = {}
        self.cps = {}

        # The CSRs with a field sampled by a trap, by the level trapped to
        self.causes = {}

        describe("CSR", "The control and status registers : how each was accessed, from which mode, and the values of its fields. A level for the "
                        "unprivileged CSRs and for those of each privilege level.")

        for csr in csrs:
            if not csr.exists():
                continue

            about = f"{csr.about} Specification : {csr.section.replace('*', '')}."
            path = f"CSR/{group}/{csr.name}"
            if csr.entries > 1:
                describe(path, about)
                cg = avl.Covergroup(f"{path}/registers", None)
                describe(cg.name, f"The accesses of the {csr.name} CSRs. The fields are covered for each entry.")
            else:
                cg = avl.Covergroup(path, None)
                describe(cg.name, about)
            cps = self.cps[csr.name] = {}

            for address, name in csr.members.items():
                self.addresses[address] = (csr, name)
                CSRS[address] = name
                self.names[name] = csr

            if len(csr.members) > 1:
                self.point(cg, cps, "register", list(csr.members.values()), "Which of the CSRs was accessed by a CSR instruction.")

            self.point(cg, cps, "access", ["read"] if csr.read_only else ["read", "write", "set", "clear"],
                       _ACCESS_ + ("The CSR is read-only." if csr.read_only else
                                   "write : csrrw or csrrwi. set, clear : csrrs or csrrc, or their immediate forms, with a mask which is not zero."))

            able = [m for m in modes() if _privilege_(m) >= csr.level]
            if len(able) > 1:
                self.point(cg, cps, "mode", able, "The privilege mode a CSR instruction accessed the CSR from, of the modes which can.")

            if not csr.read_only and csr.view is None:
                self.point(cg, cps, "write", ["as_written"] if csr.any_value else ["as_written", "legalised"],
                           "The CSR holds the value a CSR instruction wrote." if csr.any_value else
                           "The CSR holds the value a CSR instruction wrote, or another : a field took a legal value in place of the one written, or "
                           "is read-only.")

            if not csr.read_only:
                self.point(cg, cps, "value_written", ["zero", "all_ones", "other"], _WRITTEN_)

            reasons = _denials_(csr)
            if reasons:
                self.point(cg, cps, "denied", list(reasons), "A CSR instruction which named the CSR was illegal : " +
                           "; ".join(f"{name} - {what}" for name, what in reasons.items()) + ".")

            # The fields : of the CSR, or of each of its entries
            if csr.entries > 1:
                for n in range(len(csr.members) * csr.entries):
                    cg = avl.Covergroup(f"{path}/{csr.entry.format(n)}", None)
                    describe(cg.name, f"Entry {n} of {csr.name} : the values of its fields.")
                    cps = self.cps[(csr.name, n)] = {}
                    for field in csr.fields:
                        if field.exists():
                            self.point(cg, cps, field.name, field.bins, field.about)
            else:
                for field in csr.fields:
                    if field.exists():
                        self.point(cg, cps, field.name, field.bins, field.about)
                        if field.trap is not None:
                            self.causes.setdefault(csr.level, []).append((csr, field))

    def point(self, cg : avl.Covergroup, cps : dict, name : str, bins : list[str], about : str) -> None:
        """Add a coverpoint with a bin for each of a list of names"""
        cp = cg.add_coverpoint(name, lambda: self.value)
        for i, b in enumerate(bins):
            cp.add_bin(b, i)
        cps[name] = {b: (cp.get_child(b), i) for i, b in enumerate(bins)}
        describe(cg.name, about, coverpoint=name)

    def hit(self, key : str | tuple[str, int], name : str, b : str | None) -> None:
        """Hit a bin of a coverpoint of a covergroup - that of a CSR, or of (CSR, entry) - if it has it"""
        # Only the bin named can be hit, so it alone is sampled : sampling the coverpoint would check every bin
        found, self.value = self.cps[key].get(name, {}).get(b, (None, None))
        if found is not None:
            found.sample(self.value)

    def fields(self, csr : Csr, name : str, value : int | None) -> None:
        """
        Sample the fields of a CSR with a value it held

        :param csr: CSR
        :param name: Name of the CSR, of several
        :param value: Value, None if it is not known
        """
        if value is None:
            return
        width = xlen()
        first = list(csr.members.values()).index(name) * csr.entries
        for entry in range(csr.entries):
            key = (csr.name, first + entry) if csr.entries > 1 else csr.name
            for field in csr.fields:
                if field.trap is None:
                    self.hit(key, field.name, field.decode(value >> (8 * entry), width))

    def sample(self, trace : Trace) -> None:
        mnemonic, operands = trace.instr.encoding.mnemonic, trace.instr.operands
        explicit = None

        # The traps taken to reach the instruction : each was taken to a mode
        for interrupt, code, mode in trace.traps:
            # An interrupt of a guest is seen by the guest as that of a supervisor : one less
            if mode == "VS" and interrupt:
                code -= 1
            for csr, field in self.causes.get(_TRAP_LEVEL_.get(mode, None), ()):
                self.hit(csr.name, field.name, field.trap(interrupt, code, trace.state.get(csr.name, None), xlen()))

        if mnemonic in CSR_INSTRUCTIONS:
            csr, name = self.addresses.get(operands["csr"], (None, None))
            # A guest which names a supervisor CSR reaches the virtual supervisor CSR, where there is
            # one (vsstatus for sstatus) : covered as a change of that, below, and not as an access
            # of the supervisor CSR
            if csr is not None and trace.virtual and name in _VIRTUAL_COPY_:
                csr = None
            if csr is not None and trace.committed:
                # A CSR instruction which completed
                explicit = name
                self.access(trace, csr, name)
            elif csr is not None and trace.trap == "illegal_instruction":
                self.hit(csr.name, "denied", self.denial(trace, csr))
            elif csr is not None and trace.trap == "virtual_instruction" and csr.denied is not None and "virtual" in csr.denied[0]:
                # A CSR of the hypervisor named in a virtual mode
                self.hit(csr.name, "denied", csr.denied[0])

        # A CSR changed by another instruction, or another CSR changed by a CSR instruction : a write
        # through a view (sstatus) is logged as, and changes, the CSR it is a view of (mstatus)
        for name, value in trace.csr.items():
            if name != explicit and name in self.names:
                self.fields(self.names[name], name, value)

    def denial(self, trace : Trace, csr : Csr) -> str | None:
        """
        Why a CSR instruction was illegal : the privilege of the mode, a write of a read-only CSR, or
        failing both the reason which the CSR has of its own

        :param trace: Trace element
        :param csr: CSR
        :return: Name of the bin
        """
        mnemonic, operands = trace.instr.encoding.mnemonic, trace.instr.operands
        if _privilege_(trace.mode, trace.virtual) < csr.level:
            return "privilege"
        if csr.read_only and (mnemonic.startswith("csrrw") or operands.get("rs1", operands.get("zimm5", 0)) != 0):
            return "read_only"
        # A reason which is only of a virtual mode is a virtual instruction exception, not this one
        return csr.denied[0] if csr.denied is not None and csr.denied[0] != "virtual" else None

    def access(self, trace : Trace, csr : Csr, name : str) -> None:
        """
        Sample the access of a CSR by a CSR instruction

        :param trace: Trace element
        :param csr: CSR
        :param name: Name of the CSR accessed, of several
        """
        mnemonic, operands = trace.instr.encoding.mnemonic, trace.instr.operands
        mask = (1 << xlen()) - 1

        self.hit(csr.name, "register", name)
        self.hit(csr.name, "mode", trace.mode)

        # Every CSR instruction but csrrw / csrrwi with rd of x0 reads the CSR. The value is known only if written to a register
        old = trace.dst.get("rd", None) if operands["rd"] != 0 else None
        if operands["rd"] != 0 or not mnemonic.startswith("csrrw"):
            self.hit(csr.name, "access", "read")

        # The value written, and the value held after
        operand = trace.src.get("rs1", None) if "rs1" in operands else operands["zimm5"]
        zero = operands.get("rs1", operands.get("zimm5", 0)) == 0
        kind, written = None, None
        if mnemonic.startswith("csrrw"):
            kind, written = "write", operand
        elif not zero:
            kind = "set" if mnemonic.startswith("csrrs") else "clear"
            if old is not None and operand is not None:
                written = old | operand if kind == "set" else old & ~operand

        self.hit(csr.name, "access", kind)
        self.fields(csr, name, old)

        if kind is not None:
            held = trace.csr.get(name, None)

            # A write which is not logged changed nothing : the CSR holds what it did
            if held is None and csr.view is None:
                held = old

            if written is not None:
                self.hit(csr.name, "value_written", "zero" if written & mask == 0 else "all_ones" if written & mask == mask else "other")
                if held is not None:
                    self.hit(csr.name, "write", "as_written" if held & mask == written & mask else "legalised")

            # A view is logged as the CSR it is a view of, with its fields at the same bits
            self.fields(csr, name, held if held is not None or csr.view is None else trace.csr.get(csr.view, None))


def csr_plan(group : str, csrs : list[Csr]) -> str:
    """
    The documentation of the coverage of a group of CSRs : a section for each, with a table of its
    coverpoints, in the form the coverage packages are documented in (:any:`document`)

    Every CSR and field is listed, with what it requires : the documentation is of the plan, not
    of one processor.

    :param group: Name of the group
    :type group: str
    :param csrs: CSRs
    :type csrs: list[Csr]
    :return: reStructuredText
    :rtype: str
    """
    lines = []

    def row(*cells : str) -> None:
        for i, cell in enumerate(cells):
            lines.append(f"   {'* -' if i == 0 else '  -'} {cell}")

    def table() -> None:
        lines.extend(["", ".. list-table::", "   :header-rows: 1", "   :widths: 16 18 28 38", ""])
        row("Coverpoint", "Applies to", "Bins", "Purpose")

    def fields(csr : Csr) -> None:
        for field in csr.fields:
            row(field.name, f"{_requires_(field.requires)}; {field.where}" if field.where else _requires_(field.requires), field.plan, field.about)

    for csr in csrs:
        several = csr.entries > 1
        heading = f"``CSR/{group}/{csr.name}/registers``" if several else f"``CSR/{group}/{csr.name}``"
        members = list(csr.members.values())
        lines += ["", heading, "~" * len(heading), "", csr.about, "", f":Section: {csr.section}"]
        lines += [f":CSRs: {members[0]} ... {members[-1]}" if len(members) > 1 else f":Address: 0x{next(iter(csr.members)):03x}"]
        lines += [f":Requires: {_requires_(csr.requires)}"] if csr.requires else []
        table()

        if len(members) > 1:
            row("register", "All", f"{members[0]} ... {members[-1]}", "Which of the CSRs was accessed")
        row("access", "All", "read" if csr.read_only else "read, write, set, clear",
            "How a CSR instruction accessed it" + (". The CSR is read-only" if csr.read_only else ""))
        if csr.level < 3:
            row("mode", "Processors with more than one mode which can access it", ", ".join(m for m, level in _MODE_LEVEL_.items() if level >= csr.level or (m == "S" and csr.level == 2)),
                "The privilege mode it was accessed from")
        if not csr.read_only and csr.view is None:
            row("write", "All", "as_written" if csr.any_value else "as_written, legalised",
                "It holds the value written" + ("" if csr.any_value else ", or another"))
        if not csr.read_only:
            row("value_written", "All", "zero, all_ones, other", "The value a CSR instruction asked it to hold")
        reasons = _denials_(csr, True)
        if reasons:
            row("denied", "All", ", ".join(reasons), "A CSR instruction which named it was illegal : " + "; ".join(f"{n} - {w}" for n, w in reasons.items()))

        if several:
            first, last = csr.entry.format(0), csr.entry.format(len(members) * csr.entries - 1)
            heading = f"``CSR/{group}/{csr.name}/<entry>``"
            lines += ["", heading, "~" * len(heading), "", f"An entry of {csr.name}, {first} ... {last} : a covergroup for each, with the values of its fields.",
                      "", f":Section: {csr.section}"]
            table()
        fields(csr)

    return "\n".join(lines) + "\n"


def add_csr_coverage(group : str, csrs : list[Csr]) -> None:
    """
    Add the coverage of a group of CSRs to the coverage collected

    :param group: Name of the group
    :type group: str
    :param csrs: CSRs
    :type csrs: list[Csr]
    """
    COVERPACKAGES.append(CsrCoverPackage(group, csrs))


__all__ = [
    "CSR_INSTRUCTIONS",
    "CSRS",
    "TOP",
    "Field",
    "bit",
    "enum",
    "number",
    "cause",
    "vector",
    "EXCEPTIONS",
    "INTERRUPTS",
    "Csr",
    "CsrCoverPackage",
    "csr_plan",
    "add_csr_coverage",
]
