# Copyright 2025 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : the execution log of QEMU

"""
The execution log of QEMU, as an alternative to that of spike

QEMU logs an instruction as the translation block it executes, so is run with one instruction to a
block and without chaining blocks together:

.. code-block:: bash

    qemu-system-riscv64 -M spike -cpu rv64,h=false -nographic -bios test.elf \\
        -accel tcg,one-insn-per-tb=on -d exec,cpu,fpu,int,nochain -D test.log

With more than one hart, the harts are run in turn (``-accel tcg,one-insn-per-tb=on,thread=single``) so
that what each logs is not mixed with what the others log.

- ``exec`` logs the address of each instruction about to be executed. With ``int``, which logs the
  traps, this is all that is needed for the coverage of instructions and their operands
- ``cpu`` adds the privilege mode, the integer registers and the CSRs before each instruction, and
  ``fpu`` the floating point registers. They are needed for the coverage of values, modes and exceptions

Only the reading of the log is particular to QEMU. The trace is built from what it says by the
:any:`Tracer` which builds it from the log of spike, so the trace of a program is the same from
either simulator wherever the two execute it the same way. QEMU logs less of what an instruction
did than spike, so some of it is worked out :

- the encoding of an instruction is not logged. It is read from the memory of the elf file, as the
  program has changed it
- what an instruction wrote is the difference between the registers before it and before the next
  instruction of the hart, and the registers which are its destination
- the address of a load or store is not logged. It is worked out from the instruction and its
  registers, as is the value stored
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from ._coverage import xlen
from ._csrs import CSR_INSTRUCTIONS
from ._instr import Instruction
from ._tracer import CAUSES, Tracer, accessed, read, returned
from ._types import access_size, registers_used

# Trace 0: 0x126e04180 [001411ad/0000000080000000/02c24003/ff020201] _start
_exec_ = re.compile(r"Trace\s+(\d+):\s+\S+\s+\[[0-9a-fA-F]+/([0-9a-fA-F]+)/[0-9a-fA-F]+/([0-9a-fA-F]+)\]")

# riscv_cpu_do_interrupt: hart:0, async:0, cause:0000000000000009, epc:0x8000009c, tval:0x0000000000000000, desc=supervisor_ecall
_trap_ = re.compile(r"riscv_cpu_do_interrupt:\s*hart:(\d+),\s*async:(\d+),\s*cause:([0-9a-fA-F]+),\s*epc:0x([0-9a-fA-F]+),\s*tval:0x([0-9a-fA-F]+)(?:,\s*desc=(\w+))?")

# Stopped execution of TB chain before 0x126e09100 [0000000080000044] exit
_stopped_ = re.compile(r"Stopped execution of TB chain before \S+ \[([0-9a-fA-F]+)\]")

_MODES_ = {"U": 0, "S": 1, "M": 3}

# Name of each exception, by its code
_NAMES_ = {code: name for name, code in CAUSES.items()}

# The CSRs QEMU logs, by address : the CSR a CSR instruction names
_ADDRESSES_ = {address: name for name, address in {
    "fflags": 0x001, "frm": 0x002, "fcsr": 0x003, "seed": 0x015,
    "sstatus": 0x100, "sie": 0x104, "stvec": 0x105, "scounteren": 0x106, "senvcfg": 0x10a, "sscratch": 0x140, "sepc": 0x141,
    "scause": 0x142, "stval": 0x143, "sip": 0x144, "stimecmp": 0x14d, "stimecmph": 0x15d, "satp": 0x180,
    "vsstatus": 0x200, "vsie": 0x204, "vstvec": 0x205, "vsscratch": 0x240, "vsepc": 0x241, "vscause": 0x242, "vstval": 0x243,
    "vsip": 0x244, "vstimecmp": 0x24d, "vstimecmph": 0x25d, "vsatp": 0x280,
    "mstatus": 0x300, "misa": 0x301, "medeleg": 0x302, "mideleg": 0x303, "mie": 0x304, "mtvec": 0x305, "mcounteren": 0x306,
    "menvcfg": 0x30a, "mstatush": 0x310, "medelegh": 0x312, "menvcfgh": 0x31a, "mcountinhibit": 0x320, "mscratch": 0x340,
    "mepc": 0x341, "mcause": 0x342, "mtval": 0x343, "mip": 0x344, "mtinst": 0x34a, "mtval2": 0x34b,
    "mseccfg": 0x747, "mseccfgh": 0x757,
    "hstatus": 0x600, "hedeleg": 0x602, "hideleg": 0x603, "hie": 0x604, "hcounteren": 0x606, "hgeie": 0x607, "henvcfg": 0x60a,
    "htval": 0x643, "hip": 0x644, "hvip": 0x645, "htinst": 0x64a, "hgatp": 0x680,
    "tselect": 0x7a0, "tdata1": 0x7a1, "tdata2": 0x7a2, "tdata3": 0x7a3, "tinfo": 0x7a4, "mcontext": 0x7a8,
    "mcycle": 0xb00, "minstret": 0xb02, "mcycleh": 0xb80, "minstreth": 0xb82,
    "cycle": 0xc00, "time": 0xc01, "instret": 0xc02, "cycleh": 0xc80, "timeh": 0xc81, "instreth": 0xc82,
    **{f"pmpcfg{n}": 0x3a0 + n for n in range(16)},
    **{f"pmpaddr{n}": 0x3b0 + n for n in range(64)},
    **{f"mhpmevent{n}": 0x320 + n for n in range(3, 32)},
    **{f"mhpmevent{n}h": 0x720 + n for n in range(3, 32)},
    **{f"mhpmcounter{n}": 0xb00 + n for n in range(3, 32)},
    **{f"mhpmcounter{n}h": 0xb80 + n for n in range(3, 32)},
    **{f"hpmcounter{n}": 0xc00 + n for n in range(3, 32)},
    **{f"hpmcounter{n}h": 0xc80 + n for n in range(3, 32)},
}.items()}

# CSRs which change without being written : the counters, the interrupts which are pending and
# the entropy source (seed : QEMU logs a new value each time). They are only a write of the CSR
# instruction which names them
_VOLATILE_ = re.compile(r"m?(cycle|instret|hpmcounter\d+)h?|timeh?|mip|sip|hip|vsip|hvip|hgeip|seed")

# The supervisor CSRs which, with virtualisation on (V), are those of the virtual supervisor
_GUEST_ = {name: "vs" + name[1:] for name in ("sstatus", "sie", "stvec", "sscratch", "sepc", "scause", "stval", "sip", "satp", "stimecmp", "stimecmph")}

# The fields of mstatus which are those of sstatus : with virtualisation on, QEMU logs those of the guest
_SSTATUS_ = 0x80000003000de762

# Not CSRs, and CSRs which are not traced as written when they change. A write of sstatus or sip is
# traced as one of the CSR it is a view of, a write of sie as one of mie too, and fcsr as its two fields
_UNTRACED_ = {"priv", "V", "pc", "sstatus", "sie", "fcsr"}
_VIEWS_ = {"sstatus": ("mstatus",), "sip": ("mip",), "sie": ("sie", "mie"), "fcsr": ("frm", "fflags")}

# The fields of mstatus a trap writes (MIE, MPIE, MPP, SIE, SPIE, SPP), and those of them in sstatus
_TRAP_FIELDS_ = {"mstatus": 0x19aa, "sstatus": 0x122}

# CSRs a trap changes. They are not a write of the instruction before the trap
_TRAP_ = re.compile(r"(m|s|vs)(status|statush|epc|cause|tval|tval2|tinst)|h(status|tval|tinst)")

# The number of instructions of a translation block, of the flags QEMU logs with it
_COUNT_ = 0x1ff


class _Hart_:
    """What is known of the instruction a hart executed last, until the log shows what became of it"""

    def __init__(self) -> None:
        self.next = None                # pc of the instruction whose registers are about to be logged
        self.pc = None                  # pc of the instruction about to be executed
        self.before = None              # Registers and CSRs before it, by name. None if they are not logged
        self.traps = []                 # Traps taken after it, as (interrupt, code or name, epc, tval)
        self.host = {}                  # The supervisor CSRs and mstatus, as last logged with virtualisation off


# Instructions, by encoding : the operands of an instruction do not depend on where it is
_DECODED_ = {}


def _fetch_(pc : int) -> tuple[Instruction, int]:
    """
    The instruction at an address, and its encoding

    :param pc: Address
    :return: Instruction, encoding
    """
    encoding = read(pc, 4)
    if encoding & 0b11 != 0b11:
        encoding &= 0xffff
    if encoding not in _DECODED_:
        _DECODED_[encoding] = Instruction(0, encoding)
    return _DECODED_[encoding], encoding


def _registers_(dump : dict[str, str]) -> dict[str, int]:
    """
    The integer and floating point registers of those logged

    :param dump: What was logged, by name
    :return: Values, by register ('x5', 'f10')
    """
    return {name: int(value, 16) for name, value in dump.items() if name[0] in "xf" and name[1:].isdigit()}


def _virtual_(state : _Hart_, dump : dict[str, str]) -> dict[str, str]:
    """
    The registers QEMU logged, each under the name of the CSR it is

    With virtualisation on (V) QEMU logs the CSRs of the virtual supervisor under the names of the
    supervisor CSRs they take the place of, and the supervisor fields of mstatus are those of the
    guest. The vs CSRs it logs are then not their values, and those of the supervisor are not
    logged : they are as they were when virtualisation was last off.

    :param state: Hart
    :param dump: Registers as logged, by name
    :return: Registers, by name
    """
    if int(dump.get("V", "0"), 16) == 0:
        state.host = {name: dump[name] for name in (*_GUEST_, "mstatus") if name in dump}
        # vsstatus is logged with fields which are not read from it : it is read as sstatus is
        if "vsstatus" in dump:
            dump["vsstatus"] = f"{int(dump['vsstatus'], 16) & _SSTATUS_:016x}"
        return dump

    registers = dict(dump)
    for name, guest in _GUEST_.items():
        if name in dump:
            registers[guest] = dump[name]
        if name in state.host:
            registers[name] = state.host[name]
        else:
            registers.pop(name, None)
    if "mstatus" in dump and "mstatus" in state.host:
        registers["mstatus"] = f"{(int(dump['mstatus'], 16) & ~_SSTATUS_) | (int(state.host['mstatus'], 16) & _SSTATUS_):016x}"
    return registers


def _written_(instr : Instruction, name : str, before : dict[str, str]) -> int | None:
    """
    The value a CSR instruction asked a CSR to hold : what it wrote, or what a set or clear makes of
    the value the CSR held

    :param instr: CSR instruction
    :param name: CSR it names
    :param before: Registers before the instruction
    :return: Value, None if it is not known
    """
    operand = instr.operands["zimm5"] if "zimm5" in instr.operands else int(before.get(f"x{instr.operands['rs1']}", "0"), 16)
    if instr.encoding.mnemonic.startswith("csrrw"):
        return operand
    if name not in before:
        return None
    old = int(before[name], 16)
    return old | operand if instr.encoding.mnemonic.startswith("csrrs") else old & ~operand


def _commit_(tracer : Tracer, hart : int, state : _Hart_, after : dict[str, str], trapped : bool) -> None:
    """
    An instruction completed : find what it wrote, and give it to the tracer

    :param tracer: Tracer
    :param hart: Hart
    :param state: The instruction, and the registers before it
    :param after: Registers before the next instruction of the hart
    :param trapped: A trap was taken after the instruction, and before the registers were next logged : it
                    has changed the CSRs of a trap
    """
    before = state.before
    if "priv" not in before:
        raise ValueError("the registers QEMU logged do not hold the privilege mode (priv). Use a later QEMU, or log without 'cpu' (-d exec,int,nochain)")

    instr, encoding = _fetch_(state.pc)

    mnemonic = instr.encoding.mnemonic

    # Virtualisation is on : a supervisor CSR is that of the virtual supervisor
    guest = int(before.get("V", "0"), 16) != 0

    # A CSR instruction writes the CSR it names, whatever it held
    named, asked = (), {}
    if mnemonic in CSR_INSTRUCTIONS:
        if mnemonic.startswith("csrrw") or instr.operands.get("rs1", instr.operands.get("zimm5", 0)) != 0:
            name = _ADDRESSES_.get(instr.operands["csr"], None)
            if guest:
                name = _GUEST_.get(name, name)
            named = _VIEWS_.get(name, (name,))

            # The value it holds when the registers are next logged is not what the instruction left, if
            # it changes without being written or a trap has since changed it : it is what was asked for
            value = _written_(instr, name, before) if name is not None else None
            if name == "seed":
                # A write of seed is not kept : it holds what the instruction read, if it is known
                named, read_ = (), after.get(f"x{instr.operands['rd']}", None) if instr.operands["rd"] != 0 else None
                asked = {name: int(read_, 16)} if read_ is not None else {}
            elif trapped and name in _TRAP_FIELDS_:
                # mstatus is as it is next logged, but for the fields the trap wrote
                named, fields = (), _TRAP_FIELDS_[name]
                if value is not None and "mstatus" in after:
                    asked = {"mstatus": (int(after["mstatus"], 16) & ~fields) | (value & fields)}
            elif name is not None and name not in _VIEWS_ and (_VOLATILE_.fullmatch(name) or (trapped and _TRAP_.fullmatch(name))):
                named, asked = (), ({name: value & ((1 << xlen()) - 1)} if value is not None else {})
    elif mnemonic in ("mret", "sret"):
        # A trap return writes mstatus, whatever it held
        named = ("mstatus", "mstatush")
        if guest and mnemonic == "sret":
            # Within the guest it is vsstatus. What it left is not known if a trap has since changed it
            named = ("vsstatus",) if not trapped else ()
        elif trapped or int(after.get("V", "0"), 16) != 0:
            # A return into the guest : the supervisor fields of mstatus are then not logged
            # The value it left was not logged : it is what a trap return makes of the one before it
            named = ()
            if "mstatus" in before:
                asked = {"mstatus": returned(mnemonic, int(before["mstatus"], 16), int(before.get("misa", "0"), 16))}
                if int(after.get("V", "0"), 16) != 0 and "mstatus" in state.host:
                    # ... and are from here those the return left
                    state.host["mstatus"] = after["mstatus"] = f"{asked['mstatus']:016x}"

    # Registers : those whose value changed, and those the instruction writes whatever they held
    # CSRs : those whose value changed, but for those which change without being written
    written = {f"{kind}{number}" for kind, number in registers_used(instr)[1].values()}
    writes, csrs = {}, {}
    for name, value in after.items():
        changed = before.get(name, None) != value
        if name[0] in "xf" and name[1:].isdigit():
            if name != "x0" and (changed or name in written):
                writes[name] = int(value, 16)
        elif name in named or (changed and name not in _UNTRACED_ and not _VOLATILE_.fullmatch(name) and not (trapped and _TRAP_.fullmatch(name))):
            csrs[name] = int(value, 16)

    csrs.update(asked)

    # The memory it accessed is worked out from the registers before and after it
    mem = []
    if access_size(mnemonic) is not None:
        mem = accessed(instr, _registers_(before), _registers_(after))

    tracer.commit(hart, _MODES_.get(before["priv"][-1:], 3), state.pc, encoding, instr.size, writes, csrs, mem)


def _read_log_(lines : Iterable[str], tracer : Tracer) -> None:
    """
    Read the log of QEMU, giving what it says to a tracer

    An instruction is logged before it is executed. What became of it is known from what the hart
    logs next : another instruction (it completed), an exception at its address (it trapped) or that
    it was stopped before it was executed, for an interrupt.

    :param lines: Lines of the QEMU log
    :param tracer: Tracer
    """
    harts = {}
    dump = None         # Registers being logged, by name
    last = None         # Hart of the last instruction logged

    def trap(hart : int, interrupt : bool, code : int | str, epc : int, tval : int) -> None:
        if interrupt:
            tracer.interrupt(hart, code)
        else:
            tracer.exception(hart, code, epc)

            # An environment call has no trap value
            if not code.endswith("_ecall"):
                tracer.tval(hart, tval)

    def arrive(hart : int, pc : int | None, registers : dict[str, str] | None) -> None:
        """An instruction is about to be executed, or the log has ended : the one before it completed"""
        state = harts[hart]
        if state.pc is not None:
            tracer.fetch(hart, state.pc, _fetch_(state.pc)[1])
            if state.before is not None and registers is not None:
                _commit_(tracer, hart, state, registers, bool(state.traps))
        elif registers is not None:
            # No instruction before it is waiting to complete (the log starts here, or a trap was taken) :
            # the registers are as the log gives them
            tracer.registers(hart, _registers_(registers))
        for t in state.traps:
            trap(hart, *t)
        state.pc, state.before, state.traps, state.next = pc, registers, [], None

    def close() -> None:
        """The registers have been logged : they are those of the hart they name, or of the last instruction logged"""
        nonlocal dump
        registers, dump = dump, None
        if registers is None:
            return
        pc = int(registers["pc"], 16) if "pc" in registers else None
        hart = int(registers["mhartid"], 16) if "mhartid" in registers else last
        if hart not in harts or harts[hart].next != pc:
            hart = next((h for h, s in harts.items() if s.next is not None and s.next == pc), last)
        if hart in harts and harts[hart].next is not None:
            arrive(hart, harts[hart].next, _virtual_(harts[hart], registers))

    for line in lines:
        # Registers :  mstatus  0000000a00000000, and  x0/zero 0000000000000000 x1/ra 0000000080000032 ...
        if line.startswith(" "):
            fields = line.split()
            if len(fields) == 2:
                if dump is not None and fields[0] in dump:
                    close()
                if dump is None:
                    dump = {}
                dump[fields[0]] = fields[1]
            elif dump is not None and "/" in line:
                for i in range(0, len(fields) - 1, 2):
                    dump[fields[i].split("/")[0]] = fields[i + 1]
            continue

        close()

        # Instruction about to be executed
        m = _exec_.match(line)
        if m:
            last, pc = int(m.group(1)), int(m.group(2), 16)
            if int(m.group(3), 16) & _COUNT_ != 1:
                raise ValueError("the translation blocks QEMU logged are not of one instruction. Run QEMU with -accel tcg,one-insn-per-tb=on")
            state = harts.setdefault(last, _Hart_())
            if state.next is not None:
                # The registers of the instruction before were not logged
                arrive(last, state.next, None)
            state.next = pc
            continue

        # Trap : an exception of the instruction at epc, or an interrupt taken in place of it
        m = _trap_.match(line)
        if m:
            hart, interrupt, code, epc, tval = int(m.group(1)), m.group(2) != "0", int(m.group(3), 16) & 0xfff, int(m.group(4), 16), int(m.group(5), 16)
            state = harts.setdefault(hart, _Hart_())
            if state.next is not None:
                arrive(hart, state.next, None)

            taken = (interrupt, code if interrupt else _NAMES_.get(code, m.group(6) or f"exception_{code}"), epc, tval)
            if not interrupt and state.pc == epc:
                # The instruction trapped
                tracer.fetch(hart, epc, _fetch_(epc)[1])
                trap(hart, *taken)
                state.pc = state.before = None
            elif state.pc is None:
                trap(hart, *taken)
            else:
                # The instruction completed, then the fetch of the next raised an exception or an interrupt
                # was taken. What it wrote is not known until the registers are next logged
                state.traps.append(taken)
            continue

        # The instruction logged last was not executed : an interrupt is to be taken first
        m = _stopped_.match(line)
        if m:
            pc = int(m.group(1), 16)

            # That of the hart which logged last, if it is at the address. Without its registers it is
            # still the instruction logged last (next)
            for state in sorted(harts.values(), key=lambda s: s is not harts.get(last, None)):
                if state.next == pc:
                    state.next = None
                    break
                if state.next is None and state.pc == pc:
                    state.pc = state.before = None
                    break

    close()

    # The last instruction of each hart : nothing follows to say what it wrote
    for hart, state in sorted(harts.items()):
        if state.next is not None:
            arrive(hart, state.next, None)
        arrive(hart, None, None)


def parse_qemu_log(fname : str) -> dict[str, int]:
    """
    Parse the execution log of QEMU to generate linked list of Trace elements

    QEMU is run with one instruction to a translation block, without chaining:
    ``-accel tcg,one-insn-per-tb=on -d exec,cpu,fpu,int,nochain -D <log>``, and with ``thread=single``
    if it has more than one hart.

    The log of ``-d exec,int,nochain`` gives the instructions executed and the traps taken. With
    ``cpu`` the privilege mode, register values, CSR writes and memory accesses of each instruction
    are also traced, and with ``fpu`` the values of the floating point registers : what the commit log
    of spike gives (:any:`parse_spike_log`), but for the vector registers, which are not read, and the CSRs QEMU does not log.

    The log is only read here. The trace is built from what it says by a :any:`Tracer`, as it is
    for spike.

    QEMU does not log the encoding of an instruction, the registers it wrote or the memory it
    accessed. They are worked out:

    - the encoding is read from the memory of the elf file, as the stores of the program changed it
    - a register or CSR was written if its value changed, or it is the destination of the instruction
    - the address of a load or store is that of the base register and offset of the instruction, and
      the value stored that of its source register. The accesses of vector, stack (cm.push, cm.pop,
      cm.popret, cm.popretz) and cache block (cbo.zero) instructions are not found, and a
      store-conditional whose result is discarded (to x0) is taken to have stored. Without ``fpu``
      the store of a floating point register is not found
    - the last instruction of a hart in the log has nothing after it to say what it wrote

    :param fname: Filename of trace to parse
    :type fname: str
    :return: Number of instructions which were traced, ignored (outside the elf file),
             modified (differ from the elf file), committed and trapped
    :rtype: dict[str, int]
    """
    _DECODED_.clear()
    tracer = Tracer()
    with open(fname) as f:
        _read_log_(f, tracer)
    return tracer.end()


__all__ = [
    "parse_qemu_log",
    ]
