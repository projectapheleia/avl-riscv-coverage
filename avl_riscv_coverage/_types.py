# Copyright 2025 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : the type of an instruction, and the registers and memory it uses

"""
The type of an instruction, and what it reads and writes

Coverage of the sequence of instructions (hazards) is of types of instruction, not of every
instruction : what matters to a pipeline is that a branch used the result of a load, not which
branch and which load. The type of an instruction says where in a pipeline its result is produced
and its operands are needed.

The registers an instruction uses are those of its encoding and those it implies : the stack
pointer of c.lwsp, the link register of c.jal.
"""

from __future__ import annotations

import re

from ._instr import Instruction
from ._isa import Encoding
from ._trace import Trace

INSTRUCTION_TYPES = {
    "computational": "an integer computational instruction (add, shift, compare, lui ...)",
    "multiply": "an integer multiplication",
    "divide": "an integer division or remainder",
    "load": "a load to an integer register",
    "store": "a store of an integer register",
    "branch": "a conditional branch",
    "jump": "a jump (jal, jalr)",
    "atomic": "an atomic instruction (load-reserved, store-conditional, atomic memory operation)",
    "csr": "a CSR instruction",
    "system": "a system instruction (fence, ecall, trap return, sfence.vma ...)",
    "float_load": "a load to a floating point register",
    "float_store": "a store of a floating point register",
    "float_computational": "a floating point computational instruction (add, multiply, fused multiply-add, minimum, sign injection ...)",
    "float_divide": "a floating point division or square root",
    "float_compare": "a floating point comparison or classify",
    "float_convert": "a floating point conversion or move",
    "vector": "a vector instruction",
    "other": "an instruction of an extension which has no type yet",
}
"""Types of instruction, in the order of the coverage, and what each is"""

_LOADS_ = {"lb", "lh", "lw", "ld", "lbu", "lhu", "lwu"}
_STORES_ = {"sb", "sh", "sw", "sd"}
_BRANCHES_ = {"beq", "bne", "blt", "bge", "bltu", "bgeu"}
_SYSTEM_ = {"fence", "fence.tso", "pause", "ecall", "ebreak"}

# Compressed instructions which are not computational
_COMPRESSED_ = {
    "c.lw": "load", "c.ld": "load", "c.lwsp": "load", "c.ldsp": "load", "c.lbu": "load", "c.lh": "load", "c.lhu": "load",
    "c.sw": "store", "c.sd": "store", "c.swsp": "store", "c.sdsp": "store", "c.sb": "store", "c.sh": "store",
    "c.flw": "float_load", "c.fld": "float_load", "c.flwsp": "float_load", "c.fldsp": "float_load",
    "c.fsw": "float_store", "c.fsd": "float_store", "c.fswsp": "float_store", "c.fsdsp": "float_store",
    "c.beqz": "branch", "c.bnez": "branch",
    "c.j": "jump", "c.jal": "jump", "c.jr": "jump", "c.jalr": "jump",
    "c.ebreak": "system",
    "c.mul": "multiply",
}

# Registers an instruction uses which its encoding does not name : operand -> (register file, register)
_IMPLICIT_ = {
    "c.addi4spn": {"rs1": ("x", 2)},
    "c.addi16sp": {"rs1": ("x", 2), "rd": ("x", 2)},
    "c.lwsp": {"rs1": ("x", 2)}, "c.ldsp": {"rs1": ("x", 2)}, "c.flwsp": {"rs1": ("x", 2)}, "c.fldsp": {"rs1": ("x", 2)},
    "c.swsp": {"rs1": ("x", 2)}, "c.sdsp": {"rs1": ("x", 2)}, "c.fswsp": {"rs1": ("x", 2)}, "c.fsdsp": {"rs1": ("x", 2)},
    "c.jal": {"rd": ("x", 1)},
    "c.jalr": {"rd": ("x", 1)},
    # Zcmp : the stack pointer, and the argument registers
    "cm.push": {"rs1": ("x", 2), "rd": ("x", 2)}, "cm.pop": {"rs1": ("x", 2), "rd": ("x", 2)},
    "cm.popret": {"rs1": ("x", 2), "rd": ("x", 2)}, "cm.popretz": {"rs1": ("x", 2), "rd": ("x", 2)},
    "cm.mvsa01": {"rs1": ("x", 10), "rs2": ("x", 11)},
    "cm.mva01s": {"rd": ("x", 10)},
}

# Zcmp : the registers of a list, ra then s0 to s11, and how many of them each value of rlist names
_LISTED_ = (1, 8, 9, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27)
_LIST_LENGTH_ = {n: n - 3 for n in range(4, 15)} | {15: 13}
# The instructions which read (0) or write (1) the registers of their list
_LISTS_ = {"cm.push": 0, "cm.pop": 1, "cm.popret": 1, "cm.popretz": 1}

# Instructions whose register fields are not registers they use
_UNUSED_ = {"fence", "fence.tso", "pause", "fence.i"}

_SOURCE_ = {"x": "rs", "f": "fs", "v": "vs"}
_DESTINATION_ = {"x": "rd", "f": "fd", "v": "vd"}

_SIZES_ = {"b": 1, "h": 2, "w": 4, "d": 8, "q": 16}


def instruction_type(enc : Encoding) -> str | None:
    """
    Type of an instruction (:any:`INSTRUCTION_TYPES`)

    A compressed instruction has the type of the instruction it expands to. An instruction of an
    extension which is not known here is other.

    :param enc: Encoding of the instruction
    :return: Type, None if the encoding is not an instruction of the ISA
    :rtype: str | None
    """
    m = enc.mnemonic
    if m is None or enc.extension is None:
        return None

    tags = enc.extension.split("_")

    if m in _COMPRESSED_:
        return _COMPRESSED_[m]
    if m.startswith("c."):
        return "computational"
    if m.startswith("cm."):
        return "other"

    if any(t == "V" or t.startswith("ZV") for t in tags):
        return "vector"

    if any(t in ("F", "D", "Q") or t.startswith("ZF") for t in tags):
        if re.fullmatch(r"fl[hwdq]", m):
            return "float_load"
        if re.fullmatch(r"fs[hwdq]", m):
            return "float_store"
        if m.startswith(("fdiv", "fsqrt")):
            return "float_divide"
        if m.startswith(("feq", "flt", "fle", "fclass")):
            return "float_compare"
        if m.startswith(("fcvt", "fmv")):
            return "float_convert"
        return "float_computational"

    if any(t in ("M", "ZMMUL") for t in tags):
        return "multiply" if m.startswith("mul") else "divide"

    if any(t == "A" or t.startswith("ZA") for t in tags):
        return "atomic"

    if "ZICSR" in tags:
        return "csr"

    if tags[-1] in ("I", "E"):
        if m in _LOADS_:
            return "load"
        if m in _STORES_:
            return "store"
        if m in _BRANCHES_:
            return "branch"
        if m in ("jal", "jalr"):
            return "jump"
        return "system" if m in _SYSTEM_ else "computational"

    if tags[-1] == "H" and m.startswith(("hlv", "hsv")):
        return "load" if m.startswith("hlv") else "store"

    if tags[-1] == "ZIFENCEI" or tags[-1] == "SYSTEM" or tags[-1].startswith(("S", "H")):
        return "system"

    if tags[-1] == "B" or tags[-1].startswith(("ZB", "ZK")) or tags[-1] == "ZICOND":
        return "computational"

    return "other"


def _operand_(name : str, kind : str, source : bool) -> str:
    """Name of a register operand without what is particular to an encoding : c_rs2_n0 is rs2, rd_rs1_p is rd or rs1"""
    if not source:
        return _DESTINATION_[kind]
    number = re.search(r"s(\d)", name.replace("sreg", "s"))
    return _SOURCE_[kind] + (number.group(1) if number else "1")


def register_operands(enc : Encoding, lists : bool = False) -> tuple[dict[str, tuple[str, str | int]], dict[str, tuple[str, str | int]]]:
    """
    Registers an encoding reads and writes, those it implies included

    Each is indexed by the usual name of the operand (rs1, rs2, rs3, rd; fs1 ... fd; vs1 ... vd),
    whatever the encoding calls it, and is (register file, field) : the file is x, f or v, and the
    field is the name of the operand of the encoding, or the register number of an implied register.

    The register list of Zcmp is one operand, list, of several registers : it is given only if
    asked for, as its field is not a register. :any:`registers_used` gives its registers.

    :param enc: Encoding
    :param lists: Include the register list of cm.push, cm.pop, cm.popret and cm.popretz
    :type lists: bool
    :return: Registers read, registers written
    :rtype: tuple[dict, dict]
    """
    reads, writes = {}, {}

    if lists and enc.mnemonic in _LISTS_:
        (reads, writes)[_LISTS_[enc.mnemonic]]["list"] = ("x", "c_rlist")

    if enc.mnemonic not in _UNUSED_:
        for name, o in enc.operands.items():
            if o.role in ("src", "both"):
                reads[_operand_(name, o.kind, True)] = (o.kind, name)
            if o.role in ("dst", "both"):
                writes[_operand_(name, o.kind, False)] = (o.kind, name)

    for name, register in _IMPLICIT_.get(enc.mnemonic, {}).items():
        (writes if name == "rd" else reads)[name] = register

    return reads, writes


def registers_used(instr : Instruction) -> tuple[dict[str, tuple[str, int]], dict[str, tuple[str, int]]]:
    """
    Registers an instruction reads and writes, those it implies included

    Each is indexed by the usual name of the operand (:any:`register_operands`) and is (register
    file, register number). The integer register zero is neither read nor written.

    An operand of several registers has an entry for each, named <operand>#<register> : the
    registers of a list of Zcmp are list#1, list#8 ..., and the second register cm.mva01s,
    cm.mvsa01 and cm.popretz write is rd#<register>.

    :param instr: Instruction
    :type instr: Instruction
    :return: Registers read, registers written
    :rtype: tuple[dict, dict]
    """
    result = []
    for operands in register_operands(instr.encoding):
        used = {}
        for name, (kind, field) in operands.items():
            register = field if isinstance(field, int) else instr.operands[field]
            if (kind, register) != ("x", 0):
                used[name] = (kind, register)
        result.append(used)

    # Zcmp : the registers of the list, and the instructions which write two registers
    mnemonic = instr.encoding.mnemonic
    if mnemonic in _LISTS_:
        for register in _LISTED_[:_LIST_LENGTH_.get(instr.operands["c_rlist"], 0)]:
            result[_LISTS_[mnemonic]][f"list#{register}"] = ("x", register)
    if mnemonic == "cm.popretz":
        result[1]["rd#10"] = ("x", 10)
    elif mnemonic == "cm.mva01s":
        result[1]["rd#11"] = ("x", 11)
    elif mnemonic == "cm.mvsa01":
        result[1] = {"rd": ("x", instr.operands["c_sreg1"]), f"rd#{instr.operands['c_sreg2']}": ("x", instr.operands["c_sreg2"])}

    return result[0], result[1]


# vle8.v, vlse16.v, vluxei32.v, vlseg2e8ff.v, vsoxseg3ei64.v : indexed (i), and the width of the element or index
_VECTOR_MEMORY_ = re.compile(r"v[ls](?:s|ux|ox)?(?:seg\d)?e(i?)(\d+)(?:ff)?\.v")
# vl2re16.v, vs4r.v
_VECTOR_WHOLE_ = re.compile(r"v[ls]\dr(?:e(\d+))?\.v")


def vector_sew(state : dict[str, int]) -> int | None:
    """
    Width of a vector element, as vtype selects it

    :param state: CSRs, by name
    :type state: dict[str, int]
    :return: SEW in bits, None if vtype has not been seen written
    :rtype: int | None
    """
    return 8 << ((state["vtype"] >> 3) & 0x7) if "vtype" in state else None


def access_size(mnemonic : str | None, sew : int | None = None) -> int | None:
    """
    Size of the memory access of a load, store or atomic instruction. That of a vector load or store
    is the size of one element : each element is an access

    :param mnemonic: Instruction
    :type mnemonic: str | None
    :param sew: Width of a vector element in bits (:any:`vector_sew`), which is the size of an element
                of an indexed vector load or store
    :type sew: int | None
    :return: Size in bytes, None if the instruction does not access memory
    :rtype: int | None
    """
    if mnemonic is None:
        return None

    if mnemonic[0] == "v":
        m = _VECTOR_MEMORY_.fullmatch(mnemonic)
        if m:
            return (sew or 8) // 8 if m.group(1) else int(m.group(2)) // 8
        m = _VECTOR_WHOLE_.fullmatch(mnemonic)
        if m:
            return int(m.group(1) or 8) // 8
        return 1 if mnemonic in ("vlm.v", "vsm.v") else None

    # lr.w, sc.d, amoadd.w, amocas.b
    m = re.fullmatch(r"(?:lr|sc|amo\w+)\.([bhwdq])(?:\..*)?", mnemonic)
    if m is None:
        # lw, lbu, sd, flw, fsd, c.lwsp, c.fsdsp, c.lbu
        m = re.fullmatch(r"(?:c\.)?f?[ls]([bhwdq])u?(?:sp)?", mnemonic)
    if m is None:
        # hlv.b, hlvx.hu, hsv.d
        m = re.fullmatch(r"h[ls]vx?\.([bhwd])u?", mnemonic)
    if m is None and mnemonic in ("cm.push", "cm.pop", "cm.popret", "cm.popretz"):
        # Zcmp : registers
        from ._coverage import xlen

        return xlen() // 8
    return _SIZES_[m.group(1)] if m else None


def memory_used(trace : Trace) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """
    Memory an instruction read and wrote, as (address, size in bytes)

    Known only with the commit log, and only for an instruction which completed.

    :param trace: Trace element
    :type trace: Trace
    :return: Reads, writes
    :rtype: tuple[list, list]
    """
    reads, writes = [], []
    size = access_size(trace.instr.encoding.mnemonic, vector_sew(trace.state))
    for address, data, written in trace.mem:
        if data is not None:
            writes.append((address, written))
        elif size is not None:
            reads.append((address, size))
    return reads, writes


DISCONTINUITIES = ("taken_branch", "jump", "trap", "trap_return")
"""The ways the instructions executed are not those which follow each other in the program"""

_RETURNS_ = ("mret", "sret", "mnret", "dret")


def discontinuity(trace : Trace) -> str | None:
    """
    The discontinuity an instruction is the first instruction after (:any:`DISCONTINUITIES`)

    - taken_branch : the instruction before was a conditional branch, which was taken
    - jump : the instruction before was a jump
    - trap : the instruction before raised an exception, and this is the first instruction of the
      handler. Known only with the commit log
    - trap_return : the instruction before was a trap return

    An interrupt is not found : no instruction raised it.

    :param trace: Trace element
    :type trace: Trace
    :return: Discontinuity, None if the instruction follows the one before it in the program
    :rtype: str | None
    """
    before = trace.prev
    if before is None:
        return None
    if before.committed is False:
        return "trap"
    if before.instr.encoding.mnemonic in _RETURNS_:
        return "trap_return"

    kind = instruction_type(before.instr.encoding)
    if kind == "jump":
        return "jump"
    if kind == "branch" and trace.instr.pc != before.instr.pc + before.instr.size:
        return "taken_branch"
    return None


__all__ = [
    "INSTRUCTION_TYPES",
    "DISCONTINUITIES",
    "discontinuity",
    "instruction_type",
    "register_operands",
    "registers_used",
    "access_size",
    "vector_sew",
    "memory_used",
]
