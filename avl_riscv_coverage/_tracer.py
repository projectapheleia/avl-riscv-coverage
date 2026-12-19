# Copyright 2025 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : the trace, built from what a simulator logged

"""
The trace, built from what a simulator logged

The log of each simulator is read by its own parser (:any:`parse_spike_log`, :any:`parse_qemu_log`),
which does no more than find what the log says : an instruction is about to be executed, it
completed and wrote these registers, it raised an exception, an interrupt was taken. Each is given
to a :any:`Tracer`, which is all that the parsers share and all that knows what a trace is. It follows
the registers, CSRs, privilege mode and memory of each core, and makes the linked list of
:any:`Trace` elements.

What a log does not say, but the architecture does, is also here for any parser which needs it :
the memory an instruction accessed (:any:`accessed`) and what a trap return makes of mstatus
(:any:`returned`).
"""

from __future__ import annotations

import re

from ._coverage import xlen
from ._csrs import CSR_INSTRUCTIONS
from ._elf import EXECUTABLE, INSTRUCTIONS, MEMORY
from ._instr import Instruction
from ._memory import PAGE, Access, access
from ._trace import TRACE, Trace
from ._types import access_size, registers_used, vector_sew

_MODES_ = {0: "U", 1: "S", 3: "M"}

# Interrupts of the hypervisor extension : virtual supervisor software, timer and external, and supervisor guest external
_GUEST_INTERRUPTS_ = (2, 6, 10, 12)

# Mode an environment call was made from
_ECALL_ = {"user_ecall": "U", "supervisor_ecall": "S", "virtual_supervisor_ecall": "S", "machine_ecall": "M"}

CAUSES = {
    "instruction_address_misaligned": 0, "instruction_access_fault": 1, "illegal_instruction": 2, "breakpoint": 3,
    "load_address_misaligned": 4, "load_access_fault": 5, "store_address_misaligned": 6, "store_access_fault": 7,
    "user_ecall": 8, "supervisor_ecall": 9, "virtual_supervisor_ecall": 10, "machine_ecall": 11,
    "instruction_page_fault": 12, "load_page_fault": 13, "store_page_fault": 15,
    "instruction_guest_page_fault": 20, "load_guest_page_fault": 21, "virtual_instruction": 22, "store_guest_page_fault": 23,
}
"""Exception code of each exception, by the name a trace gives it"""

# The offset of a branch or a jump to an address of the instruction
_OFFSETS_ = ("bimm12", "c_bimm9", "jimm20", "c_imm12")

_ATOMIC_ = re.compile(r"amo(\w+)\.[bhwdq]")

# sb, fsd, c.sw, c.fsdsp, hsv.b
_STORE_ = re.compile(r"(?:c\.)?f?s[bhwdq](?:sp)?|hsv\.[bhwd]")

# flw, fsd, c.fld, c.fsdsp
_FLOAT_ = re.compile(r"(?:c\.)?f[ls][hwdq](?:sp)?$")


# Bytes of memory which have been stored to, by address. Memory is shared by the cores
_STORED_ = {}

# Registers of the largest vector register group
_GROUP_ = 8


def _group_(regs : dict[str, int], register : int, vlen : int) -> int:
    """Value of a vector register group : the registers from one, the first the least significant"""
    return sum(regs.get(f"v{register + i}", 0) << (vlen * i) for i in range(min(_GROUP_, 32 - register)))


def _byte_(address : int) -> int:
    """Byte of memory : as last stored, otherwise as the elf file loads it, otherwise zero"""
    if address in _STORED_:
        return _STORED_[address]
    for base, data in MEMORY:
        if base <= address < base + len(data):
            return data[address - base]
    return 0


def read(address : int, size : int) -> int:
    """
    Little endian value held by memory : as the program last stored it, otherwise as the elf file loads it

    :param address: Address, which is physical : memory is followed where the program is loaded
    :param size: Size in bytes
    :return: Value
    """
    return sum(_byte_(address + i) << (8 * i) for i in range(size))


def _write_(address : int, size : int, value : int) -> None:
    """Change memory : a page table entry whose accessed or dirty bit the processor set"""
    for i in range(size):
        _STORED_[address + i] = (value >> (8 * i)) & 0xff


def accessed(instr : Instruction, before : dict[str, int], after : dict[str, int]) -> list[tuple[int, int | None, int | None]]:
    """
    The memory accesses of an instruction which completed, for a simulator which does not log them :
    they are worked out from the instruction and the registers

    The accesses of vector, stack (cm.push, cm.pop, cm.popret, cm.popretz) and cache block (cbo.zero)
    instructions are not found, nor one wider than an integer register (flq, fsq, amocas.q, and
    amocas.d in RV32) : they are of more than one address, or of more than a register. A
    store-conditional whose result is discarded (to x0) is taken to have stored, and what an atomic
    instruction whose result is discarded loaded is read from memory at its address, which is only
    right where that is the physical address.

    :param instr: Instruction
    :param before: Registers before the instruction, by register ('x5', 'f10')
    :param after: Registers after it
    :return: Accesses as (address, data, size in bytes). Data and size are None for a load
    """
    mnemonic = instr.encoding.mnemonic
    size = access_size(mnemonic)
    reads, writes = registers_used(instr)
    # The widest access which is of one register : a double of a floating point load or store
    widest = 8 if _FLOAT_.match(mnemonic) else xlen() // 8
    if size is None or size > widest or mnemonic.startswith(("v", "cm.")):
        return []

    def value(register : tuple[str, int] | None, state : dict[str, int]) -> int | None:
        # x0 is not a register an instruction uses
        return state.get(f"{register[0]}{register[1]}", None) if register is not None else 0

    # The base register, and the offset : the only immediate of a load or store
    base = value(reads.get("rs1", None), before)
    if base is None:
        return []
    offset = sum(v for name, v in instr.operands.items() if instr.encoding.operands[name].kind == "imm" and name not in ("aq", "rl"))
    address = (base + offset) & ((1 << xlen()) - 1)
    mask = (1 << (8 * size)) - 1

    load = [(address, None, None)]
    source = value(next((r for n, r in reads.items() if n != "rs1"), None), before)
    loaded = value(writes.get("rd", None), after) if "rd" in writes else read(address, size)

    def store(data : int | None) -> list[tuple[int, int, int]]:
        return [(address, data & mask, size)] if data is not None else []

    if mnemonic.startswith("lr."):
        return load
    if mnemonic.startswith("sc."):
        # The store was made if the result is zero
        return store(source) if loaded == 0 or "rd" not in writes else []

    atomic = _ATOMIC_.fullmatch(mnemonic)
    if atomic:
        if source is None or loaded is None:
            return load
        a, b = loaded & mask, source & mask
        sign = 1 << (8 * size - 1)
        sa, sb = (a ^ sign) - sign, (b ^ sign) - sign
        op = atomic.group(1)
        if op == "cas":
            # Stored if memory held the value of the destination
            expected = value(writes.get("rd", None), before)
            return load + (store(b) if expected is not None and expected & mask == a else [])
        result = {"swap": b, "add": a + b, "xor": a ^ b, "and": a & b, "or": a | b, "min": a if sa < sb else b, "max": a if sa > sb else b,
                  "minu": min(a, b), "maxu": max(a, b)}.get(op, None)
        return load + store(result)

    return store(source) if _STORE_.fullmatch(mnemonic) else load


def returned(mnemonic : str, mstatus : int, misa : int) -> int:
    """
    What a trap return makes of mstatus, for a simulator which does not log the value it left

    :param mnemonic: mret or sret
    :param mstatus: mstatus before the instruction
    :param misa: misa, which says if there is a user mode
    :return: mstatus after it
    """
    # The interrupt enable of the mode becomes the one held, which is set, and the mode held becomes
    # the least privileged
    ie, pie, pp, bits = (3, 7, 11, 2) if mnemonic == "mret" else (1, 5, 8, 1)
    previous = (mstatus >> pp) & ((1 << bits) - 1)
    least = 0 if misa & (1 << 20) or mnemonic == "sret" else 3
    mstatus = (mstatus & ~(1 << ie)) | (((mstatus >> pie) & 1) << ie) | (1 << pie)
    mstatus = (mstatus & ~(((1 << bits) - 1) << pp)) | ((least & ((1 << bits) - 1)) << pp)

    # A return from machine mode clears MPV, which is in mstatush in RV32
    if mnemonic == "mret" and xlen() == 64:
        mstatus &= ~(1 << 39)

    # A return to a mode below machine mode clears MPRV
    return mstatus & ~(1 << 17) if previous != 3 else mstatus


def _fetched_(state : dict[str, int], pc : int, size : int, mode : str, virtual : bool = False) -> list[Access]:
    """
    The accesses which fetched an instruction : one, or two for an instruction of four bytes which
    lies across two pages, as each half is translated

    :param state: CSRs, by name
    :param pc: Address of the instruction
    :param size: Its size in bytes
    :param mode: Privilege mode
    :param virtual: Virtualisation is on
    :return: Accesses
    """
    if size == 4 and pc % PAGE == PAGE - 2:
        halves = [access(state, "fetch", pc + 2 * i, 2, mode, None, read, _write_, virtual) for i in range(2)]
        halves[0].part, halves[1].part = "first_half", "second_half"
        return halves
    return [access(state, "fetch", pc, size, mode, None, read, _write_, virtual)]


class _Core_:
    """State of a core, followed from the registers its instructions wrote (they are 0 from reset)"""

    def __init__(self) -> None:
        self.regs = {}                  # 'x5' -> value
        self.csrs = {}                  # name -> value
        self.last = None                # Last trace element
        self.pending = None             # Trace element which has not committed or trapped yet
        self.fetched = None             # pc of the instruction about to be executed
        self.mode = None                # Mode of the next instruction, when it can be told
        self.trapped = False            # The last instruction trapped
        self.trap_from = None           # Mode it trapped from, when it can be told
        self.trap_trace = None          # Trace element which trapped, until its trap value is seen
        self.traps = []                 # (interrupt, code, mode) of the traps taken, until an instruction is traced
        self.fault = None               # Memory fault whose address (the trap value) has not been seen yet
        self.faults = []                # Fetches which raised a fault, until an instruction is traced
        self.virtual = False            # Virtualisation is on for the next instruction (the hypervisor extension)
        self.trap_virtual = False       # ... and was for the instruction which trapped
        self.partial = None             # Trace element whose commit was the last line, which an exception may follow
        self.vlen = None                # Width of a vector register


def _taken_to_(state : _Core_, interrupt : bool, code : int) -> str:
    """
    Mode a trap is taken to : supervisor mode if it was raised below machine mode and is delegated,
    otherwise machine mode. Used until the first instruction of the handler commits and gives it, and
    for a handler whose first instruction traps and so never does.

    With the hypervisor extension a trap raised with virtualisation on, and delegated again by
    hedeleg or hideleg, is taken to the virtual supervisor mode, VS.

    :param state: State of the core
    :param interrupt: The trap is an interrupt
    :param code: Exception or interrupt code
    :return: 'M', 'S' or 'VS'
    """
    delegated = state.csrs.get("mideleg" if interrupt else "medeleg", 0)
    # The interrupts of a guest are always delegated by machine mode
    if interrupt and code in _GUEST_INTERRUPTS_:
        delegated |= 1 << code
    if state.trap_from not in ("U", "S") or not (delegated >> code) & 1:
        return "M"
    if state.trap_virtual and (state.csrs.get("hideleg" if interrupt else "hedeleg", 0) >> code) & 1:
        return "VS"
    return "S"


def _mpv_(csrs : dict[str, int]) -> bool:
    """mstatus.MPV : virtualisation was on before a trap to machine mode. In mstatush in RV32"""
    return bool(csrs.get("mstatus", 0) >> 39 & 1 if xlen() == 64 else csrs.get("mstatush", 0) >> 7 & 1)


def _as_guest_(csrs : dict[str, int], mode : str, mnemonic : str | None) -> str | bool:
    """
    A load or store made with virtualisation on from a mode in which it is off : by a hypervisor
    load or store, or by machine mode with mstatus.MPRV where MPV is set and MPP is not M

    :param csrs: CSRs
    :param mode: Mode of the instruction
    :param mnemonic: Instruction
    :return: hlvx (a hypervisor load which reads what may be executed), hlv (any other hypervisor load or
             store), mprv, or False if it is not
    """
    mstatus = csrs.get("mstatus", 0)
    if (mnemonic or "").startswith("hlvx"):
        return "hlvx"
    if (mnemonic or "").startswith(("hlv", "hsv")):
        return "hlv"
    return "mprv" if mode == "M" and mstatus >> 17 & 1 == 1 and (mstatus >> 11) & 3 != 3 and _mpv_(csrs) else False


def _lookup_(pc : int, encoding : int, stats : dict[str, int]) -> Instruction | None:
    """
    Find the instruction of the elf at a pc

    What is executed in the code of the elf where it has no instruction is the instruction the trace
    gives : data placed among the code (an illegal instruction written with .word), or the middle of
    an instruction.

    :param pc: Program counter
    :param encoding: Encoding executed
    :param stats: Statistics to update
    :return: Instruction, None if the pc is outside the elf
    """
    instr = INSTRUCTIONS.get(pc, None)

    if instr is None:
        if not any(start <= pc < end for start, end in EXECUTABLE):
            stats["ignored"] += 1
            return None
        return Instruction(pc, encoding)

    # The instruction is not that of the elf
    size = 4 if (encoding & 0b11) == 0b11 else 2
    if size != instr.size or (encoding & ((1 << (8 * size)) - 1)) != instr.encoding_bytes:
        instr = Instruction(pc, encoding)
        stats["modified"] += 1

    return instr


def _fetch_(state : _Core_, core : int, instr : Instruction, stats : dict[str, int]) -> Trace:
    """
    Add an instruction to the trace of a core

    :param state: State of the core
    :param core: Core number
    :param instr: Instruction
    :param stats: Statistics to update
    :return: Trace element
    """
    trace = Trace(instr)
    stats["traced"] += 1

    # Values of the source registers, before the instruction
    vector = False
    for name, operand in instr.encoding.operands.items():
        if operand.role in ("src", "both") and operand.kind in "xf":
            trace.src[name] = state.regs.get(f"{operand.kind}{instr.operands[name]}", 0)
        elif operand.kind == "v":
            vector = True
            if operand.role in ("src", "both") and state.vlen:
                trace.src[name] = _group_(state.regs, instr.operands[name], state.vlen)

    # Zacas : rd is also read, as are the second registers of a pair (rd#<register>, rs2#<register>)
    if (instr.encoding.mnemonic or "").startswith("amocas."):
        for name, (kind, register) in registers_used(instr)[0].items():
            if name == "rd" or "#" in name:
                trace.src[name] = state.regs.get(f"{kind}{register}", 0)

    # The mask register, whether or not the instruction is masked by it
    if state.vlen and (vector or "vm" in instr.encoding.operands):
        trace.src["v0"] = state.regs.get("v0", 0)
    trace.vlen = state.vlen

    trace.frm = state.csrs.get("frm", 0)
    trace.mode = state.mode
    trace.virtual = state.virtual
    trace.state = state.csrs

    # The traps taken to reach the instruction
    trace.traps, state.traps = state.traps, []

    # A fetch which raised a fault has no instruction : it is held by the first to be traced after it
    trace.accesses, state.faults = state.faults, []

    if core not in TRACE:
        TRACE[core] = trace
    if state.last is not None:
        state.last.link(trace)
    state.last = trace

    return trace


def _commit_(state : _Core_, trace : Trace | None, mode : int, pc : int, size : int, writes : dict[str, int], csrs : dict[str, int],
             mem : list[tuple[int, int | None, int | None]]) -> None:
    """
    Apply what an instruction did to the state of the core, and to its trace element

    :param state: State of the core
    :param trace: Trace element, None if the instruction is not traced
    :param mode: Privilege mode the instruction executed in
    :param pc: Address of the instruction
    :param size: Size of the instruction in bytes
    :param writes: Registers written, by register ('x5', 'f10')
    :param csrs: CSRs written, by name
    :param mem: Memory accesses, as (address, data, size in bytes). Data and size are None for a load
    """
    # The first instruction of a trap handler. A trap is not a commit, so what it did to mstatus is
    # not a write : the mode trapped from is held in MPP (handler in M) or SPP (handler in S)
    if state.trapped:
        # A handler in machine mode is never virtual. One in supervisor mode is as the delegation gave
        if mode == 3:
            state.virtual = False
        if trace is not None:
            trace.virtual = state.virtual

        if state.trap_from is not None and mode in (1, 3):
            previous = {v: k for k, v in _MODES_.items()}[state.trap_from]
            mstatus = state.csrs.get("mstatus", 0)
            changed = {}
            if mode == 3:
                mstatus = (mstatus & ~(0x3 << 11)) | (previous << 11)
                # MPV : virtualisation was on. In mstatush in RV32
                if xlen() == 64:
                    mstatus = (mstatus & ~(1 << 39)) | (int(bool(state.trap_virtual)) << 39)
                elif "mstatush" in state.csrs or state.trap_virtual:
                    changed["mstatush"] = (state.csrs.get("mstatush", 0) & ~(1 << 7)) | (int(bool(state.trap_virtual)) << 7)
                changed["mstatus"] = mstatus
            elif state.virtual:
                # A handler in VS : the mode is held in vsstatus.SPP
                changed["vsstatus"] = (state.csrs.get("vsstatus", 0) & ~(0x1 << 8)) | ((previous & 1) << 8)
            else:
                changed["mstatus"] = (mstatus & ~(0x1 << 8)) | ((previous & 1) << 8)
                # hstatus.SPV : virtualisation was on, and SPVP the mode it was on in
                if "hstatus" in state.csrs or state.trap_virtual:
                    hstatus = (state.csrs.get("hstatus", 0) & ~(1 << 7)) | (int(bool(state.trap_virtual)) << 7)
                    if state.trap_virtual:
                        hstatus = (hstatus & ~(1 << 8)) | ((previous & 1) << 8)
                    changed["hstatus"] = hstatus
            state.csrs = {**state.csrs, **changed}

        # The mode of the handler is now known, not worked out from the delegation
        taken = trace.traps if trace is not None else state.traps
        if taken and mode in _MODES_:
            taken[-1] = (*taken[-1][:2], "VS" if mode == 1 and state.virtual else _MODES_[mode])
        state.trapped = False

    # How each access was translated and protected : the fetch, then the loads and stores. Worked out
    # for every instruction, as a translation can change memory (the accessed and dirty bits)
    mnemonic = trace.instr.encoding.mnemonic if trace is not None else None
    accesses, data_accesses = [], []
    virtual = bool(state.virtual)
    if mode in _MODES_:
        accesses = _fetched_(state.csrs, pc, size, _MODES_[mode], virtual)
        # A load or store is also made with virtualisation on by a hypervisor load or store, and by
        # machine mode with MPRV where MPV is set
        guest = virtual or _as_guest_(state.csrs, _MODES_[mode], mnemonic)
        for address, data, written in mem:
            kind, bytes_ = ("load", access_size(mnemonic, vector_sew(state.csrs)) or 1) if data is None else ("store", written)
            data_accesses.append(access(state.csrs, kind, address, bytes_, _MODES_[mode], None, read, _write_, guest))
        accesses += data_accesses

    # The flags a floating point instruction raises are accrued in fflags : it is written by one only
    # where a flag which was clear is set. A simulator may log the raising of a flag which was already
    # set as a write (spike), which no processor can tell from no write
    if mnemonic not in CSR_INSTRUCTIONS and csrs.get("fflags", None) == state.csrs.get("fflags", 0):
        csrs = {name: value for name, value in csrs.items() if name != "fflags" and (name != "fcsr" or value != state.csrs.get("fcsr", 0))}

    # What the instruction changed : a write of the value already held changes nothing
    changes = {r for r, v in writes.items() if state.regs.get(r, 0) != v}
    csr_changes = {c for c, v in csrs.items() if state.csrs.get(c, None) != v}
    stored = False
    for n, (address, data, written) in enumerate(mem):
        # Memory is followed by physical address, where the translation is known
        if data_accesses and data_accesses[n].known and data_accesses[n].physical is not None:
            address = data_accesses[n].physical
        for i in range(written or 0):
            byte = (data >> (8 * i)) & 0xff
            stored |= _byte_(address + i) != byte
            _STORED_[address + i] = byte

    # The CSRs are held by the trace elements (state), so are replaced and not changed
    old = state.csrs
    state.regs.update(writes)
    if csrs:
        state.csrs = {**state.csrs, **csrs}
    if "fcsr" in csrs:
        state.csrs["frm"] = (csrs["fcsr"] >> 5) & 0x7
        state.csrs["fflags"] = csrs["fcsr"] & 0x1f
    elif "frm" in csrs or "fflags" in csrs:
        # A write of fcsr is logged as its two fields : fcsr is what they make
        csrs["fcsr"] = state.csrs["fcsr"] = (state.csrs.get("frm", 0) << 5) | state.csrs.get("fflags", 0)

    # Mode of the next instruction. A trap return goes to the mode held in mstatus
    state.mode = _MODES_.get(mode, None)
    if mnemonic in ("mret", "sret"):
        state.mode = None
        if mnemonic == "sret" and virtual:
            # Within the guest : the mode is held in vsstatus, and virtualisation stays on
            state.mode = _MODES_[(old.get("vsstatus", 0) >> 8) & 0x1]
        elif "mstatus" in old:
            previous = (old["mstatus"] >> 11) & 0x3 if mnemonic == "mret" else (old["mstatus"] >> 8) & 0x1
            state.mode = _MODES_.get(previous, None)
            # Virtualisation is as it was before the trap : mstatus.MPV, unless the return is to
            # machine mode, or hstatus.SPV
            if mnemonic == "mret":
                state.virtual = previous != 3 and _mpv_(old)
            else:
                state.virtual = bool(old.get("hstatus", 0) >> 7 & 1)

    if trace is None:
        return

    trace.mode = _MODES_.get(mode, None)
    trace.committed = True
    trace.writes = writes
    trace.csr = csrs
    trace.mem = mem
    trace.accesses = trace.accesses + accesses
    trace.changes = changes
    trace.csr_changes = csr_changes
    trace.stored = stored
    trace.fflags = state.csrs.get("fflags", 0) & ~old.get("fflags", 0) if "fflags" in csrs or "fcsr" in csrs else 0

    for name, operand in trace.instr.encoding.operands.items():
        if operand.role in ("dst", "both") and operand.kind in "xf":
            register = f"{operand.kind}{trace.instr.operands[name]}"
            if register in writes:
                trace.dst[name] = writes[register]
        elif operand.role == "dst" and operand.kind == "v" and state.vlen:
            # The whole group, when any register of it was written
            first = trace.instr.operands[name]
            if any(f"v{first + i}" in writes for i in range(_GROUP_)):
                trace.dst[name] = _group_(state.regs, first, state.vlen)


class Tracer:
    """
    Builds the trace (:any:`TRACE`) from the events of a simulator log

    The events of a core are given in the order they were logged:

    - :any:`Tracer.registers` : the values the registers hold, where they are not those the instructions before wrote
    - :any:`Tracer.fetch` : an instruction is about to be executed
    - :any:`Tracer.commit` : it completed, with what it wrote. Without a fetch before it, the instruction is
      traced by its commit
    - :any:`Tracer.exception` then :any:`Tracer.tval` : it raised an exception, or the fetch of an instruction did
    - :any:`Tracer.trap` : it trapped, for a reason the trace does not give
    - :any:`Tracer.interrupt` : an interrupt was taken in place of the next instruction
    - :any:`Tracer.end` : the log has ended. It gives the number of instructions traced

    Only instructions executed from the elf file are traced. Where the encoding executed is not that
    of the elf file (self modifying code) the encoding executed is used.
    """

    def __init__(self, vlen : int | None = None) -> None:
        """
        :param vlen: Width of a vector register in bits, None if the log has no vector register, or they are not read from it
        """
        # A trace is of one log : anything traced before is dropped
        TRACE.clear()
        _STORED_.clear()
        self.cores = {}
        self.vlen = vlen

        # Trace elements, until an instruction is seen to complete with what it wrote
        self._traced_ = []
        self._commits_ = False
        self.stats = {"traced": 0, "ignored": 0, "modified": 0, "committed": 0, "trapped": 0}
        """Number of instructions which were traced, ignored (outside the elf file), modified (differ from the elf file), committed and trapped"""

    def _core_(self, core : int) -> _Core_:
        """State of a core"""
        if core not in self.cores:
            self.cores[core] = _Core_()
            self.cores[core].vlen = self.vlen
        return self.cores[core]

    def csr(self, core : int, name : str) -> int:
        """
        The value of a CSR of a core, as the trace has followed it : 0 before it is seen written

        :param core: Core number
        :param name: CSR name ('mstatus')
        """
        return self._core_(core).csrs.get(name, 0)

    def last(self, core : int) -> Trace | None:
        """
        The instruction traced last on a core, None before the first

        :param core: Core number
        """
        return self._core_(core).last

    def end(self) -> dict[str, int]:
        """
        The log has ended

        Without what the instructions wrote (the commit log of spike, the registers of QEMU) the
        registers were never seen written : the values of the sources are not known, and are not the
        zeros of reset. They are left out, but for x0.

        :return: Number of instructions which were traced, ignored (outside the elf file), modified (differ from the elf file), committed and trapped
        """
        if not self._commits_:
            for trace in self._traced_:
                operands, numbers = trace.instr.encoding.operands, trace.instr.operands
                trace.src = {name: 0 for name in trace.src if name in operands and operands[name].kind == "x" and numbers[name] == 0}
        self._traced_ = []
        return self.stats

    def registers(self, core : int, values : dict[str, int]) -> None:
        """
        The registers of a core hold these values, which no instruction given to the tracer wrote : those
        of a simulator which logs them, where its log starts after the core does

        :param core: Core number
        :param values: Values, by register ('x5', 'f10')
        """
        self._core_(core).regs.update(values)

    def fetch(self, core : int, pc : int, encoding : int) -> None:
        """
        An instruction is about to be executed

        :param core: Core number
        :param pc: Address of the instruction
        :param encoding: Its encoding
        """
        state = self._core_(core)

        instr = _lookup_(pc, encoding, self.stats)
        state.pending = _fetch_(state, core, instr, self.stats) if instr is not None else None
        state.fetched = pc
        if state.pending is not None and not self._commits_:
            self._traced_.append(state.pending)
        state.partial = None

    def commit(self, core : int, mode : int, pc : int, encoding : int, size : int, writes : dict[str, int], csrs : dict[str, int],
               mem : list[tuple[int, int | None, int | None]]) -> None:
        """
        An instruction completed

        :param core: Core number
        :param mode: Privilege mode it executed in (3 : M, 1 : S, 0 : U)
        :param pc: Address of the instruction
        :param encoding: Its encoding
        :param size: Its size in bytes
        :param writes: Registers written, by register ('x5', 'f10')
        :param csrs: CSRs written, by name
        :param mem: Memory accesses, as (address, data, size in bytes). Data and size are None for a load
        """
        state = self._core_(core)

        if state.fetched == pc:
            trace = state.pending
        else:
            # A log of commits only : the instruction was not given before it was executed
            instr = _lookup_(pc, encoding, self.stats)
            trace = _fetch_(state, core, instr, self.stats) if instr is not None else None

        self._commits_ = True
        if trace is not None:
            self.stats["committed"] += 1
        _commit_(state, trace, mode, pc, size, writes, csrs, mem)
        state.pending = None
        state.fetched = None
        state.partial = trace

    def exception(self, core : int, trap : str, pc : int) -> None:
        """
        An instruction raised an exception, or the fetch of an instruction did

        :param core: Core number
        :param trap: Exception ('illegal_instruction', 'load_page_fault' ...)
        :param pc: Address of the instruction
        """
        state = self._core_(core)

        trace = state.pending

        # A vector load or store which raised an exception after its first element : what it
        # had done is given as a commit, then the exception. It did not complete
        partial = False
        if trace is None and state.partial is not None and state.partial.instr.pc == pc and state.partial.instr.encoding.mnemonic[:2] in ("vl", "vs"):
            trace, partial = state.partial, True
            self.stats["committed"] -= 1
        state.partial = None

        state.trapped = True
        state.trap_trace = None
        state.trap_from = _ECALL_.get(trap, state.mode)
        state.trap_virtual = state.virtual
        if trap in CAUSES:
            state.traps.append((False, CAUSES[trap], _taken_to_(state, False, CAUSES[trap])))
        if trace is not None and trace.instr.pc == pc:
            trace.committed = False
            trace.trap = trap
            trace.mode = state.trap_from
            self.stats["trapped"] += 1
            state.trap_trace = trace

            # The instruction was fetched, whatever it then raised
            if state.trap_from is not None and not partial:
                trace.accesses = trace.accesses + _fetched_(state.csrs, pc, trace.instr.size, state.trap_from, bool(state.virtual))

        # A fault of a memory access : the address is the trap value, which follows
        state.fault = None
        kind = {"instruction": "fetch", "load": "load", "store": "store"}.get(trap.split("_")[0], None)
        if kind is not None and trap.endswith(("_page_fault", "_access_fault")) and state.trap_from is not None:
            if kind == "fetch" or state.trap_trace is not None:
                state.fault = (kind, trap.split("_", 1)[1], trace if kind != "fetch" else None, state.trap_from, pc, bool(state.trap_virtual))

        # The mode of the handler is that of its first instruction to commit. Until then, it is
        # worked out from the delegation
        state.mode = state.traps[-1][2] if trap in CAUSES and state.trap_from is not None else None
        state.virtual = state.mode == "VS"
        state.mode = "S" if state.mode == "VS" else state.mode
        state.pending = None
        state.fetched = None

    def trap(self, core : int, mode : int, pc : int) -> None:
        """
        An instruction trapped, for a reason the trace does not give (the RVFI of a core)

        The instruction is traced as not having completed, with no exception. The next instruction to
        complete is the first of its handler, and gives the mode the handler is in.

        :param core: Core number
        :param mode: Privilege mode it executed in (3 : M, 1 : S, 0 : U)
        :param pc: Address of the instruction
        """
        state = self._core_(core)
        trace = state.pending
        if trace is not None and trace.instr.pc == pc:
            trace.committed = False
            trace.mode = _MODES_.get(mode, None)
            self.stats["trapped"] += 1
        state.trapped = True
        state.trap_from = None
        state.trap_virtual = state.virtual
        state.mode = None
        state.pending = None
        state.fetched = None
        state.partial = None

    def interrupt(self, core : int, code : int, pc : int | None = None) -> None:
        """
        An interrupt was taken, in place of the instruction which was next. No instruction trapped

        A log can give that instruction as about to be executed before it gives the interrupt (spike,
        of an instruction which has to wait for those before it, as a CSR instruction does). It was not
        executed, and is taken out of the trace : it is traced when it is executed, after the handler
        returns.

        :param core: Core number
        :param code: Interrupt code (7 : machine timer)
        :param pc: Address of the instruction it was taken in place of, if the log gives it
        """
        state = self._core_(core)

        # The instruction given last, at that address, which has neither completed nor trapped. A log
        # without commits does not say an instruction completed : there it was executed only if it
        # jumps to itself, as the next instruction is then at its own address
        trace = state.pending
        if pc is not None and trace is not None and trace.instr.pc == pc and trace.committed is None and state.last is trace and \
           (self._commits_ or not any(trace.instr.operands.get(name, None) == 0 for name in _OFFSETS_)):
            state.last = trace.prev
            if trace.prev is not None:
                trace.prev.next = None
            elif TRACE.get(core, None) is trace:
                del TRACE[core]
            if trace in self._traced_[-1:]:
                self._traced_.pop()
            self.stats["traced"] -= 1

            # What the instruction was given as it was traced is that of the next to be
            state.traps = trace.traps + state.traps
            state.faults = trace.accesses + state.faults

        state.trapped = True
        state.trap_from = state.mode
        state.trap_virtual = state.virtual
        state.traps.append((True, code, _taken_to_(state, True, code)))
        state.mode = state.traps[-1][2] if state.trap_from is not None else None
        state.virtual = state.mode == "VS"
        state.mode = "S" if state.mode == "VS" else state.mode
        state.pending = None
        state.fetched = None

    def tval(self, core : int, value : int) -> None:
        """
        The trap value of the exception raised last : the address of a memory access, the encoding of
        an illegal instruction

        :param core: Core number
        :param value: Trap value
        """
        state = self._core_(core)
        if state.trap_trace is not None:
            state.trap_trace.tval = value
            state.trap_trace = None

        if state.fault is not None:
            (kind, fault, trace, mode, pc, virtual), state.fault = state.fault, None
            if trace is None:
                # The fetch of an instruction, or of its second half on another page
                a = access(state.csrs, kind, value, 2, mode, fault, read, virtual=virtual)
                # Any other address is not of the instruction : the entry of a jump table (Zcmt)
                a.part = "second_half" if value == pc + 2 and pc % PAGE == PAGE - 2 else "whole"
                state.faults.append(a)
            else:
                size = access_size(trace.instr.encoding.mnemonic, vector_sew(state.csrs)) or 1
                guest = virtual or _as_guest_(state.csrs, mode, trace.instr.encoding.mnemonic)
                trace.accesses = trace.accesses + [access(state.csrs, kind, value, size, mode, fault, read, virtual=guest)]


__all__ = [
    "CAUSES",
    "Tracer",
    "accessed",
    "read",
    "returned",
    ]
