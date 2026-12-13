# Copyright 2025 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : a test which hits the bins a coverage report shows as missed

"""
Coverage closure : from a coverage report to the test which completes it

``avl-riscv-coverage-generate`` reads one or more coverage.json files, merged, and writes an
assembly file with a snippet for each bin which was not hit. Run the file as another test and merge
its coverage with that of the tests before it.

The ISA is taken from the report : the extensions are its levels (``ISA/M``, ``ISA/Zba``), the base
is RV64 if it has an instruction only RV64 has, and the privilege modes are those it has a coverpoint
for. Nothing else is needed - not the elf file, nor the trace.

Snippets
--------

There is one snippet for each missing bin, and no attempt to share them : a snippet is the least
which hits its bin, and can be read, moved to a directed test or deleted on its own. It starts with
the bin it is for::

    # ISA/I/operands/add : rd : t3
        .insn   4, 0x00b50e33               # add rd=t3 rs1=a0 rs2=a1

The instruction a snippet is for is written as its encoding (``.insn``), so it is exactly what was
asked for - a HINT or a reserved encoding included - and needs nothing of the assembler but the
base. What it decodes to is in the comment. The instructions which set it up are ordinary assembly.

A snippet relies on nothing before it, and leaves nothing for what follows : it loads every register
the instruction needs, a load or store is given an address in the data of the test, a branch is not
taken unless the bin needs it to be, and a jump lands on the instruction after it.

The test
--------

The file defines one function (``main``, or ``--entry``) and its trap handler. It is called in
machine mode, keeps the registers a function must and returns 0, so it is linked with the startup
code of any other test. Each snippet is run in the mode its bin needs : machine mode first, then
supervisor and user mode.

An instruction which traps is stepped over by the handler, so an instruction the processor does not
have, or which is not legal in the mode, does not stop the test.

Generators
----------

A generator is a function which writes the snippet for the bins of the covergroups it names::

    from avl_riscv_coverage import generator

    @generator(r"ISA/(?P<extension>[^/]+)/branches")
    def branches(g, target, extension):
        if target.point == "taken":
            return g.execute("beq", taken=target.bin == "taken")

Those for the coverage provided with the tool are here. Others are loaded from the python files of
the directories given with ``--generators``, as coverage packages are with ``--packages``, and are
tried first. A bin no generator has a snippet for is reported, and left out of the test.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

from . import _elf, _isa
from ._isa import F_REGS, ISA, X_REGS, Encoding, Operand, extract_isa, prune_isa
from ._types import access_size, instruction_type, register_operands

GENERATORS : list[tuple[re.Pattern, Callable]] = []
"""Generators, as (pattern of the covergroups, function). The first which returns a snippet for a bin is used"""

_REG_NAMES_ = {"x": X_REGS, "f": F_REGS}

# Registers a snippet uses for itself. All are registers of RV32E, and of the compressed instructions
_TEMPORARIES_ = (5, 6, 7, 10, 11, 12, 13, 14, 15)

# Registers an instruction is given where the bin does not say : a0-a5, then the temporaries
_PREFERRED_ = (10, 11, 12, 13, 14, 15, 5, 6, 7, 28, 29, 30, 31)

# Data of the test : loads and stores are made to the middle of it, so any offset of an instruction stays inside
_DATA_SIZE_ = 8192
_DATA_MIDDLE_ = 4096

# A harmless CSR of each class of address (privilege level, read / write or read only). One the
# processor does not have, or which may not be written, raises an illegal instruction exception
_CSR_ADDRESS_ = {
    "user_rw": 0x001,           # fflags
    "user_ro": 0xc00,           # cycle
    "supervisor_rw": 0x140,     # sscratch
    "supervisor_ro": 0xd00,     # not defined
    "hypervisor_rw": 0x240,     # vsscratch
    "hypervisor_ro": 0xe12,     # hgeip
    "machine_rw": 0x343,        # mtval
    "machine_ro": 0xf11,        # mvendorid
}

_MODE_NUMBER_ = {"U": 0, "S": 1, "M": 3}

# An address with no memory, nor a device. The page table of the test has no page there
_NO_MEMORY_ = 0x40000000


class NoSnippet(Exception):
    """Raised by a generator for a bin it cannot write a snippet for. The message is the reason, and is reported"""


class Target:

    def __init__(self, group : str, point : str, bin : str) -> None:
        """
        A bin to hit

        :param group: Covergroup (ISA/M/division/div)
        :param point: Coverpoint
        :param bin: Bin
        """
        self.group = group
        self.point = point
        self.bin = bin

    def __str__(self) -> str:
        return f"{self.group} : {self.point} : {self.bin}"


class Snippet:

    def __init__(self, lines : list[str], mode : str = "M") -> None:
        """
        Assembly which hits a bin

        :param lines: Lines of assembly
        :param mode: Privilege mode it is run in (M, S or U)
        """
        self.lines = lines
        self.mode = mode


def generator(pattern : str) -> Callable:
    """
    Register a function as the generator of the bins of the covergroups a pattern matches

    The pattern is a regular expression, which must match the whole name of the covergroup. The
    function is called with the :any:`Generator`, the :any:`Target` and the named groups of the
    pattern as keyword arguments. It returns a :any:`Snippet`, or None if the bin is not one it
    has a snippet for. It can raise :any:`NoSnippet` to say why there is none.

    :param pattern: Regular expression matching the covergroups
    :return: Decorator
    """
    def register(fn : Callable) -> Callable:
        GENERATORS.append((re.compile(pattern), fn))
        return fn
    return register


def encoding_of(mnemonic : str, operands : dict[str, int]) -> int:
    """
    Bits of an instruction with the given operands, whether or not they are the instruction : a value
    the specification excludes (a destination of zero, an immediate of zero) is a HINT, a reserved
    encoding or another instruction

    :param mnemonic: Instruction
    :param operands: Value of every operand
    :return: Encoding
    :raises NoSnippet: A register is not one the operand can name
    """
    enc = ISA[mnemonic]
    word = enc.match
    for name, o in enc.operands.items():
        value = operands[name]
        if o._map_ is not None:
            if value not in o._map_:
                raise NoSnippet(f"{o.value_name(value)} is not a register {name} of {mnemonic} can name")
            value = o._map_.index(value)
        for lsb, mask, shift in o._slices_:
            word |= ((value >> shift) & mask) << lsb
    return word


def encode(mnemonic : str, operands : dict[str, int]) -> int:
    """
    Encoding of an instruction

    :param mnemonic: Instruction
    :param operands: Value of every operand, as :any:`Operand.decode` gives it
    :return: Encoding
    :raises NoSnippet: The values do not encode the instruction (c.addi with rd zero is c.nop)
    """
    word = encoding_of(mnemonic, operands)
    enc = ISA[mnemonic]
    found = Encoding.get_encoding(word)
    if found.mnemonic != mnemonic or found.decode(word) != {k: operands[k] for k in enc.operands}:
        raise NoSnippet(f"the operands encode {found.mnemonic or 'no instruction'}, not {mnemonic}")
    return word


def describe_instruction(mnemonic : str, operands : dict[str, int]) -> str:
    """
    An instruction and its operands, as text : add rd=t3 rs1=a1 rs2=a2

    :param mnemonic: Instruction
    :param operands: Value of every operand
    :return: Text
    """
    enc = ISA[mnemonic]
    parts = []
    for name, o in enc.operands.items():
        value = operands[name]
        parts.append(f"{name}={o.value_name(value) if o.type == 'reg' else hex(value) if o.kind == 'csr' else value}")
    return " ".join([mnemonic] + parts)


def default_value(o : Operand) -> int:
    """
    Value of an immediate operand where the bin does not say : zero, otherwise the legal value nearest it

    :param o: Operand
    :return: Value
    """
    if o.is_legal(0):
        return 0
    if o.is_legal(o.scale):
        return o.scale
    return min(o.values(), key=abs)


def operand_value(o : Operand, bin : str) -> int:
    """
    A value of an operand which is in a bin of :any:`add_operand_bins`

    :param o: Operand
    :param bin: Bin : the name of a register, a value, a class of value (min, negative, zero,
                positive, mid, max) or a class of CSR address (machine_rw)
    :return: Value
    :raises NoSnippet: The operand has no such bin
    """
    if o.kind == "csr":
        if bin in _CSR_ADDRESS_:
            return _CSR_ADDRESS_[bin]

    elif len(o) <= 64:
        for v in o.values():
            if o.value_name(v) == bin:
                return v

    else:
        lo, hi, step = o.min, o.max, o.scale
        value = {"min": lo, "max": hi, "zero": 0, "negative": max(-8 * step, lo + step), "positive": min(8 * step, hi - step), "mid": min(lo + 8 * step, hi - step)}.get(bin, None)
        if value is not None and o.is_legal(value):
            return value

    raise NoSnippet(f"{o.name} has no bin {bin}")


def class_value(name : str, width : int, signed : bool = True) -> int:
    """
    A value of a class of :any:`value_class`

    :param name: Class (min, negative, minus_one, zero, one, positive, max; zero, one, other, max)
    :param width: Width of the value in bits
    :param signed: The classes are those of a two's complement value
    :return: Value, as an unsigned number of the width
    :raises NoSnippet: There is no such class
    """
    mask = (1 << width) - 1
    top = 1 << (width - 1)
    values = {"min": top, "negative": -5, "minus_one": -1, "zero": 0, "one": 1, "positive": 5, "max": top - 1} if signed else {"zero": 0, "one": 1, "other": 5, "max": mask}
    if name not in values:
        raise NoSnippet(f"no value of the class {name}")
    return values[name] & mask


def float_bits(name : str, width : int, flen : int | None = None) -> int:
    """
    The bits of a floating point value of a class of :any:`fp_class`

    :param name: Class (negative_infinity ... quiet_nan, or not_nan_boxed)
    :param width: Precision of the value : 32 or 64
    :param flen: Width of the register. A narrower value is NaN boxed, unless the class is not_nan_boxed
    :return: Bits of the register
    :raises NoSnippet: There is no such class
    """
    exponent_bits, fraction_bits = (8, 23) if width == 32 else (11, 52)
    ones = (1 << exponent_bits) - 1
    bias = ones >> 1

    # (exponent, fraction)
    kinds = {
        "infinity": (ones, 0), "normal": (bias, 0), "subnormal": (0, 1), "zero": (0, 0),
        "signaling_nan": (ones, 1), "quiet_nan": (ones, 1 << (fraction_bits - 1)),
    }

    boxed = name != "not_nan_boxed"
    if not boxed:
        name = "positive_normal"

    sign, _, kind = name.partition("_")
    if name in kinds:
        sign, kind = "positive", name
    if kind not in kinds or sign not in ("positive", "negative"):
        raise NoSnippet(f"no floating point value of the class {name}")

    exponent, fraction = kinds[kind]
    bits = ((sign == "negative") << (width - 1)) | (exponent << fraction_bits) | fraction
    if boxed and flen is not None and flen > width:
        bits |= ((1 << (flen - width)) - 1) << width
    return bits


# Operation of each integer computational instruction : that of the instruction it is a form of
_OPERATION_ = {
    "addi": "add", "slti": "slt", "sltiu": "sltu", "xori": "xor", "ori": "or", "andi": "and", "slli": "sll", "srli": "srl", "srai": "sra",
    "addiw": "addw", "slliw": "sllw", "srliw": "srlw", "sraiw": "sraw",
    "c.addi": "add", "c.addiw": "addw", "c.addi16sp": "add", "c.addi4spn": "add", "c.slli": "sll", "c.srli": "srl", "c.srai": "sra", "c.andi": "and",
    "c.add": "add", "c.and": "and", "c.or": "or", "c.xor": "xor", "c.sub": "sub", "c.addw": "addw", "c.subw": "subw",
    "c.mv": "second", "c.li": "second", "c.lui": "second", "lui": "upper",
}


def compute(mnemonic : str, a : int, b : int, xlen : int) -> int | None:
    """
    Result of an integer computational, multiply or divide instruction

    :param mnemonic: Instruction
    :param a: Value of rs1
    :param b: Value of rs2, or the immediate
    :param xlen: Width of the integer registers
    :return: Value written to the destination, as an unsigned number of XLEN bits. None if the
             instruction is not one of these (the result of auipc depends on where it is)
    """
    op = _OPERATION_.get(mnemonic, mnemonic.removeprefix("c."))
    width = xlen
    if op.endswith("w") and op != "sltw":
        op, width = op[:-1], 32

    mask = (1 << width) - 1
    full = (1 << xlen) - 1

    def signed(v : int) -> int:
        v &= mask
        return v - (1 << width) if v >> (width - 1) else v

    ua, ub, sa, sb = a & mask, b & mask, signed(a), signed(b)
    shift = b & (width - 1)

    if op == "add":
        r = ua + ub
    elif op == "sub":
        r = ua - ub
    elif op == "second":
        r = b
    elif op == "upper":
        r = b << 12 if b < 1 << 19 else (b << 12) - (1 << 32)
    elif op == "and":
        r = ua & ub
    elif op == "or":
        r = ua | ub
    elif op == "xor":
        r = ua ^ ub
    elif op == "sll":
        r = ua << shift
    elif op == "srl":
        r = ua >> shift
    elif op == "sra":
        r = sa >> shift
    elif op == "slt":
        r = int(sa < sb)
    elif op == "sltu":
        r = int(ua < ub)
    elif op == "mul":
        r = sa * sb
    elif op == "mulh":
        r = (sa * sb) >> width
    elif op == "mulhsu":
        r = (sa * ub) >> width
    elif op == "mulhu":
        r = (ua * ub) >> width
    elif op in ("div", "rem"):
        if sb == 0:
            r = -1 if op == "div" else sa
        elif sa == -(1 << (width - 1)) and sb == -1:
            r = sa if op == "div" else 0
        else:
            q = abs(sa) // abs(sb) * (-1 if (sa < 0) != (sb < 0) else 1)
            r = q if op == "div" else sa - q * sb
    elif op in ("divu", "remu"):
        if ub == 0:
            r = mask if op == "divu" else ua
        else:
            r = ua // ub if op == "divu" else ua % ub
    else:
        return None

    # A result of 32 bits is sign extended
    return (signed(r) if width < xlen else r) & full


class Generator:

    def __init__(self, xlen : int, flen : int | None, modes : list[str], clint : int = 0x2000000) -> None:
        """
        What the generators write snippets with : the processor, and an instruction made safe to execute

        :param xlen: Width of the integer registers
        :param flen: Width of the floating point registers, None without floating point
        :param modes: Privilege modes of the processor
        :param clint: Address of the core local interruptor, whose timer ends a wfi
        """
        self.xlen = xlen
        self.flen = flen
        self.modes = modes
        self.clint = clint
        self.compressed = any(e.size == 2 for e in ISA.values())

    # -----------------------------------------------------------------------
    # Assembly
    # -----------------------------------------------------------------------

    @staticmethod
    def x(register : int) -> str:
        """Name of an integer register"""
        return X_REGS[register]

    @staticmethod
    def f(register : int) -> str:
        """Name of a floating point register"""
        return F_REGS[register]

    def li(self, register : int, value : int) -> list[str]:
        """
        Load a value to an integer register

        :param register: Register number
        :param value: Value, of which the low XLEN bits are loaded
        :return: Lines of assembly
        :raises NoSnippet: The register is zero, and the value is not
        """
        value &= (1 << self.xlen) - 1
        if register == 0:
            if value:
                raise NoSnippet("the register zero cannot hold the value")
            return []
        if value >> (self.xlen - 1):
            value -= 1 << self.xlen
        return [f"    li      {self.x(register)}, {value}"]

    def insn(self, mnemonic : str, operands : dict[str, int], checked : bool = True) -> str:
        """
        An instruction, as the line of assembly which is its encoding

        :param mnemonic: Instruction
        :param operands: Value of every operand
        :param checked: The operands must be values the instruction can have
        :return: Line of assembly
        """
        size = ISA[mnemonic].size
        word = encode(mnemonic, operands) if checked else encoding_of(mnemonic, operands)
        return f"    {f'.insn   {size}, {word:#0{2 + 2 * size}x}':<34}# {describe_instruction(mnemonic, operands)}"

    def temporaries(self, count : int, used : Iterable[int] = ()) -> list[int]:
        """
        Integer registers a snippet can use for itself

        :param count: Number of registers
        :param used: Registers which are in use
        :return: Register numbers
        """
        used = set(used)
        return [r for r in _TEMPORARIES_ if r not in used][:count]

    def store(self, value : int, size : int, address : int = 0, used : Iterable[int] = ()) -> list[str]:
        """
        Store a value to the data of the test, where a load, store or atomic instruction of :any:`execute` is made

        :param value: Value
        :param size: Size in bytes
        :param address: Offset from the address which is aligned for any access
        :param used: Integer registers in use
        :return: Lines of assembly
        """
        (t0, t1) = self.temporaries(2, used)
        lines = [f"    la      {self.x(t0)}, gen_data + {_DATA_MIDDLE_ + address}"]
        for i in range(0, size, 4) if size > 4 else [0]:
            lines += self.li(t1, (value >> (8 * i)) & ((1 << (8 * min(size, 4))) - 1))
            lines += [f"    {'s' + {1: 'b', 2: 'h'}.get(size, 'w')}      {self.x(t1)}, {i}({self.x(t0)})"]
        return lines

    def load_float(self, register : int, bits : int, used : Iterable[int] = ()) -> list[str]:
        """
        Load the bits of a floating point register, from the data of the test

        :param register: Register number
        :param bits: All FLEN bits of the register
        :param used: Integer registers in use
        :return: Lines of assembly
        """
        if self.flen is None:
            raise NoSnippet("no floating point registers")
        (t0, t1) = self.temporaries(2, used)
        lines = [f"    la      {self.x(t0)}, gen_data"]
        for i in range(self.flen // 32):
            lines += self.li(t1, (bits >> (32 * i)) & 0xffffffff)
            lines += [f"    sw      {self.x(t1)}, {4 * i}({self.x(t0)})"]
        return lines + [f"    {'fld' if self.flen == 64 else 'flw'}     {self.f(register)}, 0({self.x(t0)})"]

    def enter(self, mode : str) -> list[str]:
        """
        Change privilege mode : an environment call which the handler returns from in the mode. Uses t0 and t1

        :param mode: M, S or U
        :return: Lines of assembly
        """
        return [f"    GEN_MODE {_MODE_NUMBER_[mode]}"]

    def lower_mode(self) -> str:
        """
        The least privileged mode of the processor, where what is privileged is illegal

        :return: U, or S
        :raises NoSnippet: The processor has machine mode alone
        """
        if len(self.modes) == 1:
            raise NoSnippet("the processor has machine mode alone")
        return self.modes[-1]

    # -----------------------------------------------------------------------
    # Operands
    # -----------------------------------------------------------------------

    def operands(self, mnemonic : str, fixed : dict[str, int]) -> dict[str, int]:
        """
        Give a value to every operand of an instruction

        A register which is not given is one no other operand names, and not zero. An immediate which is
        not given is zero, or the legal value nearest it.

        :param mnemonic: Instruction
        :param fixed: Values given, by operand
        :return: Value of every operand
        """
        enc = ISA[mnemonic]
        for name in fixed:
            if name not in enc.operands:
                raise NoSnippet(f"{mnemonic} has no operand {name}")

        values = dict(fixed)
        used = {"x": {0}, "f": set(), "v": set()}
        for name, value in fixed.items():
            if enc.operands[name].type == "reg":
                used[enc.operands[name].kind].add(value)

        # An implied register (the stack pointer of c.lwsp) is in use too
        for registers in register_operands(enc):
            for kind, field in registers.values():
                if isinstance(field, int):
                    used[kind].add(field)

        for name, o in enc.operands.items():
            if name in values:
                continue
            if o.type == "reg":
                legal = set(o.values())
                free = [r for r in list(_PREFERRED_) + sorted(legal) if r in legal and r not in used[o.kind]]
                values[name] = free[0] if free else min(legal)
                used[o.kind].add(values[name])
            elif o.kind == "csr":
                values[name] = _CSR_ADDRESS_["machine_rw"]
            else:
                values[name] = default_value(o)
        return values

    @staticmethod
    def registers(mnemonic : str, bin : str, names : Iterable[str] = ("rd", "rs1", "rs2")) -> dict[str, int]:
        """
        Register operands which are the same register, or are not, as a bin of the registers
        coverpoint of :any:`InstructionCoverPackage` asks

        :param mnemonic: Instruction
        :param bin: same or different, of two operands. all_same, all_different or the pair which is
                    the same (rd_rs1), of three
        :param names: Operands of the coverpoint. Those the instruction does not have are ignored
        :return: Operands to give :any:`execute`
        :raises NoSnippet: The instruction has no such bin
        """
        enc = ISA[mnemonic]
        names = [n for n in names if n in enc.operands]
        legal = [set(enc.operands[n].values()) for n in names]

        def distinct(count : int, among : set[int]) -> list[int]:
            found = [r for r in _PREFERRED_ if r in among][:count]
            if len(found) < count:
                raise NoSnippet(f"{mnemonic} has no registers for the bin {bin}")
            return found

        if len(names) == 2:
            if bin == "same":
                (r,) = distinct(1, legal[0] & legal[1])
                return {names[0]: r, names[1]: r}
            if bin == "different":
                return {}

        if len(names) == 3:
            a, b, c = names
            if bin == "all_different":
                return {}
            if bin == "all_same":
                (r,) = distinct(1, legal[0] & legal[1] & legal[2])
                return {a: r, b: r, c: r}
            for (m, n), other in (((a, b), c), ((a, c), b), ((b, c), a)):
                if bin == f"{m}_{n}":
                    (r,) = distinct(1, set(enc.operands[m].values()) & set(enc.operands[n].values()))
                    (s,) = distinct(1, set(enc.operands[other].values()) - {r})
                    return {m: r, n: r, other: s}

        raise NoSnippet(f"{mnemonic} has no bin {bin} of its registers")

    # -----------------------------------------------------------------------
    # An instruction, made safe to execute
    # -----------------------------------------------------------------------

    def execute(self, mnemonic : str, fixed : dict[str, int] | None = None, mode : str = "M", **how) -> Snippet:
        """
        Snippet which executes an instruction. See :any:`parts` for what it can be asked for

        :param mnemonic: Instruction
        :param fixed: Operands the bin needs to have a value, by name. The others are chosen
        :param mode: Privilege mode to execute it in
        :return: Snippet
        :raises NoSnippet: The instruction cannot be executed safely, or the operands do not encode it
        """
        before, line, after, mode = self.parts(mnemonic, fixed, mode, **how)
        return Snippet(before + line + after, mode)

    def parts(self, mnemonic : str, fixed : dict[str, int] | None = None, mode : str = "M", values : dict[str, int] | None = None,
              taken : bool | None = None, address : int | str = 0, memory : int | None = None, returns : str | None = None,
              checked : bool = True, given : Iterable[str] = ()) -> tuple[list[str], list[str], list[str], str]:
        """
        The parts of the snippet which executes an instruction : what sets it up, the instruction, and
        what follows it. For a snippet of several instructions with nothing between them, which sets
        all of them up first

        What the instruction needs to be executed without harm is put in place first. What that is
        depends on its type (:any:`instruction_type`) :

        - A load, store or atomic instruction is given an address in the data of the test. With the
          register zero as its base it has none, and raises an access fault
        - A conditional branch is not taken, unless ``taken`` or the values of its registers say it
          is : then it is to the instruction after it
        - A jump lands on the instruction after it, whatever its offset : padding is placed between
          the two, or the instruction which follows is placed before it
        - mret and sret return to the instruction after them
        - wfi is ended by the timer
        - Anything else is executed as it is. If it traps, the handler of the test steps over it

        :param mnemonic: Instruction
        :param fixed: Operands the bin needs to have a value, by name. The others are chosen
        :param mode: Privilege mode to execute it in
        :param values: Values to load to the source registers before the instruction : by the usual
                       name of the operand (rs1, rs2, fs1 ... - :any:`register_operands`) or the name
                       the encoding gives it. For a floating point register, the bits of the register
        :param taken: A conditional branch is taken, or is not. Not given, it is what the values of
                      its registers make it, or is not taken
        :param address: For a load, store or atomic instruction, the offset of the address from one
                        which is aligned for any access. 'fault' for an address with no memory, 'page'
                        for one with no page : address translation is on for the instruction
        :param memory: For a load, store or atomic instruction, the value memory holds at the address
        :param returns: For mret and sret, the mode to return to. The mode executed in, if not given
        :param checked: The operands must be values the instruction can have. Not for a HINT or a
                        reserved encoding
        :param given: Source operands, by their usual name, whose register is not to be set up : it
                      holds what the instruction needs (rs1, the address of a load or the target of a jump)
        :return: Lines of assembly before the instruction, of the instruction and after it, and the
                 mode the snippet is run in
        :raises NoSnippet: The instruction cannot be executed safely, or the operands do not encode it
        """
        if mnemonic not in ISA:
            raise NoSnippet(f"{mnemonic} is not an instruction of the ISA")

        enc = ISA[mnemonic]
        kind = instruction_type(enc)
        if kind in (None, "vector", "other"):
            raise NoSnippet(f"no snippet for {'a vector instruction' if kind == 'vector' else 'an instruction of this extension'}")

        fixed = fixed or {}
        values = values or {}
        ops = self.operands(mnemonic, self._defaults_(mnemonic, kind, fixed, mode))
        reads, writes = register_operands(enc)

        def register(operand : tuple[str, str | int]) -> int:
            return operand[1] if isinstance(operand[1], int) else ops[operand[1]]

        # Registers of the instruction : a snippet does not use them for itself
        used = {register(o) for o in list(reads.values()) + list(writes.values()) if o[0] == "x"}

        before, after = [], []

        # What memory holds
        if memory is not None:
            before += self.store(memory, access_size(mnemonic) or self.xlen // 8, address if isinstance(address, int) else 0, used)

        # Values of the source registers. Two operands which name one register cannot differ
        loaded = {}
        for name, value in values.items():
            # The register of a jump is its target : a value is what is added to it
            if kind == "jump":
                continue
            file, field = reads[name] if name in reads else (enc.operands[name].kind, name) if name in enc.operands else (None, None)
            if file not in ("x", "f"):
                raise NoSnippet(f"{mnemonic} has no register {name}")
            number = field if isinstance(field, int) else ops[field]
            if loaded.setdefault((file, number), value) != value:
                raise NoSnippet(f"{name} is the register of another operand, which has another value")
            before += self.li(number, value) if file == "x" else self.load_float(number, value, used)

        if kind in ("load", "store", "float_load", "float_store", "atomic"):
            if "rs1" not in given:
                before += self._address_(enc, ops, reads, register, address)
            line = [self.insn(mnemonic, ops, checked)]
            if address == "page":
                mode = self._translate_(mode, used, before, after)
        elif kind == "branch":
            line = self._branch_(mnemonic, enc, ops, reads, register, taken, before, values, fixed)
        elif kind == "jump" and "rs1" in given:
            line = [self.insn(mnemonic, ops)]
        elif kind == "jump":
            line = self._jump_(mnemonic, enc, ops, reads, register, used, fixed, values, checked)
        elif mnemonic in ("mret", "sret"):
            line = [self.insn(mnemonic, ops)]
            self._trap_return_(mnemonic, mode, returns or mode, before, after)
        elif mnemonic == "wfi":
            line = [self.insn(mnemonic, ops)]
            before += ["    GEN_TIMER_ON", "    la      t0, 9f", "    la      t1, gen_frame", "    SX      t0, GEN_RESUME(t1)"]
            after += ["9:", "    la      t0, gen_frame", "    SX      zero, GEN_RESUME(t0)", "    GEN_TIMER_OFF"]
        else:
            line = [self.insn(mnemonic, ops, checked)]

        return before, line, after, mode

    def find(self, mnemonic : str, wanted : Callable[[int, int, int], bool], fixed : dict[str, int] | None = None, same : bool = False) -> Snippet:
        """
        Snippet which executes an integer computational, multiply or divide instruction with operands
        for which a condition holds. They are looked for among the values at the edges of the ranges

        :param mnemonic: Instruction
        :param wanted: Condition, of the value of rs1, the value of rs2 or the immediate, and the result
                       (:any:`compute`). Each is an unsigned number of XLEN bits, but an immediate
        :param fixed: Operands which have a value
        :param same: rs1 and rs2 are the same register
        :return: Snippet
        :raises NoSnippet: No operands were found
        """
        enc = ISA[mnemonic]
        reads, _ = register_operands(enc)
        fixed = dict(fixed or {})
        immediate = next((n for n, o in enc.operands.items() if o.type == "imm"), None)

        mask = (1 << self.xlen) - 1
        edges = []
        for width in dict.fromkeys((self.xlen, 32)):
            top = 1 << (width - 1)
            edges += [v & mask for v in (0, 1, 2, 5, -1, -2, -5, top - 1, top - 2, -top, -top + 1, width - 1, width, top, (1 << width) - 1, 1 << (width // 2))]
        edges = list(dict.fromkeys(edges))

        first = edges if "rs1" in reads else [0]
        if "rs2" in reads:
            second = edges
        elif immediate is not None:
            o = enc.operands[immediate]
            if immediate in fixed:
                second = [fixed[immediate]]
            else:
                second = [v for v in dict.fromkeys((0, o.scale, -o.scale, 2 * o.scale, 5 * o.scale, -5 * o.scale, o.min, o.max, o.max - o.scale, 31, 32, 63)) if o.is_legal(v)]
        else:
            second = [0]

        # With an immediate, the values of rs1 which it takes to an edge
        if "rs1" in reads and "rs2" not in reads and immediate is not None:
            first = list(dict.fromkeys(first + [(edge - b) & mask for edge in edges for b in second]))

        for a in first:
            for b in second:
                if same and a != b:
                    continue
                result = compute(mnemonic, a, b, self.xlen)
                if result is None:
                    raise NoSnippet(f"the result of {mnemonic} is not known")
                if wanted(a, b, result):
                    values = {"rs1": a} if "rs1" in reads else {}
                    if "rs2" in reads:
                        if not same:
                            values["rs2"] = b
                    elif immediate is not None:
                        fixed[immediate] = b
                    return self.execute(mnemonic, fixed, values=values)

        raise NoSnippet("no operands were found for the bin")

    def memory_exception(self, mnemonic : str, bin : str, fixed : dict[str, int] | None = None) -> Snippet:
        """
        Snippet for a bin of the exception coverpoint of a load, store or atomic instruction

        :param mnemonic: Instruction
        :param bin: none, address_misaligned, access_fault or page_fault
        :param fixed: Operands which have a value
        :return: Snippet
        :raises NoSnippet: The instruction cannot raise the exception, or there is no snippet for it
        """
        if bin == "none":
            return self.execute(mnemonic, fixed)
        if bin == "address_misaligned":
            if access_size(mnemonic) == 1:
                raise NoSnippet("an access of one byte is always aligned")
            return self.execute(mnemonic, fixed, address=1)
        if bin == "access_fault":
            return self.execute(mnemonic, fixed, address="fault")
        if bin == "page_fault":
            return self.execute(mnemonic, fixed, address="page")
        raise NoSnippet(f"no snippet for the exception {bin}")

    def _defaults_(self, mnemonic : str, kind : str, fixed : dict[str, int], mode : str) -> dict[str, int]:
        """Operands which are chosen for what the instruction is, where the bin does not say"""
        enc = ISA[mnemonic]
        fixed = dict(fixed)

        # A CSR which can be written with anything : one for the mode, so the instruction completes
        if "csr" in enc.operands and "csr" not in fixed:
            fixed["csr"] = _CSR_ADDRESS_["machine_rw" if mode == "M" else "user_rw"]

        # A base of zero is an address which is not in memory : the lowest offset keeps it away from that of any device
        base = next((n for n, o in enc.operands.items() if o.kind == "x" and n.startswith(("rs1", "c_rs1")) and fixed.get(n, None) == 0), None)
        if base is not None and kind in ("load", "store", "float_load", "float_store", "jump"):
            for name, o in enc.operands.items():
                if o.type == "imm" and "imm" in name and o.signed and name not in fixed:
                    fixed[name] = o.min
        return fixed

    def _offset_(self, enc : Encoding, ops : dict[str, int]) -> int:
        """Offset of the address of a load or store from its base register"""
        return sum(ops[n] for n, o in enc.operands.items() if o.type == "imm" and "imm" in n)

    def _address_(self, enc : Encoding, ops : dict[str, int], reads : dict, register : Callable, address : int | str) -> list[str]:
        """Point the base register of a load, store or atomic instruction at the data of the test, or at no memory"""
        base = register(reads["rs1"])
        if base == 0:
            return []
        if address in ("fault", "page"):
            return self.li(base, _NO_MEMORY_ - self._offset_(enc, ops))
        return [f"    la      {self.x(base)}, gen_data + {_DATA_MIDDLE_ + address - self._offset_(enc, ops)}"]

    def _translate_(self, mode : str, used : Iterable[int], before : list[str], after : list[str]) -> str:
        """
        Turn address translation on for an instruction : the page tables of the test map memory to
        itself, and have no page where there is no memory. In machine mode the access is made as
        supervisor mode makes it (mstatus.MPRV). User mode has its own table, of user pages, and is
        entered once translation is on : the snippet is one of machine mode

        :return: Mode the snippet is run in
        """
        if "S" not in self.modes:
            raise NoSnippet("no address translation without supervisor mode")

        (t0, t1) = self.temporaries(2, used)
        on = [f"    la      {self.x(t0)}, {'gen_pages_user' if mode == 'U' else 'gen_pages'}", f"    srli    {self.x(t0)}, {self.x(t0)}, 12",
              *self.li(t1, (8 << 60) if self.xlen == 64 else (1 << 31)), f"    or      {self.x(t0)}, {self.x(t0)}, {self.x(t1)}", f"    csrw    satp, {self.x(t0)}"]

        if mode == "U":
            before[:0] = on + self.enter("U")
            after += [*self.enter("M"), "    csrw    satp, zero"]
            return "M"

        before += on
        if mode == "M":
            before += [*self.li(t0, 3 << 11), f"    csrc    mstatus, {self.x(t0)}", *self.li(t0, (1 << 17) | (1 << 11)), f"    csrs    mstatus, {self.x(t0)}", *self.li(t0, 1 << 17)]
            after += [f"    csrc    mstatus, {self.x(t0)}"]
        after += ["    csrw    satp, zero"]
        return mode

    def condition(self, mnemonic : str, a : int, b : int = 0) -> bool:
        """
        Is a conditional branch taken

        :param mnemonic: Branch
        :param a: Value of rs1
        :param b: Value of rs2
        :return: True if it is
        """
        mask = (1 << self.xlen) - 1
        ua, ub = a & mask, b & mask
        sa, sb = (v - (1 << self.xlen) if v >> (self.xlen - 1) else v for v in (ua, ub))
        return {"beq": ua == ub, "bne": ua != ub, "blt": sa < sb, "bge": sa >= sb, "bltu": ua < ub, "bgeu": ua >= ub, "c.beqz": ua == 0, "c.bnez": ua != 0}[mnemonic]

    def _branch_(self, mnemonic : str, enc : Encoding, ops : dict[str, int], reads : dict, register : Callable, taken : bool | None,
                 before : list[str], values : dict, fixed : dict) -> list[str]:
        """A conditional branch : taken to the instruction after it, or not taken"""
        if mnemonic not in ("beq", "bne", "blt", "bge", "bltu", "bgeu", "c.beqz", "c.bnez"):
            raise NoSnippet(f"no snippet for the branch {mnemonic}")

        offset = next(n for n, o in enc.operands.items() if o.type == "imm")
        rs1 = register(reads["rs1"])
        rs2 = register(reads["rs2"]) if "rs2" in reads else None

        if values:
            # The outcome is that of the values given
            given = [values.get(n, values.get(reads[n][1], None)) for n in ("rs1", "rs2") if n in reads]
            if None in given:
                raise NoSnippet(f"{mnemonic} needs a value for each of its registers")
            outcome = self.condition(mnemonic, *given)
            if taken is not None and taken != outcome:
                raise NoSnippet(f"{mnemonic} of these values is {'not ' if not outcome else ''}taken")
            taken = outcome
        else:
            # Values of the registers which give the outcome : not taken, where the bin does not say and it can be
            for outcome in (False, True) if taken is None else (taken,):
                found = next(((a, b) for a, b in ((0, 1), (1, 0), (0, 0), (1, 1), (-1, 0), (0, -1))
                              if (rs1 != 0 or a == 0) and (rs2 != 0 or b == 0 or rs2 is None) and (rs1 != rs2 or a == b) and self.condition(mnemonic, a, b) == outcome), None)
                if found is not None:
                    before += self.li(rs1, found[0]) + (self.li(rs2, found[1]) if rs2 is not None else [])
                    taken = outcome
                    break
            else:
                raise NoSnippet(f"{mnemonic} of these registers is {'never' if taken else 'always'} taken")

        if not taken:
            return [self.insn(mnemonic, ops)]

        # Taken : to the instruction after it, unless the bin gives the offset
        if offset not in fixed:
            ops = dict(ops, **{offset: enc.size})
        return self._land_(mnemonic, enc, ops, offset, [])

    def _far_(self, label : str, used : Iterable[int]) -> list[str]:
        """Jump to a label at any distance. Three instructions of four bytes"""
        (t,) = self.temporaries(1, used)
        return [f"    la      {self.x(t)}, {label}", f"    jr      {self.x(t)}"]

    def _land_(self, mnemonic : str, enc : Encoding, ops : dict[str, int], offset : str, used : Iterable[int]) -> list[str]:
        """
        A jump or taken branch relative to the pc, and where it lands : execution continues with the
        instruction after it, whatever the offset
        """
        size, distance = enc.size, ops[offset]

        # To itself : until the timer interrupts it, which machine mode must be made to take
        if distance == 0:
            if "rs1" in register_operands(enc)[0]:
                raise NoSnippet("a branch to itself does not end")
            return [
                "    GEN_TIMER_ON", "    la      t0, 9f", "    la      t1, gen_frame", "    SX      t0, GEN_RESUME(t1)", "    csrsi   mstatus, 8",
                self.insn(mnemonic, ops),
                "9:", "    csrci   mstatus, 8",
            ]

        # Without compressed instructions a target which is not a multiple of four raises an
        # exception, which is stepped over
        if distance == size or (not self.compressed and distance % 4):
            return [self.insn(mnemonic, ops)]

        # Forwards : over padding
        if distance > 0:
            return [self.insn(mnemonic, ops), f"    .zero   {distance - size}"]

        # Backwards : to a jump over it, which is placed before it. Sizes must be exact
        landing = 12
        if -distance < landing:
            raise NoSnippet(f"no room to land a jump of {distance}")
        return [
            "    .option push",
            "    .option norvc",
            "    .option norelax",
            *self._far_("8f", used),
            "7:",
            *self._far_("9f", used),
            f"    .zero   {-distance - landing}",
            "8:",
            self.insn(mnemonic, ops),
            "9:",
            "    .option pop",
        ]

    def _resume_(self, label : str, used : Iterable[int]) -> list[str]:
        """Have the handler continue at a label, if the next instruction fetched cannot be"""
        (t0, t1) = self.temporaries(2, used)
        return [f"    la      {self.x(t0)}, {label}", f"    la      {self.x(t1)}, gen_frame", f"    SX      {self.x(t0)}, GEN_RESUME({self.x(t1)})"]

    def _jump_(self, mnemonic : str, enc : Encoding, ops : dict[str, int], reads : dict, register : Callable, used : set[int], fixed : dict,
               values : dict, checked : bool) -> list[str]:
        """A jump, which lands on the instruction after it"""
        # Relative to the pc
        if "rs1" not in reads:
            offset = next(n for n, o in enc.operands.items() if o.type == "imm")
            if offset not in fixed:
                ops = dict(ops, **{offset: enc.size})
            return self._land_(mnemonic, enc, ops, offset, used)

        # To the address in a register, less the offset of the instruction. A value given for the
        # register is added to it : 1, for a target whose least significant bit is set
        base = register(reads["rs1"])
        if base == 0 or not checked:
            # Nothing is at the address, or the encoding is reserved : the handler continues after the jump
            (t,) = self.temporaries(1, used)
            return self._resume_("9f", used) + [self.insn(mnemonic, ops, checked), "9:", f"    la      {self.x(t)}, gen_frame", f"    SX      zero, GEN_RESUME({self.x(t)})"]
        return [f"    la      {self.x(base)}, 9f + {values.get('rs1', 0) - self._offset_(enc, ops)}", self.insn(mnemonic, ops), "9:"]

    def _trap_return_(self, mnemonic : str, mode : str, returns : str, before : list[str], after : list[str]) -> None:
        """Return from a trap to the instruction after, in a mode. Below the mode of the return it is illegal"""
        (t,) = self.temporaries(1)
        if mnemonic == "mret" and mode == "M":
            before += [f"    la      {self.x(t)}, 9f", f"    csrw    mepc, {self.x(t)}", *self.li(t, 3 << 11), f"    csrc    mstatus, {self.x(t)}"]
            if returns != "U":
                before += [*self.li(t, _MODE_NUMBER_[returns] << 11), f"    csrs    mstatus, {self.x(t)}"]
        elif mnemonic == "sret" and mode in ("M", "S"):
            # sret returns to supervisor mode at most
            if returns == "M":
                returns = "S"
            before += [f"    la      {self.x(t)}, 9f", f"    csrw    sepc, {self.x(t)}", *self.li(t, 1 << 8), f"    {'csrs' if returns == 'S' else 'csrc'}    sstatus, {self.x(t)}"]
        else:
            return
        after += ["9:"] + (self.enter(mode) if returns != mode else [])


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------

def read_bins(paths : Iterable[str]) -> dict[tuple[str, str, str], tuple[float, float]]:
    """
    Bins of one or more coverage files, merged

    :param paths: coverage.json files, or directories of them
    :return: (count, at_least) of each bin, by (covergroup, coverpoint, bin), in the order of the report
    """
    files = []
    for p in map(Path, paths):
        files += sorted(p.glob("*.json")) if p.is_dir() else [p]
    if not files:
        raise ValueError("no coverage file")

    bins = {}
    for path in files:
        with open(path) as f:
            for r in json.load(f):
                key = (str(r["covergroup"]), str(r["name"]), str(r["bin"]))
                count, at_least = bins.get(key, (0, r["at_least"]))
                bins[key] = (count + r["count"], at_least)
    return bins


def infer_isa(bins : Iterable[tuple[str, str, str]], ref : str) -> tuple[str, set[str]]:
    """
    Reduce the ISA to that of a report

    The instructions are the bins of ``ISA/<extension>/instructions``. The extensions are those
    levels, and the base is RV64 if any of the instructions is only an instruction of RV64. User mode
    (and supervisor mode, with S) is found from the coverpoints of the modes.

    :param bins: (covergroup, coverpoint, bin) of every bin of the report
    :param ref: Location of instr_dict.json
    :return: Base, extensions
    :raises ValueError: The report has no instruction coverage
    """
    extensions, mnemonics, points = set(), set(), set()
    for group, point, name in bins:
        level = group.split("/")
        if len(level) == 3 and level[0] == "ISA" and level[2] == "instructions":
            extensions.add(level[1].upper())
            mnemonics.add(name)
            points.add(point)

    if not mnemonics:
        raise ValueError("the report has no ISA/<extension>/instructions covergroup, which the ISA is found from")

    extract_isa(ref)
    # An instruction only RV64 has : one with no encoding for RV32 (slli has one for each)
    other = {e.mnemonic for e in ISA.values() if e.base != "RV64"}
    base = "RV64" if any(e.base == "RV64" and e.mnemonic in mnemonics and e.mnemonic not in other for e in ISA.values()) else "RV32"

    # The machine mode instructions are a level, not an extension. An elf file does not record the modes
    extensions.discard("MACHINE")
    if "user_mode" in points:
        extensions.add("U")

    # Sixteen registers
    if not any(point in ("rd", "rs1", "rs2") and name == "t6" for _, point, name in bins):
        if "I" in extensions and any(point == "rd" and name == "a5" for _, point, name in bins):
            extensions.add("E")

    prune_isa(base, extensions)

    # What the coverage tool knows the processor by
    _elf.EXTENSIONS.clear()
    _elf.EXTENSIONS["base"] = base
    for e in sorted(_isa.resolve_extensions(base, extensions)):
        _elf.EXTENSIONS[e] = None

    return base, extensions


# ---------------------------------------------------------------------------
# The test
# ---------------------------------------------------------------------------

_HEADER_ = """\
# Generated by avl-riscv-coverage-generate : a snippet for each bin which was not hit
#
#   {covered}
#
# {entry} is called in machine mode, and returns 0. An instruction which traps is stepped over.

#if __riscv_xlen == 64
#define SX sd
#define LX ld
#define GEN_REG 8
#else
#define SX sw
#define LX lw
#define GEN_REG 4
#endif

# The frame of the handler, which mscratch holds
#define GEN_T1      (0 * GEN_REG)
#define GEN_T2      (1 * GEN_REG)
#define GEN_REQUEST (2 * GEN_REG)       /* Mode an environment call asks for, plus one. 0 for none */
#define GEN_RESUME  (3 * GEN_REG)       /* Where to continue if an instruction cannot be fetched. 0 for nowhere */
#define GEN_SAVED   (4 * GEN_REG)       /* Registers of the caller */

# Change privilege mode (0 user, 1 supervisor, 3 machine)
    .macro GEN_MODE mode
    la      t0, gen_frame
    li      t1, \\mode + 1
    SX      t1, GEN_REQUEST(t0)
    ecall
    .endm

# The timer of the core local interruptor, which ends a wfi : mtime, and mtimecmp of hart 0
#define GEN_MTIME    ({clint:#x} + 0xbff8)
#define GEN_MTIMECMP ({clint:#x} + 0x4000)

# Interrupt in two ticks of the timer
    .macro GEN_TIMER_ON
    li      t0, GEN_MTIME
    lw      t1, 0(t0)
    addi    t1, t1, 2
    li      t0, GEN_MTIMECMP
    sw      zero, 4(t0)
    sw      t1, 0(t0)
    .endm

# Never interrupt
    .macro GEN_TIMER_OFF
    li      t0, GEN_MTIMECMP
    li      t1, -1
    sw      t1, 0(t0)
    sw      t1, 4(t0)
    .endm

    .text
    .balign 4
    .globl  {entry}
{entry}:
    # Keep what a function must
    la      t0, gen_frame
    .irp    n, 1, 2, 3, 4, 8, 9
    SX      x\\n, GEN_SAVED + \\n * GEN_REG(t0)
    .endr
#ifndef __riscv_32e
    .irp    n, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27
    SX      x\\n, GEN_SAVED + \\n * GEN_REG(t0)
    .endr
#endif
    csrr    t1, mtvec
    SX      t1, GEN_SAVED(t0)
    csrw    mscratch, t0
    la      t1, gen_trap
    csrw    mtvec, t1

    # Floating point on. Traps where there is none, as does the memory protection below
    li      t1, 0x6000
    csrs    mstatus, t1

    # One region of memory protection, all of memory, for the modes below machine mode
    li      t1, -1
    csrw    pmpaddr0, t1
    li      t1, 0x1f
    csrw    pmpcfg0, t1

    # The timer interrupt, which is only raised to end a wfi. Machine mode does not take it : mstatus.MIE is clear
    GEN_TIMER_OFF
    li      t1, 1 << 7
    csrs    mie, t1
"""

_FOOTER_ = """\

    # Done
    li      a0, 0
gen_return:
    li      t1, 1 << 7
    csrc    mie, t1
    la      t0, gen_frame
    LX      t1, GEN_SAVED(t0)
    csrw    mtvec, t1
    .irp    n, 1, 2, 3, 4, 8, 9
    LX      x\\n, GEN_SAVED + \\n * GEN_REG(t0)
    .endr
#ifndef __riscv_32e
    .irp    n, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27
    LX      x\\n, GEN_SAVED + \\n * GEN_REG(t0)
    .endr
#endif
    ret

# Any trap. An environment call which asks for a mode returns in it. An instruction which could not be
# fetched is abandoned for where the snippet said to continue. Any other is stepped over. The only
# interrupt is the timer.
    .balign 4
gen_trap:
    csrrw   t0, mscratch, t0
    SX      t1, GEN_T1(t0)
    SX      t2, GEN_T2(t0)

    csrr    t1, mcause
    bltz    t1, gen_trap_timer
    li      t2, 1
    beq     t1, t2, gen_trap_resume     # Instruction access fault
    li      t2, 12
    beq     t1, t2, gen_trap_resume     # Instruction page fault
    li      t2, 8
    beq     t1, t2, gen_trap_ecall
    li      t2, 9
    beq     t1, t2, gen_trap_ecall
    li      t2, 11
    bne     t1, t2, gen_trap_step

gen_trap_ecall:
    LX      t2, GEN_REQUEST(t0)
    beqz    t2, gen_trap_step
    SX      zero, GEN_REQUEST(t0)
    li      t1, 3 << 11
    csrc    mstatus, t1
    addi    t2, t2, -1
    slli    t2, t2, 11
    csrs    mstatus, t2

gen_trap_step:
    csrr    t1, mepc
    lhu     t2, 0(t1)
    andi    t2, t2, 3
    addi    t1, t1, 2
    addi    t2, t2, -3
    bnez    t2, 1f
    addi    t1, t1, 2
1:  csrw    mepc, t1
    j       gen_trap_return

gen_trap_resume:
    LX      t1, GEN_RESUME(t0)
    beqz    t1, gen_fail
    SX      zero, GEN_RESUME(t0)
    csrw    mepc, t1
    j       gen_trap_return

# The timer, which ended a wfi below machine mode : continue after it
gen_trap_timer:
    li      t1, GEN_MTIMECMP
    li      t2, -1
    sw      t2, 0(t1)
    sw      t2, 4(t1)
    LX      t1, GEN_RESUME(t0)
    beqz    t1, gen_trap_return
    SX      zero, GEN_RESUME(t0)
    csrw    mepc, t1

gen_trap_return:
    LX      t1, GEN_T1(t0)
    LX      t2, GEN_T2(t0)
    csrrw   t0, mscratch, t0
    mret

# A trap the test cannot continue from : return 1
gen_fail:
    li      a0, 1
    j       gen_return

    .data
    .balign 16
gen_frame:
    .zero   36 * GEN_REG
    .balign 16
gen_data:
    .zero   {data}

# Page tables which map memory to itself, with no page at 0x40000000 - 0x7fffffff : one of supervisor
# pages (valid, read, write, execute, accessed, dirty) and one of user pages
    .macro GEN_PAGES flags
#if __riscv_xlen == 64
    .dword  \\flags, 0, (0x80000000 >> 2) | \\flags, (0xc0000000 >> 2) | \\flags
    .zero   8 * 508
#else
    .set    gen_page, 0
    .rept   1024
    .if     gen_page < 256 || gen_page >= 512
    .word   (gen_page << 20) | \\flags
    .else
    .word   0
    .endif
    .set    gen_page, gen_page + 1
    .endr
#endif
    .endm

    .balign 4096
gen_pages:
    GEN_PAGES 0xcf
gen_pages_user:
    GEN_PAGES 0xdf
"""


def write_test(path : str, snippets : list[tuple[Target, Snippet]], modes : list[str], entry : str, covered : str, clint : int = 0x2000000) -> None:
    """
    Write the snippets as a test

    :param path: Assembly file to write
    :param snippets: Snippets, and the bin each is for
    :param modes: Privilege modes of the processor, most privileged first
    :param entry: Name of the function
    :param covered: What the test is for, for its header
    :param clint: Address of the core local interruptor
    """
    lines = [_HEADER_.format(entry=entry, covered=covered, clint=clint)]

    for mode in ["M"] + [m for m in ("S", "U") if m in modes]:
        of_mode = [(t, s) for t, s in snippets if s.mode == mode]
        if not of_mode:
            continue
        name = {"M": "machine", "S": "supervisor", "U": "user"}[mode]
        lines.append(f"\n# {'-' * 75}\n# In {name} mode : {len(of_mode)} bins\n# {'-' * 75}")
        if mode != "M":
            lines.append(f"    GEN_MODE {_MODE_NUMBER_[mode]}")
        for target, snippet in of_mode:
            lines.append(f"\n# {target}")
            lines += snippet.lines
        if mode != "M":
            lines.append(f"\n    GEN_MODE {_MODE_NUMBER_['M']}")

    lines.append(_FOOTER_.format(data=_DATA_SIZE_))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(lines))


def load_generators(directories : Iterable[str]) -> None:
    """
    Load the generators of the python files of directories. They are tried before those already loaded

    :param directories: Directories
    """
    provided = list(GENERATORS)
    GENERATORS.clear()
    for d in map(Path, directories):
        if not d.is_dir():
            raise ValueError(f"generators must be directories: {d}")
        for f in sorted(d.rglob("*.py")):
            spec = importlib.util.spec_from_file_location(f.stem, f)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
    GENERATORS.extend(provided)


def generate(bins : dict[tuple[str, str, str], tuple[float, float]], g : Generator, scope : Iterable[str] = ()) -> tuple[list[tuple[Target, Snippet]], list[tuple[Target, str]]]:
    """
    Write a snippet for each bin which was not hit

    :param bins: (count, at_least) of each bin, by (covergroup, coverpoint, bin)
    :param g: Generator
    :param scope: Levels of the hierarchy to close (ISA/M, ISA/I/operands). All, if none is given
    :return: Snippets and the bin each is for, and the bins with no snippet and why
    """
    scope = [s.rstrip("/") for s in scope]
    snippets, without = [], []

    for (group, point, name), (count, at_least) in bins.items():
        if count >= at_least:
            continue
        if scope and not any(group == s or group.startswith(s + "/") for s in scope):
            continue

        target = Target(group, point, name)
        reason = "no generator for the covergroup"
        snippet = None
        for pattern, fn in GENERATORS:
            match = pattern.fullmatch(group)
            if match is None:
                continue
            reason = "no snippet for the bin"
            try:
                snippet = fn(g, target, **match.groupdict())
            except NoSnippet as e:
                reason = str(e)
                break
            if snippet is not None:
                break

        if snippet is not None:
            snippets.append((target, snippet))
        else:
            without.append((target, reason))

    return snippets, without


def _level_(group : str) -> str:
    """Level of the hierarchy a covergroup is summarised under : ISA/I/operands/add is ISA/I/operands"""
    parts = group.split("/")
    return "/".join(parts[:3] if len(parts) > 3 else parts[:max(len(parts) - 1, 1)] if len(parts) > 2 else parts)


def main() -> None:
    ref_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "instr_dict.json")

    parser = argparse.ArgumentParser(description="Write a test which hits the bins a coverage report shows as missed : a snippet of assembly for each")
    parser.add_argument("coverage", nargs="+", help="coverage.json files, or directories of them. They are merged")
    parser.add_argument("--output", default="closure.S", help="Assembly file to write (default: closure.S)")
    parser.add_argument("--scope", nargs="*", action="extend", default=[], help="Levels of the hierarchy to close (e.g. ISA/M ISA/I/operands). Default: all")
    parser.add_argument("--generators", nargs="*", action="extend", default=[], help="List of directories of python files containing generators, in addition to those provided")
    parser.add_argument("--entry", default="main", help="Name of the function the test is (default: main)")
    parser.add_argument("--missing", default=None, help="File to write the bins which have no snippet to, each with the reason")
    parser.add_argument("--no-default-generators", action="store_true", help="Do not load the generators provided with the tool")
    parser.add_argument("--clint", type=lambda v: int(v, 0), default=0x2000000, help="Address of the core local interruptor, whose timer ends a wfi (default: 0x2000000)")
    parser.add_argument("--ref", type=str, default=ref_path, help=f"Pointer to instr_dict.json (default: {ref_path})")
    parser.add_argument("--verbose", action="store_true", help="List the bins which have no snippet")
    args = parser.parse_args()

    try:
        bins = read_bins(args.coverage)
        base, _ = infer_isa(bins, args.ref)
        if not args.no_default_generators:
            load_generators([os.path.join(os.path.dirname(os.path.abspath(__file__)), "coverage_generators")])
        load_generators(args.generators)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"ERROR : {e}")
        sys.exit(1)

    from ._coverage import flen, modes, xlen

    g = Generator(xlen(), flen(), modes(), args.clint)
    snippets, without = generate(bins, g, args.scope)

    missing = sum(1 for count, at_least in bins.values() if count < at_least)
    covered = f"{len(snippets)} of the {len(snippets) + len(without)} bins missed by {', '.join(args.coverage)}"
    write_test(args.output, snippets, g.modes, args.entry, covered, args.clint)

    if args.missing is not None:
        with open(args.missing, "w") as f:
            for target, reason in without:
                f.write(f"{target} : {reason}\n")

    # Summary, by level of the hierarchy
    levels = {}
    for target, _ in snippets:
        levels.setdefault(_level_(target.group), [0, 0])[0] += 1
    for target, _ in without:
        levels.setdefault(_level_(target.group), [0, 0])[1] += 1

    print(f"{base}, modes {' '.join(g.modes)} : {len(bins)} bins, {missing} missed" + (f", {len(snippets) + len(without)} of them in {' '.join(args.scope)}" if args.scope else ""))
    width = max([len(k) for k in levels] + [5])
    print(f"{'Level':<{width}}  {'Snippets':>8}  {'None':>8}")
    for level, (made, none) in levels.items():
        print(f"{level:<{width}}  {made:>8}  {none:>8}")
    print(f"{'Total':<{width}}  {len(snippets):>8}  {len(without):>8}")

    if args.verbose:
        for target, reason in without:
            print(f"No snippet : {target} : {reason}")

    print(f"Wrote {args.output} : {len(snippets)} snippets" + (f". {len(without)} bins have none" if without else ""))


__all__ = [
    "GENERATORS",
    "Generator",
    "NoSnippet",
    "Snippet",
    "Target",
    "generator",
    "encode",
    "encoding_of",
    "class_value",
    "float_bits",
    "compute",
    "default_value",
    "operand_value",
    "default_value",
    "read_bins",
    "infer_isa",
    "generate",
    "write_test",
    "load_generators",
]
