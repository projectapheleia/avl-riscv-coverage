import re

from ._elf import INSTRUCTIONS, MEMORY
from ._instr import Instruction
from ._memory import PAGE, Access, access
from ._trace import TRACE, Trace
from ._types import access_size, vector_sew

# core   0: 0x0000000080000000 (0x00000297) auipc   t0, 0x0
_pattern_ = re.compile(
    r"core\s+(\d+):\s*0x([0-9a-fA-F]+)\s*\(0x([0-9a-fA-F]+)\)"
)

# core   0: 3 0x0000000080000000 (0x00000297) x5  0x0000000080000000 mem 0x0000000080002008 0xd3dc167e
_commit_ = re.compile(
    r"core\s+(\d+):\s*(\d)\s+0x([0-9a-fA-F]+)\s*\(0x([0-9a-fA-F]+)\)(.*)"
)

# core   0: exception trap_supervisor_ecall, epc 0x000000008000009c
_exception_ = re.compile(
    r"core\s+(\d+):\s*exception\s+trap_(\w+),\s*epc\s+0x([0-9a-fA-F]+)"
)

# core   0: exception interrupt #7, epc 0x0000000080000a4c
_interrupt_ = re.compile(
    r"core\s+(\d+):\s*exception\s+interrupt\s+#(\d+),\s*epc\s+0x([0-9a-fA-F]+)"
)

# core   0:           tval 0x0000000080002001
_tval_ = re.compile(
    r"core\s+(\d+):\s*tval\s+0x([0-9a-fA-F]+)"
)

_MODES_ = {0: "U", 1: "S", 3: "M"}

# Interrupts of the hypervisor extension : virtual supervisor software, timer and external, and supervisor guest external
_GUEST_INTERRUPTS_ = (2, 6, 10, 12)

# Mode an environment call was made from
_ECALL_ = {"user_ecall": "U", "supervisor_ecall": "S", "virtual_supervisor_ecall": "S", "machine_ecall": "M"}

# Exception code of each trap
_CAUSES_ = {
    "instruction_address_misaligned": 0, "instruction_access_fault": 1, "illegal_instruction": 2, "breakpoint": 3,
    "load_address_misaligned": 4, "load_access_fault": 5, "store_address_misaligned": 6, "store_access_fault": 7,
    "user_ecall": 8, "supervisor_ecall": 9, "virtual_supervisor_ecall": 10, "machine_ecall": 11,
    "instruction_page_fault": 12, "load_page_fault": 13, "store_page_fault": 15,
    "instruction_guest_page_fault": 20, "load_guest_page_fault": 21, "virtual_instruction": 22, "store_guest_page_fault": 23,
}


# Bytes of memory which have been stored to, by address. Memory is shared by the cores
_STORED_ = {}

# core   0: 3 0x000000008000005a (0x02056407) e32 m2 l4 v8  0x100f0e0d0c0b0a090807060504030201 c8_vstart ...
_vector_ = re.compile(r"\) e\d+ mf?\d l\d+ .*?\bv\d+\s+0x([0-9a-fA-F]+)")

# Registers of the largest vector register group
_GROUP_ = 8


def _vlen_(fname : str) -> int | None:
    """Width of a vector register : that of the first one the log shows written. None if none is"""
    with open(fname) as f:
        for line in f:
            if " l" in line:
                m = _vector_.search(line)
                if m:
                    return 4 * len(m.group(1))
    return None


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


def _read_(address : int, size : int) -> int:
    """Little endian value held by memory"""
    return sum(_byte_(address + i) << (8 * i) for i in range(size))


def _write_(address : int, size : int, value : int) -> None:
    """Change memory : a page table entry whose accessed or dirty bit the processor set"""
    for i in range(size):
        _STORED_[address + i] = (value >> (8 * i)) & 0xff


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
        halves = [access(state, "fetch", pc + 2 * i, 2, mode, None, _read_, _write_, virtual) for i in range(2)]
        halves[0].part, halves[1].part = "first_half", "second_half"
        return halves
    return [access(state, "fetch", pc, size, mode, None, _read_, _write_, virtual)]


class _Core_:
    """State of a core, followed from the register writes of the commit log (spike resets registers to 0)"""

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
    from ._coverage import xlen

    return bool(csrs.get("mstatus", 0) >> 39 & 1 if xlen() == 64 else csrs.get("mstatush", 0) >> 7 & 1)


def _as_guest_(csrs : dict[str, int], mode : str, mnemonic : str | None) -> bool:
    """
    A load or store made with virtualisation on from a mode in which it is off : by a hypervisor
    load or store, or by machine mode with mstatus.MPRV where MPV is set and MPP is not M

    :param csrs: CSRs
    :param mode: Mode of the instruction
    :param mnemonic: Instruction
    :return: True if it is
    """
    mstatus = csrs.get("mstatus", 0)
    return (mnemonic or "").startswith(("hlv", "hsv")) or (mode == "M" and mstatus >> 17 & 1 == 1 and (mstatus >> 11) & 3 != 3 and _mpv_(csrs))


def _lookup_(pc : int, encoding : int, stats : dict[str, int]) -> Instruction | None:
    """
    Find the instruction of the elf at a pc

    :param pc: Program counter
    :param encoding: Encoding executed
    :param stats: Statistics to update
    :return: Instruction, None if the pc is outside the elf
    """
    instr = INSTRUCTIONS.get(pc, None)

    if instr is None:
        stats["ignored"] += 1
        return None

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


def _commit_log_(state : _Core_, trace : Trace | None, mode : int, pc : int, size : int, log : str) -> None:
    """
    Apply the commit log of an instruction to the state of the core, and to its trace element

    :param state: State of the core
    :param trace: Trace element, None if the instruction is not traced
    :param mode: Privilege mode the instruction executed in
    :param pc: Address of the instruction
    :param size: Size of the instruction in bytes
    :param log: Register, CSR and memory accesses
    """
    writes, csrs, mem = {}, {}, []

    # The first instruction of a trap handler. A trap is not a commit, so what it did to mstatus is
    # not logged : the mode trapped from is held in MPP (handler in M) or SPP (handler in S)
    if state.trapped:
        # A handler in machine mode is never virtual. One in supervisor mode is as the delegation gave
        if mode == 3:
            state.virtual = False
        if trace is not None:
            trace.virtual = state.virtual

        if state.trap_from is not None and mode in (1, 3):
            from ._coverage import xlen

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

    tokens = log.split()
    i = 0
    while i < len(tokens):
        token = tokens[i]
        value = tokens[i + 1] if i + 1 < len(tokens) else ""

        if token == "mem" and value.startswith("0x"):
            # A store is followed by its data
            data = tokens[i + 2] if i + 2 < len(tokens) and tokens[i + 2].startswith("0x") else None
            if data is None:
                mem.append((int(value, 16), None, None))
                i += 2
            else:
                mem.append((int(value, 16), int(data, 16), (len(data) - 2) // 2))
                i += 3
        elif re.fullmatch(r"[xfv]\d+", token) and value.startswith("0x"):
            writes[token] = int(value, 16)
            i += 2
        elif re.fullmatch(r"c\d+_\w+", token) and value.startswith("0x"):
            csrs[token.split("_", 1)[1]] = int(value, 16)
            i += 2
        else:
            i += 1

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
            data_accesses.append(access(state.csrs, kind, address, bytes_, _MODES_[mode], None, _read_, _write_, guest))
        accesses += data_accesses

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


def parse_spike_log(fname : str) -> dict[str, int]:
    """
    Parse spike log to generate linked list of Trace
    elements

    Only instructions executed from the elf file are traced, so the boot rom of the
    simulator is ignored. Where the trace holds a different encoding to the elf file
    (self modifying code) the encoding of the trace is used.

    The log of ``spike -l`` gives the instructions executed. With ``spike -l --log-commits``
    the privilege mode, traps, interrupts, register values and memory accesses of each instruction
    are also traced (see :any:`Trace`), and whether it changed the registers, CSRs and memory it
    wrote : the registers are followed from reset, and memory from the contents of the elf file. Each
    access to memory is translated and checked against physical memory protection (``accesses`` :
    :any:`Access`). Without ``--log-commits`` the values of the source registers are not known,
    and are left out : all but x0, which is always zero.

    :param fname: Filename of trace to parse
    :type fname: str
    :return: Number of instructions which were traced, ignored (outside the elf file),
             modified (differ from the elf file), committed and trapped
    :rtype: dict[str, int]
    """
    cores = {}
    _STORED_.clear()
    vlen = _vlen_(fname)
    stats = {"traced": 0, "ignored": 0, "modified": 0, "committed": 0, "trapped": 0}
    # Trace elements of this log, and whether it is a commit log
    traced, commits = [], False

    with open(fname) as f:
        for line in f:
            # Instruction about to be executed
            m = _pattern_.search(line)
            if m:
                core, pc, encoding = int(m.group(1)), int(m.group(2), 16), int(m.group(3), 16)
                state = cores.setdefault(core, _Core_())
                state.vlen = vlen

                instr = _lookup_(pc, encoding, stats)
                state.pending = _fetch_(state, core, instr, stats) if instr is not None else None
                state.fetched = pc
                if state.pending is not None and not commits:
                    traced.append(state.pending)
                state.partial = None
                continue

            # Instruction completed
            m = _commit_.search(line)
            if m:
                core, mode, pc, encoding = int(m.group(1)), int(m.group(2)), int(m.group(3), 16), int(m.group(4), 16)
                state = cores.setdefault(core, _Core_())
                state.vlen = vlen

                if state.fetched == pc:
                    trace = state.pending
                else:
                    # A log of commits only : there was no line for the instruction about to be executed
                    instr = _lookup_(pc, encoding, stats)
                    trace = _fetch_(state, core, instr, stats) if instr is not None else None

                commits = True
                if trace is not None:
                    stats["committed"] += 1
                _commit_log_(state, trace, mode, pc, len(m.group(4)) // 2, m.group(5))
                state.pending = None
                state.fetched = None
                state.partial = trace
                continue

            # Instruction trapped
            m = _exception_.search(line)
            if m:
                core, trap, pc = int(m.group(1)), m.group(2), int(m.group(3), 16)
                state = cores.setdefault(core, _Core_())

                trace = state.pending

                # A vector load or store which raised an exception after its first element : what it
                # had done is logged as a commit, then the exception. It did not complete
                partial = False
                if trace is None and state.partial is not None and state.partial.instr.pc == pc and state.partial.instr.encoding.mnemonic[:2] in ("vl", "vs"):
                    trace, partial = state.partial, True
                    stats["committed"] -= 1
                state.partial = None

                state.trapped = True
                state.trap_trace = None
                state.trap_from = _ECALL_.get(trap, state.mode)
                state.trap_virtual = state.virtual
                if trap in _CAUSES_:
                    state.traps.append((False, _CAUSES_[trap], _taken_to_(state, False, _CAUSES_[trap])))
                if trace is not None and trace.instr.pc == pc:
                    trace.committed = False
                    trace.trap = trap
                    trace.mode = state.trap_from
                    stats["trapped"] += 1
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
                state.mode = state.traps[-1][2] if trap in _CAUSES_ and state.trap_from is not None else None
                state.virtual = state.mode == "VS"
                state.mode = "S" if state.mode == "VS" else state.mode
                state.pending = None
                state.fetched = None
                continue

            # Interrupt taken, in place of the instruction which was next. No instruction trapped
            m = _interrupt_.search(line)
            if m:
                state = cores.setdefault(int(m.group(1)), _Core_())
                state.trapped = True
                state.trap_from = state.mode
                state.trap_virtual = state.virtual
                state.traps.append((True, int(m.group(2)), _taken_to_(state, True, int(m.group(2)))))
                state.mode = state.traps[-1][2] if state.trap_from is not None else None
                state.virtual = state.mode == "VS"
                state.mode = "S" if state.mode == "VS" else state.mode
                state.pending = None
                state.fetched = None
                continue

            # Trap value of the instruction which trapped : the address of a memory access, the
            # encoding of an illegal instruction
            m = _tval_.search(line)
            if m:
                state = cores.setdefault(int(m.group(1)), _Core_())
                if state.trap_trace is not None:
                    state.trap_trace.tval = int(m.group(2), 16)
                    state.trap_trace = None

                if state.fault is not None:
                    (kind, fault, trace, mode, pc, virtual), state.fault = state.fault, None
                    address = int(m.group(2), 16)
                    if trace is None:
                        # The fetch of an instruction, or of its second half on another page
                        a = access(state.csrs, kind, address, 2, mode, fault, _read_, virtual=virtual)
                        # Any other address is not of the instruction : the entry of a jump table (Zcmt)
                        a.part = "second_half" if address == pc + 2 and pc % PAGE == PAGE - 2 else "whole"
                        state.faults.append(a)
                    else:
                        size = access_size(trace.instr.encoding.mnemonic, vector_sew(state.csrs)) or 1
                        guest = virtual or _as_guest_(state.csrs, mode, trace.instr.encoding.mnemonic)
                        trace.accesses = trace.accesses + [access(state.csrs, kind, address, size, mode, fault, _read_, virtual=guest)]

    # Without the commit log the registers were never seen written : the values of the sources are
    # not known, and are not the zeros of reset. But for x0
    if not commits:
        for trace in traced:
            operands, numbers = trace.instr.encoding.operands, trace.instr.operands
            trace.src = {name: 0 for name in trace.src if name in operands and operands[name].kind == "x" and numbers[name] == 0}

    return stats


__all__ = [
    "parse_spike_log",
    ]
