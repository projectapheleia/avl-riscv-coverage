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

from ._elf import EXTENSIONS, INSTRUCTIONS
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

    amocas reads rd as well as writing it : it is in both.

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

    # Zacas : rd is also read, the value memory is compared with
    if (enc.mnemonic or "").startswith("amocas.") and "rd" in enc.operands:
        reads["rd"] = ("x", "rd")

    return reads, writes


def registers_used(instr : Instruction) -> tuple[dict[str, tuple[str, int]], dict[str, tuple[str, int]]]:
    """
    Registers an instruction reads and writes, those it implies included

    Each is indexed by the usual name of the operand (:any:`register_operands`) and is (register
    file, register number). The integer register zero is neither read nor written.

    An operand of several registers has an entry for each, named <operand>#<register> : the
    registers of a list of Zcmp are list#1, list#8 ..., and the second register cm.mva01s,
    cm.mvsa01 and cm.popretz write is rd#<register>. An amocas of twice the width of a register
    (amocas.q, and amocas.d in RV32) uses pairs : the second registers of rd and rs2 are
    rd#<register> and rs2#<register>.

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
    if mnemonic == "amocas.q" or (mnemonic == "amocas.d" and EXTENSIONS.get("base", None) == "RV32"):
        for name in ("rd", "rs2"):
            register = instr.operands[name]
            if register != 0:
                result[0][f"{name}#{register + 1}"] = ("x", register + 1)
                if name == "rd":
                    result[1][f"rd#{register + 1}"] = ("x", register + 1)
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
        # Zalasr : lb.aq, sd.rl
        m = re.fullmatch(r"[ls]([bhwd])\.(?:aq|rl)", mnemonic)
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
      (:any:`branch_taken`)
    - jump : the instruction before was a jump, of any kind : those of the compressed extensions, of
      Zcmt (cm.jt, cm.jalt) and the returns of Zcmp (cm.popret, cm.popretz) included
    - trap : the instruction before raised an exception, and this is the first instruction of the
      handler
    - trap_return : the instruction before was a trap return

    Each has an instruction which made it, the one before. A trap which no instruction raised - an
    interrupt, or the exception of a fetch - is not one : the instruction is the first of a handler,
    whatever the instruction before it did. A branch or a jump to an address of the instruction is
    only one if this instruction is at that address (:any:`flow`).

    :any:`transfer` says more : the kind of a jump, and the traps which are not found here.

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
    if trace.traps:
        return None

    made = flow(before)
    if made is None or made == "sequential":
        return None
    return made if made in DISCONTINUITIES else "jump"


TRANSFERS = {
    "taken_branch": "a conditional branch which was taken",
    "jump": "a jump to an address of the instruction, which writes no link register (jal x0, c.j)",
    "call": "a jump to an address of the instruction, which writes a link register (jal ra, c.jal)",
    "indirect_jump": "a jump to an address in a register or a table, with no link register (jalr x0, c.jr, cm.jt)",
    "indirect_call": "a jump to an address in a register or a table, which writes a link register (jalr ra, c.jalr, cm.jalt)",
    "return": "a jump to the address in a link register, which writes none (jalr x0, ra; c.jr ra; cm.popret)",
    "coroutine_swap": "a jump to the address in one link register which writes the other (jalr ra, t0)",
    "exception": "an exception : of an instruction, or of the fetch of one",
    "interrupt": "an interrupt",
    "trap_return": "a trap return (mret, sret, mnret, dret)",
}
"""The ways control is transferred, and what each is : the instruction executed next is not the one which follows in the program"""

TRANSFER_CLASSES = ("taken_branch", "jump", "call", "return", "exception", "interrupt", "trap_return")
"""The transfers without what is particular to a jump : an indirect jump is a jump, an indirect call and a co-routine swap are a call"""

_CLASS_ = {"indirect_jump": "jump", "indirect_call": "call", "coroutine_swap": "call"}

# The link registers of the calling convention : ra and t0
_LINKS_ = (1, 5)

# The offset operand of a conditional branch, and of a jump to an address of the instruction
_BRANCH_OFFSETS_ = ("bimm12", "c_bimm9")
_JUMP_OFFSETS_ = ("jimm20", "c_imm12")

# What each instruction which transfers control does, by instruction : it is executed many times
_FLOW_ = {}


def _jump_(link : int | None, source : int | None) -> str:
    """
    Kind of a jump to the address in a register, from its registers : the table of return-address
    stack prediction hints of the unprivileged specification

    :param link: Register the return address is written to, None or 0 if there is none
    :param source: Register which holds the address, None if it is not in a register
    """
    if link in _LINKS_:
        return "coroutine_swap" if source in _LINKS_ and source != link else "indirect_call"
    return "return" if source in _LINKS_ else "indirect_jump"


def _flow_(instr : Instruction) -> tuple | None:
    """
    What an instruction which transfers control does, from its encoding alone

    :param instr: Instruction
    :return: None if it does not transfer control, otherwise one of

             - ("branch", offset)
             - ("direct", kind, offset) : a jump to an address of the instruction
             - ("indirect", kind, operand which holds the address or None, offset) : any other jump
             - ("trap_return",)
    """
    if instr in _FLOW_:
        return _FLOW_[instr]

    m, operands = instr.encoding.mnemonic, instr.operands
    kind = instruction_type(instr.encoding)
    flow = None

    if m in _RETURNS_:
        flow = ("trap_return",)
    elif kind == "branch":
        flow = ("branch", next(v for k, v in operands.items() if k in _BRANCH_OFFSETS_))
    elif m in ("jal", "c.j", "c.jal"):
        link = operands.get("rd", 1 if m == "c.jal" else 0)
        flow = ("direct", "call" if link in _LINKS_ else "jump", next(v for k, v in operands.items() if k in _JUMP_OFFSETS_))
    elif m == "jalr":
        flow = ("indirect", _jump_(operands["rd"], operands["rs1"]), "rs1", operands["imm12"])
    elif m in ("c.jr", "c.jalr"):
        name = next(k for k in operands if "rs1" in k)
        flow = ("indirect", _jump_(1 if m == "c.jalr" else 0, operands[name]), name, 0)
    elif m in ("cm.popret", "cm.popretz"):
        flow = ("indirect", "return", None, 0)
    elif m == "cm.jalt":
        # One encoding : the first 32 entries of the table are jumped to (cm.jt), the rest are called
        flow = ("indirect", "indirect_jump" if operands["c_index"] < 32 else "indirect_call", None, 0)

    _FLOW_[instr] = flow
    return flow


def transfer_made(instr : Instruction) -> str | None:
    """
    The transfer an instruction makes when it makes one (:any:`TRANSFERS`), from its encoding alone :
    taken_branch for a conditional branch, the kind of a jump, trap_return

    It says nothing of whether the transfer was made : :any:`flow` does, of an instruction which was
    executed. It is what an instruction which raised an exception was about to do.

    :param instr: Instruction
    :type instr: Instruction
    :return: Transfer, None if the instruction never makes one
    :rtype: str | None
    """
    made = _flow_(instr)
    return None if made is None else "trap_return" if made[0] == "trap_return" else "taken_branch" if made[0] == "branch" else made[1]


def _width_() -> int:
    from ._coverage import xlen

    return xlen()


def branch_taken(trace : Trace) -> bool | None:
    """
    Whether a conditional branch was taken

    It is told from the instruction executed next. Where that says nothing - the branch is to the
    instruction which follows it, or a trap was taken after it - it is told from the values
    compared, which only the commit log gives.

    :param trace: Trace element of the branch
    :type trace: Trace
    :return: None if the instruction is not a branch, did not complete, or it cannot be told
    :rtype: bool | None
    """
    instr = trace.instr
    flow = _flow_(instr)
    if flow is None or flow[0] != "branch" or trace.committed is False:
        return None

    after = trace.next
    if flow[1] != instr.size and after is not None and not after.traps:
        if after.instr.pc == instr.pc + flow[1]:
            return True
        # Neither address : something was executed between the two which is not in the trace
        return False if after.instr.pc == instr.pc + instr.size else None

    values = [v for k, v in trace.src.items() if "rs" in k]
    m = instr.encoding.mnemonic
    if m in ("c.beqz", "c.bnez"):
        values.append(0)
    if len(values) != 2 or None in values:
        return None

    width = _width_()
    a, b = (v & ((1 << width) - 1) for v in (trace.src.get("rs1", values[0]), trace.src.get("rs2", values[1])))
    if m in ("blt", "bge"):
        a, b = (v - (1 << width) if v >> (width - 1) else v for v in (a, b))
    return {"beq": a == b, "c.beqz": a == b, "bne": a != b, "c.bnez": a != b, "blt": a < b, "bltu": a < b, "bge": a >= b, "bgeu": a >= b}.get(m, None)


def successor(trace : Trace) -> int | None:
    """
    Address of the instruction which follows an instruction in execution, as the instruction and the
    values of its operands give it : the next in the program, the target of a taken branch or of a
    jump

    It is where a trap taken after the instruction interrupted the program, which the trace does
    not say : an interrupt is taken in place of the instruction here.

    :param trace: Trace element
    :type trace: Trace
    :return: None if the instruction did not complete or it cannot be told : the values of a branch or
             a jump are not known (there is no commit log), or the address is read from memory (a trap
             return, a jump through a table, cm.popret)
    :rtype: int | None
    """
    instr = trace.instr
    if trace.committed is False:
        return None

    flow = _flow_(instr)
    if flow is None:
        return instr.pc + instr.size
    if flow[0] == "branch":
        taken = branch_taken(trace)
        return None if taken is None else instr.pc + (flow[1] if taken else instr.size)
    if flow[0] == "direct":
        return instr.pc + flow[2]
    if flow[0] == "indirect" and trace.src.get(flow[2], None) is not None:
        return (trace.src[flow[2]] + flow[3]) & ((1 << _width_()) - 2)
    return None


def flow(trace : Trace) -> str | None:
    """
    How control left an instruction which completed : to the next instruction of the program
    (sequential), or by the transfer it made (:any:`TRANSFERS`)

    A trap taken after the instruction is not a transfer it made. A branch or a jump to an address of
    the instruction is only counted if the instruction executed next is at that address : if it is
    not, something was executed between the two which the trace does not have (an interrupt which was
    not traced).

    :param trace: Trace element
    :type trace: Trace
    :return: sequential or the transfer. None if the instruction trapped, or it cannot be told
    :rtype: str | None
    """
    if trace.committed is False:
        return None

    made = _flow_(trace.instr)
    if made is None:
        return "sequential"
    if made[0] == "trap_return":
        return "trap_return"
    if made[0] == "branch":
        taken = branch_taken(trace)
        return None if taken is None else "taken_branch" if taken else "sequential"
    if made[0] == "direct":
        after = trace.next
        if after is not None and not after.traps and after.instr.pc != trace.instr.pc + made[2]:
            return None
    return made[1]


def transfer(trace : Trace) -> str | None:
    """
    The transfer of control which reached an instruction (:any:`TRANSFERS`) : what it is the first
    instruction after

    A trap is known from the traps taken to reach the instruction (``traps``), so an interrupt is
    found, as is an exception of a fetch, which no instruction raised. Where several were taken with
    no instruction between them it is the last. Without them (the RVFI of a core) an instruction after
    one which trapped is after an exception.

    It is finer than :any:`discontinuity`, which the hazard coverage uses : a jump is one of six
    kinds, and a trap which no instruction raised is found.

    :param trace: Trace element
    :type trace: Trace
    :return: Transfer, None if the instruction follows the one before it in the program, or it cannot be told
    :rtype: str | None
    """
    if trace.traps:
        return "interrupt" if trace.traps[-1][0] else "exception"

    before = trace.prev
    if before is None:
        return None
    if before.committed is False:
        return "exception"

    made = flow(before)
    return None if made == "sequential" else made


def transfer_class(kind : str | None) -> str | None:
    """
    A transfer without what is particular to a jump (:any:`TRANSFER_CLASSES`)

    :param kind: Transfer (:any:`TRANSFERS`), or anything else, which is returned as it is
    :type kind: str | None
    :return: Class
    :rtype: str | None
    """
    return _CLASS_.get(kind, kind)


def not_executed(trace : Trace) -> Instruction | None:
    """
    The instruction which would have been executed after an instruction, and was not, because a
    transfer was made in its place

    After an instruction which made a transfer or raised an exception it is the next in the program.
    After one which an interrupt followed it is the instruction the interrupt was taken in place of
    (:any:`successor`).

    :param trace: Trace element of the instruction before the transfer
    :type trace: Trace
    :return: Instruction of the elf file, None if there is none there, it was executed, or it cannot be told
    :rtype: Instruction | None
    """
    after = trace.next
    if after is None:
        return None

    if trace.committed is False or (flow(trace) not in (None, "sequential") and not (after.traps and after.traps[0][0])):
        instr = trace.instr.next
    else:
        address = successor(trace)
        instr = INSTRUCTIONS.get(address, None) if address is not None else None

    return instr if instr is not None and instr.pc != after.instr.pc else None


__all__ = [
    "INSTRUCTION_TYPES",
    "DISCONTINUITIES",
    "discontinuity",
    "TRANSFERS",
    "TRANSFER_CLASSES",
    "transfer",
    "transfer_class",
    "transfer_made",
    "flow",
    "branch_taken",
    "successor",
    "not_executed",
    "instruction_type",
    "register_operands",
    "registers_used",
    "access_size",
    "vector_sew",
    "memory_used",
]
