import re

from ._elf import INSTRUCTIONS, MEMORY
from ._instr import Instruction
from ._trace import TRACE, Trace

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

# Mode an environment call was made from
_ECALL_ = {"user_ecall": "U", "supervisor_ecall": "S", "virtual_supervisor_ecall": "S", "machine_ecall": "M"}

# Exception code of each trap
_CAUSES_ = {
    "instruction_address_misaligned": 0, "instruction_access_fault": 1, "illegal_instruction": 2, "breakpoint": 3,
    "load_address_misaligned": 4, "load_access_fault": 5, "store_address_misaligned": 6, "store_access_fault": 7,
    "user_ecall": 8, "supervisor_ecall": 9, "virtual_supervisor_ecall": 10, "machine_ecall": 11,
    "instruction_page_fault": 12, "load_page_fault": 13, "store_page_fault": 15,
}


# Bytes of memory which have been stored to, by address. Memory is shared by the cores
_STORED_ = {}


def _byte_(address : int) -> int:
    """Byte of memory : as last stored, otherwise as the elf file loads it, otherwise zero"""
    if address in _STORED_:
        return _STORED_[address]
    for base, data in MEMORY:
        if base <= address < base + len(data):
            return data[address - base]
    return 0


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


def _taken_to_(state : _Core_, interrupt : bool, code : int) -> str:
    """
    Mode a trap is taken to : supervisor mode if it was raised below machine mode and is delegated,
    otherwise machine mode. Used until the first instruction of the handler commits and gives it, and
    for a handler whose first instruction traps and so never does.

    :param state: State of the core
    :param interrupt: The trap is an interrupt
    :param code: Exception or interrupt code
    :return: 'M' or 'S'
    """
    delegated = state.csrs.get("mideleg" if interrupt else "medeleg", 0)
    return "S" if state.trap_from in ("U", "S") and (delegated >> code) & 1 else "M"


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
    for name, operand in instr.encoding.operands.items():
        if operand.role in ("src", "both") and operand.kind in "xf":
            trace.src[name] = state.regs.get(f"{operand.kind}{instr.operands[name]}", 0)

    trace.frm = state.csrs.get("frm", 0)
    trace.mode = state.mode
    trace.state = state.csrs

    # The traps taken to reach the instruction
    trace.traps, state.traps = state.traps, []

    if core not in TRACE:
        TRACE[core] = trace
    if state.last is not None:
        state.last.link(trace)
    state.last = trace

    return trace


def _commit_log_(state : _Core_, trace : Trace | None, mode : int, log : str) -> None:
    """
    Apply the commit log of an instruction to the state of the core, and to its trace element

    :param state: State of the core
    :param trace: Trace element, None if the instruction is not traced
    :param mode: Privilege mode the instruction executed in
    :param log: Register, CSR and memory accesses
    """
    writes, csrs, mem = {}, {}, []

    # The first instruction of a trap handler. A trap is not a commit, so what it did to mstatus is
    # not logged : the mode trapped from is held in MPP (handler in M) or SPP (handler in S)
    if state.trapped:
        if state.trap_from is not None and mode in (1, 3):
            previous = {v: k for k, v in _MODES_.items()}[state.trap_from]
            mstatus = state.csrs.get("mstatus", 0)
            if mode == 3:
                mstatus = (mstatus & ~(0x3 << 11)) | (previous << 11)
            else:
                mstatus = (mstatus & ~(0x1 << 8)) | ((previous & 1) << 8)
            state.csrs = {**state.csrs, "mstatus": mstatus}

        # The mode of the handler is now known, not worked out from the delegation
        taken = trace.traps if trace is not None else state.traps
        if taken and mode in _MODES_:
            taken[-1] = (*taken[-1][:2], _MODES_[mode])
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

    # What the instruction changed : a write of the value already held changes nothing
    changes = {r for r, v in writes.items() if state.regs.get(r, 0) != v}
    csr_changes = {c for c, v in csrs.items() if state.csrs.get(c, None) != v}
    stored = False
    for address, data, size in mem:
        for i in range(size or 0):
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
    mnemonic = trace.instr.encoding.mnemonic if trace is not None else None
    if mnemonic in ("mret", "sret"):
        state.mode = None
        if "mstatus" in old:
            previous = (old["mstatus"] >> 11) & 0x3 if mnemonic == "mret" else (old["mstatus"] >> 8) & 0x1
            state.mode = _MODES_.get(previous, None)

    if trace is None:
        return

    trace.mode = _MODES_.get(mode, None)
    trace.committed = True
    trace.writes = writes
    trace.csr = csrs
    trace.mem = mem
    trace.changes = changes
    trace.csr_changes = csr_changes
    trace.stored = stored
    trace.fflags = state.csrs.get("fflags", 0) & ~old.get("fflags", 0) if "fflags" in csrs or "fcsr" in csrs else 0

    for name, operand in trace.instr.encoding.operands.items():
        if operand.role in ("dst", "both") and operand.kind in "xf":
            register = f"{operand.kind}{trace.instr.operands[name]}"
            if register in writes:
                trace.dst[name] = writes[register]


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
    wrote : the registers are followed from reset, and memory from the contents of the elf file.

    :param fname: Filename of trace to parse
    :type fname: str
    :return: Number of instructions which were traced, ignored (outside the elf file),
             modified (differ from the elf file), committed and trapped
    :rtype: dict[str, int]
    """
    cores = {}
    _STORED_.clear()
    stats = {"traced": 0, "ignored": 0, "modified": 0, "committed": 0, "trapped": 0}

    with open(fname) as f:
        for line in f:
            # Instruction about to be executed
            m = _pattern_.search(line)
            if m:
                core, pc, encoding = int(m.group(1)), int(m.group(2), 16), int(m.group(3), 16)
                state = cores.setdefault(core, _Core_())

                instr = _lookup_(pc, encoding, stats)
                state.pending = _fetch_(state, core, instr, stats) if instr is not None else None
                state.fetched = pc
                continue

            # Instruction completed
            m = _commit_.search(line)
            if m:
                core, mode, pc, encoding = int(m.group(1)), int(m.group(2)), int(m.group(3), 16), int(m.group(4), 16)
                state = cores.setdefault(core, _Core_())

                if state.fetched == pc:
                    trace = state.pending
                else:
                    # A log of commits only : there was no line for the instruction about to be executed
                    instr = _lookup_(pc, encoding, stats)
                    trace = _fetch_(state, core, instr, stats) if instr is not None else None

                if trace is not None:
                    stats["committed"] += 1
                _commit_log_(state, trace, mode, m.group(5))
                state.pending = None
                state.fetched = None
                continue

            # Instruction trapped
            m = _exception_.search(line)
            if m:
                core, trap, pc = int(m.group(1)), m.group(2), int(m.group(3), 16)
                state = cores.setdefault(core, _Core_())

                trace = state.pending
                state.trapped = True
                state.trap_from = _ECALL_.get(trap, state.mode)
                if trap in _CAUSES_:
                    state.traps.append((False, _CAUSES_[trap], _taken_to_(state, False, _CAUSES_[trap])))
                if trace is not None and trace.instr.pc == pc:
                    trace.committed = False
                    trace.trap = trap
                    trace.mode = state.trap_from
                    stats["trapped"] += 1
                    state.trap_trace = trace

                # The mode of the handler is that of its first instruction to commit. Until then, it is
                # worked out from the delegation
                state.mode = state.traps[-1][2] if trap in _CAUSES_ and state.trap_from is not None else None
                state.pending = None
                state.fetched = None
                continue

            # Interrupt taken, in place of the instruction which was next. No instruction trapped
            m = _interrupt_.search(line)
            if m:
                state = cores.setdefault(int(m.group(1)), _Core_())
                state.trapped = True
                state.trap_from = state.mode
                state.traps.append((True, int(m.group(2)), _taken_to_(state, True, int(m.group(2)))))
                state.mode = state.traps[-1][2] if state.trap_from is not None else None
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

    return stats


__all__ = [
    "parse_spike_log",
    ]
