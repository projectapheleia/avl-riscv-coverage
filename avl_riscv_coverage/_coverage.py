from __future__ import annotations

from collections.abc import Callable, Iterable
from fractions import Fraction
from typing import Any

import avl

from ._describe import describe
from ._elf import EXTENSIONS
from ._isa import ISA, Encoding, Operand
from ._trace import Trace

COVERPACKAGES = []
"""
List of all registered CoverPackage classes
"""

class CoverPackage:

    def __init__(self, name : str) -> None:
        """
        Constructor

        :param name: Coverage Package name
        :type name: str
        """
        self.name = name

    def sample(self, trace : Trace) -> None:
        """
        Sample a given trace element

        :param trace: Trace element
        :type trace: Trace
        """
        raise ValueError(f"Unimplemented sample function: {self.name}")


class NamedCoverPackage(CoverPackage):

    def __init__(self, name : str) -> None:
        """
        Covergroups whose coverpoints each have a list of named bins, and are hit by naming one

        :param name: Coverage Package name
        :type name: str
        """
        super().__init__(name)
        self.cgs = {}
        self.values = {}
        # Bin of each name, of each coverpoint, of each covergroup
        self.bins = {}

    def group(self, path : str, points : dict[str, list[str]]) -> avl.Covergroup:
        """
        Add a covergroup

        :param path: Name of the covergroup
        :type path: str
        :param points: Bins of each coverpoint, by its name. A coverpoint with no bins is not made
        :type points: dict[str, list[str]]
        :return: Covergroup
        :rtype: avl.Covergroup
        """
        cg = avl.Covergroup(path, None)
        self.bins[path] = {}
        for point, bins in points.items():
            if not bins:
                continue
            index = {b: i for i, b in enumerate(bins)}
            cp = cg.add_coverpoint(point, lambda point=point, index=index: index.get(self.values.get(point, None), None))
            for b, i in index.items():
                cp.add_bin(b, i)
            self.bins[path][point] = {b: (cp.get_child(b), i) for b, i in index.items()}
        self.cgs[path] = cg
        return cg

    def hit(self, path : str, **values : str | None) -> None:
        """
        Sample a covergroup

        :param path: Name of the covergroup. One which was not made is ignored
        :type path: str
        :param values: Bin hit of each coverpoint, by its name. None, or a name which is not a bin, hits nothing
        """
        # Only the bin named can be hit, so it alone is sampled : sampling the covergroup would check every bin
        self.values = values
        for point, bins in self.bins.get(path, {}).items():
            b, index = bins.get(values.get(point, None), (None, None))
            if b is not None:
                b.sample(index)


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------

SIGNED_CLASSES = ["min", "min_plus_one", "negative", "minus_one", "zero", "one", "positive", "max_minus_one", "max"]
"""Classes of a signed value : the most negative value and the one above it, -1, 0, 1, the most positive value and the
one below it, and the values between"""

UNSIGNED_CLASSES = ["zero", "one", "other", "max_minus_one", "max"]
"""Classes of an unsigned value : 0, 1, all ones and the value below it, and the values between"""

FP_CLASSES = [
    "negative_infinity", "negative_normal", "negative_subnormal", "negative_zero",
    "positive_zero", "positive_subnormal", "positive_normal", "positive_infinity",
    "signaling_nan", "quiet_nan",
]
"""Classes of a floating point value, in the order of the result bits of the classify instructions"""

FP_FLAGS = ["NX", "UF", "OF", "DZ", "NV"]
"""Accrued exception flags, from bit 0 of fflags : inexact, underflow, overflow, divide by zero, invalid operation"""

ROUNDING_MODES = ["rne", "rtz", "rdn", "rup", "rmm"]
"""Rounding modes, from encoding 0"""

FP_PRECISIONS = {"h": 16, "s": 32, "d": 64, "q": 128}
"""Width in bits of each floating point format, by the letter which names it in a mnemonic (fadd.h, fcvt.d.s)"""


def sext(value : int, width : int) -> int:
    """
    Sign extend the low bits of a value

    :param value: Value
    :param width: Number of bits to keep
    :return: Signed value
    """
    value &= (1 << width) - 1
    return value - (1 << width) if value >> (width - 1) else value


def zext(value : int, width : int) -> int:
    """
    Zero extend the low bits of a value

    :param value: Value
    :param width: Number of bits to keep
    :return: Unsigned value
    """
    return value & ((1 << width) - 1)


def value_class(value : int | None, width : int, signed : bool = True) -> str | None:
    """
    Class of the low bits of an integer value (:any:`SIGNED_CLASSES` / :any:`UNSIGNED_CLASSES`)

    :param value: Value, None if it is not known
    :param width: Number of bits to consider
    :param signed: Treat as a two's complement value
    :return: Class, None if the value is not known
    """
    if value is None:
        return None

    if not signed:
        value, top = zext(value, width), (1 << width) - 1
        return "zero" if value == 0 else "one" if value == 1 else "max" if value == top else "max_minus_one" if value == top - 1 else "other"

    # -1, 0 and 1 first : at a width of 2 they are also the extremes
    value, top = sext(value, width), (1 << (width - 1)) - 1
    if value in (-1, 0, 1):
        return ("minus_one", "zero", "one")[value + 1]
    classes = {-top - 1: "min", -top: "min_plus_one", top - 1: "max_minus_one", top: "max"}
    return classes.get(value, "negative" if value < 0 else "positive")


# Order of the extensions in the hierarchy : the base, then the standard extensions in the order of
# the specification, then the rest by name, then the privileged architecture
_EXTENSION_ORDER_ = ["I", "E", "M", "A", "F", "D", "Q", "C", "B", "V"]
_PRIVILEGED_ = ("Machine", "S", "H", "Sv", "Ss", "Sm", "Sd")


def extension_name(extension : str) -> str:
    """
    Name of an extension in the hierarchy of the coverage, from the extension of an encoding
    (``Encoding.extension``)

    Written as the specification writes it (Zicsr, Zba). The machine mode instructions, which belong
    to no extension, are Machine. An instruction which needs two extensions is under the one which
    defines it : the last, or C for a compressed instruction (c.fld is under C, not D).

    :param extension: Extension of an encoding (ZICSR, C_D, SYSTEM)
    :type extension: str
    :return: Name (Zicsr, C, Machine)
    :rtype: str
    """
    parts = extension.split("_")
    name = "C" if parts[0] == "C" else parts[-1]
    if name == "SYSTEM":
        return "Machine"
    return name if len(name) == 1 else name[0] + name[1:].lower()


def extension_order(name : str) -> tuple:
    """
    Sort key of an extension (:any:`extension_name`), for the order of the hierarchy

    :param name: Name of the extension
    :type name: str
    :return: Key
    :rtype: tuple
    """
    if name in _EXTENSION_ORDER_:
        return (0, _EXTENSION_ORDER_.index(name), name)
    return (2 if name.startswith(_PRIVILEGED_) else 1, 0, name)


def address(trace : Trace) -> int | None:
    """
    Address of the memory access of a load or store

    That of the access made or, for one which raised a memory exception, of the access attempted
    (the trap value).

    :param trace: Trace element
    :type trace: Trace
    :return: Address, None if it is not known
    :rtype: int | None
    """
    if trace.mem:
        return trace.mem[0][0]
    if trace.trap is not None and trace.trap.startswith(("load_", "store_")):
        return trace.tval
    return None


def relation(a : int | None, b : int | None) -> str | None:
    """
    Order of two values

    :param a: First value, None if it is not known
    :param b: Second value, None if it is not known
    :return: less, equal or greater. None if either value is not known
    """
    if a is None or b is None:
        return None
    return "less" if a < b else "equal" if a == b else "greater"


def fp_class(value : int | None, width : int, flen : int | None = None, bfloat : bool = False) -> str | None:
    """
    Class of a floating point value (:any:`FP_CLASSES`)

    :param value: Bits of the floating point register, None if it is not known
    :param width: Precision of the value : 16, 32, 64 or 128
    :param flen: Width of the register. If it is wider than the value, the value must be NaN boxed (all
                 upper bits set), otherwise it is not_nan_boxed.
    :param bfloat: The value of 16 bits is a BFloat16 (Zfbfmin) : 8 bits of exponent and 7 of fraction,
                   not those of half precision
    :return: Class, None if the value is not known
    """
    if value is None:
        return None

    if flen is not None and flen > width and (value >> width) != (1 << (flen - width)) - 1:
        return "not_nan_boxed"

    exponent_bits, fraction_bits = (8, 7) if bfloat else {16: (5, 10), 32: (8, 23), 64: (11, 52), 128: (15, 112)}[width]
    value &= (1 << width) - 1
    sign = value >> (width - 1)
    exponent = (value >> fraction_bits) & ((1 << exponent_bits) - 1)
    fraction = value & ((1 << fraction_bits) - 1)

    if exponent == (1 << exponent_bits) - 1:
        if fraction == 0:
            return "negative_infinity" if sign else "positive_infinity"
        return "quiet_nan" if fraction >> (fraction_bits - 1) else "signaling_nan"

    kind = "zero" if (exponent, fraction) == (0, 0) else "subnormal" if exponent == 0 else "normal"
    return f"{'negative' if sign else 'positive'}_{kind}"


# ---------------------------------------------------------------------------
# Bins
# ---------------------------------------------------------------------------

_CSR_PRIVILEGE_ = ["user", "supervisor", "hypervisor", "machine"]

def has_value_bins(operand : Operand, max_bins : int = 64) -> bool:
    """
    Whether :any:`add_operand_bins` gives each legal value of an operand a bin of its own

    :param operand: Operand
    :type operand: Operand
    :param max_bins: Largest number of values to give a bin each
    :type max_bins: int
    :return: True for an operand other than a CSR address with no more than max_bins legal values
    :rtype: bool
    """
    return operand.kind != "csr" and len(operand) <= max_bins


def add_operand_bins(cp : avl.Coverpoint, operand : Operand, max_bins : int = 64) -> None:
    """
    Add the bins for the legal values of an operand to a coverpoint.

    - A register has a bin for each register the operand can select, named after the register.
    - An immediate with no more than max_bins legal values has a bin for each value.
    - Any other immediate has bins for its lowest (min) and highest (max) values and for the
      values between: negative, zero and positive if it is signed, otherwise mid.
    - A CSR address has a bin for each privilege level, read / write and read only (bits 9:8
      and 11:10 of the address).

    The coverpoint must sample the value of :any:`Operand.decode`.

    :param cp: Coverpoint to add the bins to
    :type cp: Coverpoint
    :param operand: Operand
    :type operand: Operand
    :param max_bins: Largest number of values to give a bin each
    :type max_bins: int
    """
    if operand.kind == "csr":
        for p, privilege in enumerate(_CSR_PRIVILEGE_):
            cp.add_bin(f"{privilege}_rw", *[range((a << 10) | (p << 8), ((a << 10) | (p << 8)) + 256) for a in range(3)])
            cp.add_bin(f"{privilege}_ro", range((3 << 10) | (p << 8), ((3 << 10) | (p << 8)) + 256))

    elif has_value_bins(operand, max_bins):
        for v in operand.values():
            cp.add_bin(operand.value_name(v), v)

    else:
        lo, hi, step = operand.min, operand.max, operand.scale
        cp.add_bin("min", lo)
        if operand.signed:
            cp.add_bin("negative", range(lo + step, 0))
            if operand.is_legal(0):
                cp.add_bin("zero", 0)
            cp.add_bin("positive", range(step, hi))
        else:
            cp.add_bin("mid", range(lo + step, hi))
        cp.add_bin("max", hi)


# ---------------------------------------------------------------------------
# Instruction coverage
# ---------------------------------------------------------------------------

class InstructionCoverPackage(CoverPackage):

    def __init__(self, name : str, mnemonics : Iterable[str]) -> None:
        """
        Coverage of a section of the specification : a covergroup for each instruction, named
        ISA/<extension>/<name>/<mnemonic> - beneath the extension the instruction belongs to

        Only the instructions which are part of the ISA have a covergroup. A subclass adds the
        coverpoints of an instruction in :any:`build`, with the methods below. Each takes a function of
        the trace element being sampled, which returns None when the value is not known (the trace has
        no commit log, or the instruction trapped) - then no bin is hit.

        :param name: Name of the section
        :type name: str
        :param mnemonics: Instructions of the group
        :type mnemonics: Iterable[str]
        """
        super().__init__(name)

        self.trace = None
        self.kept = {}
        self.kept_for = None
        self.cgs = {}
        # Covergroup of the registers which were the same, of an instruction which has one (:any:`registers`)
        self.same = {}

        for mnemonic in mnemonics:
            if mnemonic in ISA:
                self.cgs[mnemonic] = avl.Covergroup(self.path(mnemonic), None)
                self.build(mnemonic, ISA[mnemonic], self.cgs[mnemonic])

    def path(self, mnemonic : str) -> str:
        """
        Name of the covergroup of an instruction : its place in the hierarchy of the coverage,
        levels separated by / (a mnemonic can contain a dot)

        :param mnemonic: Instruction
        :return: ISA/<extension>/<name>/<mnemonic>
        """
        return f"ISA/{extension_name(ISA[mnemonic].extension)}/{self.name}/{mnemonic}"

    def build(self, mnemonic : str, enc : Encoding, cg : avl.Covergroup) -> None:
        """
        Add the coverpoints of an instruction

        :param mnemonic: Instruction
        :param enc: Encoding of the instruction
        :param cg: Covergroup of the instruction
        """
        raise ValueError(f"Unimplemented build function: {self.name}")

    def sample(self, trace : Trace) -> None:
        cg = self.cgs.get(trace.instr.encoding.mnemonic, None)
        if cg is not None:
            self.trace = trace
            cg.sample()
            same = self.same.get(trace.instr.encoding.mnemonic, None)
            if same is not None:
                same.sample()

    def kept_value(self, name : str, fn : Callable[[Trace], Any]) -> Any:
        """
        Value of a coverpoint for the trace element being sampled. avl asks for it once for each bin
        of the coverpoint, so it is worked out once and kept until the next sample

        :param name: Coverpoint name
        :param fn: Function of the trace element returning the value
        :return: Value
        """
        if self.kept_for is not self.trace:
            self.kept, self.kept_for = {}, self.trace
        if name not in self.kept:
            self.kept[name] = fn(self.trace)
        return self.kept[name]

    def point(self, cg : avl.Covergroup, name : str, bins : list[str], fn : Callable[[Trace], Any]) -> avl.Coverpoint:
        """
        Add a coverpoint with a bin for each of a list of names

        :param cg: Covergroup
        :param name: Coverpoint name
        :param bins: Bin names
        :param fn: Function of the trace element returning the name of the bin hit, or None
        :return: Coverpoint
        """
        index = {b: i for i, b in enumerate(bins)}
        cp = cg.add_coverpoint(name, lambda: self.kept_value(name, lambda t: index.get(fn(t), None)))
        for b, i in index.items():
            cp.add_bin(b, i)
        return cp

    def flags(self, cg : avl.Covergroup, name : str, bins : list[str], fn : Callable[[Trace], Any], none : str | None = "none") -> avl.Coverpoint:
        """
        Add a coverpoint with a bin for each bit of a value. More than one bin can be hit by a sample.

        :param cg: Covergroup
        :param name: Coverpoint name
        :param bins: Bin name of each bit, from bit 0. A bit without a bin is named None
        :param fn: Function of the trace element returning the value, or None
        :param none: Name of the bin hit when no bit is set, None for no such bin
        :return: Coverpoint
        """
        mask = sum(1 << i for i, b in enumerate(bins) if b is not None)
        cp = cg.add_coverpoint(name, lambda: self.kept_value(name, fn))
        if none is not None:
            cp.add_bin(none, lambda x: (x & mask) == 0)
        for i, b in enumerate(bins):
            if b is not None:
                cp.add_bin(b, lambda x, i=i: (x >> i) & 1 == 1)
        return cp

    def value(self, cg : avl.Covergroup, name : str, width : int, fn : Callable[[Trace], Any], signed : bool = True) -> avl.Coverpoint:
        """
        Add a coverpoint for the class of an integer value (:any:`value_class`)

        :param cg: Covergroup
        :param name: Coverpoint name
        :param width: Width of the value in bits
        :param fn: Function of the trace element returning the value, or None
        :param signed: Treat as a two's complement value
        :return: Coverpoint
        """
        return self.point(cg, name, SIGNED_CLASSES if signed else UNSIGNED_CLASSES, lambda t: value_class(fn(t), width, signed))

    def alignment(self, cg : avl.Covergroup, size : int, name : str = "alignment") -> avl.Coverpoint:
        """
        Add a coverpoint for the alignment of the address of a load or store (:any:`address`) :
        aligned, or its offset from a multiple of the size of the access

        :param cg: Covergroup
        :param size: Size of the access in bytes
        :param name: Coverpoint name
        :return: Coverpoint
        """
        def fn(t : Trace) -> str | None:
            a = address(t)
            return None if a is None else "aligned" if a % size == 0 else f"offset_{a % size}"

        return self.point(cg, name, ["aligned"] + [f"offset_{i}" for i in range(1, size)], fn)

    def registers(self, cg : avl.Covergroup, enc : Encoding, names : list[str], name : str = "registers", group : int = 1,
                  each_register : bool = True) -> avl.Coverpoint | None:
        """
        Add a coverpoint for which of the register operands of an instruction are the same register,
        and one for which register they were.

        Two operands are same or different. Three (a, b, c) are all_different, all_same or have one
        pair the same (a_b, a_c, b_c).

        Which register they were is the coverpoint register of the covergroup
        ISA/<extension>/same_registers/<mnemonic>, made for the instruction : a level of its own,
        beside the operands, as it is coverage of the encoding. <extension> is that of the covergroup
        of the instruction. It has a bin for each case of the
        same register on each register the operands can name : <a>_<b>_<register> for two operands,
        and for three <a>_<b>_<register>, <a>_<c>_<register>, <b>_<c>_<register> and
        all_same_<register>. Its registers are those every operand of the case can name, so a
        compressed operand has eight, and with group only those an instruction which moves a group
        of registers can name.

        :param cg: Covergroup
        :param enc: Encoding
        :param names: Two or three operands. Those the instruction does not have are ignored
        :param name: Coverpoint name
        :param group: Registers the operands name a group of : only a multiple of it is legal (vmv2r.v)
        :param each_register: Make the covergroup of which register they were. Not where the same
                              register is a reserved encoding (cm.mvsa01)
        :return: Coverpoint, None if the instruction has fewer than two of the operands
        """
        names = [n for n in names if n in enc.operands]
        operands = [enc.operands[n] for n in names]

        def common(*indices : int) -> list[int]:
            """Registers every one of the operands can name, in order"""
            values = set(operands[indices[0]].values())
            for i in indices[1:]:
                values &= set(operands[i].values())
            return sorted(v for v in values if v % group == 0)

        def register(value : int) -> str:
            return operands[0].value_name(value)

        def each(bins : list[str], fn : Callable[[Trace], str | None]) -> None:
            """The covergroup of which register they were"""
            if not each_register:
                return
            path = f"{cg.name.rsplit('/', 2)[0]}/same_registers/{enc.mnemonic}"
            self.same[enc.mnemonic] = avl.Covergroup(path, None)
            self.point(self.same[enc.mnemonic], "register", bins, fn)
            describe(path, f"The register which {', '.join(names)} named when they were the same : each case of {name} on each register.", coverpoint="register")

        if len(names) == 2:
            a, b = names
            each([f"{a}_{b}_{register(v)}" for v in common(0, 1)],
                 lambda t: f"{a}_{b}_{register(t.instr.operands[a])}" if t.instr.operands[a] == t.instr.operands[b] else None)
            return self.point(cg, name, ["different", "same"], lambda t: "same" if t.instr.operands[a] == t.instr.operands[b] else "different")

        if len(names) == 3:
            a, b, c = names

            def fn(t : Trace) -> str:
                x, y, z = (t.instr.operands[n] for n in names)
                if x == y == z:
                    return "all_same"
                return f"{a}_{b}" if x == y else f"{a}_{c}" if x == z else f"{b}_{c}" if y == z else "all_different"

            def which(t : Trace) -> str | None:
                case = fn(t)
                if case == "all_different":
                    return None
                # Each case but b_c has a among the registers which are the same
                return f"{case}_{register(t.instr.operands[c if case == f'{b}_{c}' else a])}"

            each([f"{a}_{b}_{register(v)}" for v in common(0, 1)] + [f"{a}_{c}_{register(v)}" for v in common(0, 2)] +
                 [f"{b}_{c}_{register(v)}" for v in common(1, 2)] + [f"all_same_{register(v)}" for v in common(0, 1, 2)], which)
            return self.point(cg, name, ["all_different", f"{a}_{b}", f"{a}_{c}", f"{b}_{c}", "all_same"], fn)

        return None

    def exception(self, cg : avl.Covergroup, causes : list[str], name : str = "exception") -> avl.Coverpoint:
        """
        Add a coverpoint for the outcome of an instruction : none if it completed, otherwise the
        exception it raised

        :param cg: Covergroup
        :param causes: Exceptions the instruction can raise. The load\\_ / store\\_ prefix of the memory
                       exceptions is not given (address_misaligned, access_fault, page_fault)
        :param name: Coverpoint name
        :return: Coverpoint
        """
        def fn(t : Trace) -> str | None:
            if t.committed:
                return "none"
            return None if t.trap is None else t.trap.removeprefix("load_").removeprefix("store_")

        return self.point(cg, name, ["none"] + causes, fn)


class FloatingPointCoverPackage(InstructionCoverPackage):
    """
    Coverage of floating point instructions : an :any:`InstructionCoverPackage` with the coverpoints
    every floating point chapter asks for - the rounding mode, the class of each operand and of the
    result, and the exception flags raised
    """

    def rounding(self, cg : avl.Covergroup, enc : Encoding) -> None:
        """
        Add the coverpoints of the rounding mode of an instruction which has one : rounding_mode, the
        rm field (each static mode, dyn and the reserved encodings), and dynamic_rounding_mode, what frm
        held when it was dyn (each mode and invalid)

        :param cg: Covergroup
        :param enc: Encoding of the instruction
        """
        if "rm" not in enc.operands:
            return
        # By the value of the rm field : 5 and 6 are reserved
        field = ROUNDING_MODES + ["reserved", "reserved", "dyn"]
        self.point(cg, "rounding_mode", ROUNDING_MODES + ["dyn", "reserved"], lambda t: field[t.instr.operands["rm"]])
        self.point(cg, "dynamic_rounding_mode", ROUNDING_MODES + ["invalid"],
                   lambda t: None if t.instr.operands["rm"] != 7 or t.frm is None else ROUNDING_MODES[t.frm] if t.frm < 5 else "invalid")

    def operand_classes(self, cg : avl.Covergroup, enc : Encoding, width : int, cross : bool = False) -> dict[str, avl.Coverpoint]:
        """
        Add a coverpoint for the class of each floating point source of an instruction
        (:any:`fp_class`) : fs1_class, fs2_class, fs3_class. Where the registers are wider than the
        format there is a not_nan_boxed bin. A source in an integer register (Zfinx) is not NaN boxed

        With cross, each pair of the sources is also crossed : fs1_classXfs2_class, and for three
        sources fs1_classXfs3_class and fs2_classXfs3_class. A bin of a cross is the class of each
        source, named "<class of the first>, <class of the second>"

        :param cg: Covergroup
        :param enc: Encoding of the instruction
        :param width: Width of the format of the sources in bits
        :param cross: Cross each pair of the sources
        :return: Coverpoint of each source, by its name
        """
        points = {}
        for name in ("fs1", "fs2", "fs3"):
            if name in enc.operands:
                registers = flen() if enc.operands[name].kind == "f" else None
                points[name] = self.point(cg, f"{name}_class", FP_CLASSES + (["not_nan_boxed"] if registers is not None and registers > width else []),
                                          lambda t, name=name, registers=registers: fp_class(t.src.get(name, None), width, registers))
        if cross:
            names = list(points)
            for i, a in enumerate(names):
                for b in names[i + 1:]:
                    cg.add_covercross(f"{a}_classX{b}_class", points[a], points[b])
        return points

    def result_class(self, cg : avl.Covergroup, width : int, classes : list[str] | None = None) -> None:
        """
        Add a coverpoint for the class of the floating point result of an instruction : result_class

        :param cg: Covergroup
        :param width: Width of the format of the result in bits
        :param classes: Classes the result can be, all of :any:`FP_CLASSES` if not given
        """
        self.point(cg, "result_class", classes or FP_CLASSES, lambda t: fp_class(t.dst.get("fd", None), width))

    def special(self, cg : avl.Covergroup, width : int, boxed : bool = True) -> None:
        """
        Add a coverpoint for the cases a minimum or maximum instruction is defined for : special, which
        is other, opposite_zeros, one_nan or both_nan

        :param cg: Covergroup
        :param width: Width of the format of the sources in bits
        :param boxed: The sources are floating point registers, NaN boxed : not integer registers (Zfinx)
        """
        registers = flen() if boxed else None

        def fn(t : Trace) -> str | None:
            a, b = fp_class(t.src.get("fs1", None), width, registers), fp_class(t.src.get("fs2", None), width, registers)
            if a is None or b is None:
                return None
            nans = sum(1 for c in (a, b) if c.endswith("nan") or c == "not_nan_boxed")
            if nans:
                return "one_nan" if nans == 1 else "both_nan"
            return "opposite_zeros" if {a, b} == {"negative_zero", "positive_zero"} else "other"

        self.point(cg, "special", ["other", "opposite_zeros", "one_nan", "both_nan"], fn)

    def raised(self, cg : avl.Covergroup, mask : int) -> None:
        """
        Add a coverpoint for the accrued exception flags an instruction newly set : flags, with a bin
        for none and for each flag the instruction can raise

        :param cg: Covergroup
        :param mask: Flags the instruction can raise, as bits of fflags
        """
        if mask:
            self.flags(cg, "flags", [f if mask >> i & 1 else None for i, f in enumerate(FP_FLAGS)], lambda t: t.fflags)


# ---------------------------------------------------------------------------
# Vector coverage
# ---------------------------------------------------------------------------

VECTOR_SEWS = [8, 16, 32, 64]
"""Widths of a vector element, in bits"""

VECTOR_LMULS = {"mf8": Fraction(1, 8), "mf4": Fraction(1, 4), "mf2": Fraction(1, 2), "m1": Fraction(1), "m2": Fraction(2), "m4": Fraction(4), "m8": Fraction(8)}
"""Vector register group multipliers, by the name the assembler gives each"""

_VLMUL_ = {0: "m1", 1: "m2", 2: "m4", 3: "m8", 5: "mf8", 6: "mf4", 7: "mf2"}


class VectorType:

    def __init__(self, vtype : int, vl : int, vstart : int, vlen : int) -> None:
        """
        The vector configuration an instruction executes with : vtype decoded, with vl and vstart

        - vill : the type is not one the processor has
        - sew : width of an element in bits
        - lmul : register group multiplier, as a Fraction; lmul_name is its name (mf2, m4)
        - tail_agnostic, mask_agnostic : the policies for tail and inactive elements
        - vl, vstart : as the CSRs hold them
        - vlmax : the number of elements of a register group

        :param vtype: Value of the vtype CSR
        :param vl: Value of the vl CSR
        :param vstart: Value of the vstart CSR
        :param vlen: Width of a vector register in bits
        """
        self.vill = vtype >> (xlen() - 1) & 1 == 1 or (vtype & 0x7) == 4
        self.sew = 8 << ((vtype >> 3) & 0x7)
        self.lmul_name = _VLMUL_.get(vtype & 0x7, None)
        self.lmul = VECTOR_LMULS.get(self.lmul_name, None)
        self.tail_agnostic = vtype >> 6 & 1 == 1
        self.mask_agnostic = vtype >> 7 & 1 == 1
        self.vl = vl
        self.vstart = vstart
        self.vlen = vlen
        self.vlmax = None if self.vill else int(vlen * self.lmul) // self.sew


def vector_type(trace : Trace) -> VectorType | None:
    """
    The vector configuration an instruction executes with

    :param trace: Trace element
    :return: Configuration, None if the trace has not seen vtype and vl written or has no vector register
    """
    if "vtype" not in trace.state or "vl" not in trace.state or not trace.vlen:
        return None
    return VectorType(trace.state["vtype"], trace.state["vl"], trace.state.get("vstart", 0), trace.vlen)


def vector_active(trace : Trace, vt : VectorType) -> list[int]:
    """
    The elements a vector instruction works on : those of the body (from vstart, below vl) which
    the mask does not make inactive

    :param trace: Trace element
    :param vt: Configuration (:any:`vector_type`)
    :return: Element numbers
    """
    body = range(vt.vstart, vt.vl)
    if trace.instr.operands.get("vm", 1) == 1:
        return list(body)
    mask = trace.src.get("v0", 0)
    return [i for i in body if mask >> i & 1]


def vector_elements(value : int | None, width : int, elements : Iterable[int]) -> list[int]:
    """
    Elements of a vector register group

    :param value: Value of the group (src or dst of a :any:`Trace`), None if it is not known
    :param width: Width of an element in bits
    :param elements: Element numbers
    :return: Value of each element, unsigned. Empty if the group is not known
    """
    if value is None:
        return []
    mask = (1 << width) - 1
    return [(value >> (i * width)) & mask for i in elements]


class VectorCoverPackage(InstructionCoverPackage):
    """
    Coverage of vector instructions : an :any:`InstructionCoverPackage` with the coverpoints every
    vector chapter asks for - the configuration an instruction executes with, how it is masked, and
    the values of the elements it works on
    """

    def setting(self, cg : avl.Covergroup, sews : list[int] | None = None, lmuls : list[str] | None = None, tail : bool = True) -> None:
        """
        Add the coverpoints of the configuration an instruction executes with : sew, lmul, vl (zero,
        one, partial or vlmax) and tail (undisturbed or agnostic)

        :param cg: Covergroup
        :param sews: Element widths the instruction can execute with, None for no sew coverpoint
        :param lmuls: Group multipliers it can execute with, None for no lmul coverpoint
        :param tail: Add the tail coverpoint : the instruction writes a vector which has a tail
        """
        def of(fn : Callable[[VectorType], Any]) -> Callable[[Trace], Any]:
            def sampled(t : Trace) -> Any:
                vt = vector_type(t)
                return None if vt is None or vt.vill else fn(vt)
            return sampled

        if sews:
            self.point(cg, "sew", [str(w) for w in sews], of(lambda vt: str(vt.sew)))
        if lmuls:
            self.point(cg, "lmul", lmuls, of(lambda vt: vt.lmul_name))
        self.point(cg, "vl", ["zero", "one", "partial", "vlmax"],
                   of(lambda vt: "zero" if vt.vl == 0 else "vlmax" if vt.vl == vt.vlmax else "one" if vt.vl == 1 else "partial"))
        if tail:
            self.point(cg, "tail", ["undisturbed", "agnostic"], of(lambda vt: "agnostic" if vt.tail_agnostic else "undisturbed"))

    def masking(self, cg : avl.Covergroup, enc : Encoding, inactive : bool = True) -> None:
        """
        Add the coverpoints of the masking of an instruction which can be masked : mask (unmasked, or
        masked with the mask of its body all_set, mixed or all_clear) and inactive (the policy for
        inactive elements when it is masked, undisturbed or agnostic)

        :param cg: Covergroup
        :param enc: Encoding of the instruction
        :param inactive: Add the inactive coverpoint : the instruction writes a vector
        """
        if "vm" not in enc.operands:
            return

        def mask(t : Trace) -> str | None:
            if t.instr.operands["vm"] == 1:
                return "unmasked"
            vt = vector_type(t)
            if vt is None or vt.vill or vt.vl <= vt.vstart or "v0" not in t.src:
                return None
            active = len(vector_active(t, vt))
            return "all_clear" if active == 0 else "all_set" if active == vt.vl - vt.vstart else "mixed"

        def policy(t : Trace) -> str | None:
            vt = vector_type(t)
            if t.instr.operands["vm"] == 1 or vt is None or vt.vill:
                return None
            return "agnostic" if vt.mask_agnostic else "undisturbed"

        self.point(cg, "mask", ["unmasked", "all_set", "mixed", "all_clear"], mask)
        if inactive:
            self.point(cg, "inactive", ["undisturbed", "agnostic"], policy)

    def each(self, cg : avl.Covergroup, name : str, bins : list[str], operand : str, width : Callable[[VectorType], int],
             classify : Callable[[int, int], str | None], result : bool = False, masked : bool = True) -> avl.Coverpoint:
        """
        Add a coverpoint of the elements of a vector operand which an instruction works on. Each
        element is classified, and a sample hits the bin of every class one of them has

        :param cg: Covergroup
        :param name: Coverpoint name
        :param bins: The classes
        :param operand: Operand (vs2, vs1, vd ...)
        :param width: Function of the configuration returning the width of an element of the operand in bits
        :param classify: Function of an element (unsigned) and its width returning its class, or None
        :param result: The operand is the destination : its elements after the instruction
        :param masked: Only the elements the mask leaves active, otherwise all of the body
        :return: Coverpoint
        """
        index = {b: i for i, b in enumerate(bins)}

        def fn(t : Trace) -> int | None:
            vt = vector_type(t)
            value = (t.dst if result else t.src).get(operand, None)
            if vt is None or vt.vill or value is None:
                return None
            w = width(vt)
            hit = 0
            for e in vector_elements(value, w, vector_active(t, vt) if masked else range(vt.vstart, vt.vl)):
                c = classify(e, w)
                if c in index:
                    hit |= 1 << index[c]
            return hit

        return self.flags(cg, name, bins, fn, none=None)


def modes() -> list[str]:
    """
    Privilege modes of the processor : M, S if the S extension is present and U if S or U is.

    As an elf file does not record them, S and U are given with --extensions.

    :return: Modes, most privileged first
    :rtype: list[str]
    """
    return ["M"] + (["S"] if "S" in EXTENSIONS else []) + (["U"] if "U" in EXTENSIONS or "S" in EXTENSIONS else [])


def xlen() -> int:
    """
    Width of the integer registers

    :return: 32 or 64
    :rtype: int
    """
    return 64 if EXTENSIONS.get("base", None) == "RV64" else 32


def flen() -> int | None:
    """
    Width of the floating point registers

    :return: 128 with Q, 64 with D, 32 with F only, None without floating point
    :rtype: int
    """
    return 128 if "Q" in EXTENSIONS else 64 if "D" in EXTENSIONS else 32 if "F" in EXTENSIONS else None


__all__ = [
    "COVERPACKAGES",
    "CoverPackage",
    "NamedCoverPackage",
    "InstructionCoverPackage",
    "FloatingPointCoverPackage",
    "VectorCoverPackage",
    "VectorType",
    "VECTOR_SEWS",
    "VECTOR_LMULS",
    "vector_type",
    "vector_active",
    "vector_elements",
    "SIGNED_CLASSES",
    "UNSIGNED_CLASSES",
    "FP_CLASSES",
    "FP_FLAGS",
    "ROUNDING_MODES",
    "FP_PRECISIONS",
    "add_operand_bins",
    "has_value_bins",
    "sext",
    "zext",
    "value_class",
    "relation",
    "address",
    "extension_name",
    "extension_order",
    "fp_class",
    "modes",
    "xlen",
    "flen",
]
