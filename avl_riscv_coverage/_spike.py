import re

from ._tracer import Tracer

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

# core   0: 3 0x000000008000005a (0x02056407) e32 m2 l4 v8  0x100f0e0d0c0b0a090807060504030201 c8_vstart ...
_vector_ = re.compile(r"\) e\d+ mf?\d l\d+ .*?\bv\d+\s+0x([0-9a-fA-F]+)")

# x5, f10, v8 : a register written. c768_mstatus : a CSR written
_register_ = re.compile(r"[xfv]\d+")
_csr_ = re.compile(r"c\d+_\w+")


def _vlen_(fname : str) -> int | None:
    """Width of a vector register : that of the first one the log shows written. None if none is"""
    with open(fname) as f:
        for line in f:
            if " l" in line:
                m = _vector_.search(line)
                if m:
                    return 4 * len(m.group(1))
    return None


def _log_(log : str) -> tuple[dict[str, int], dict[str, int], list[tuple[int, int | None, int | None]]]:
    """
    What the commit log says an instruction did

    :param log: Register, CSR and memory accesses : x5 0x0000000080000000 c768_mstatus 0x... mem 0x0000000080002008 0xd3dc167e
    :return: Registers written by register, CSRs written by name, memory accesses as (address, data, size in bytes)
    """
    writes, csrs, mem = {}, {}, []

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
        elif _register_.fullmatch(token) and value.startswith("0x"):
            writes[token] = int(value, 16)
            i += 2
        elif _csr_.fullmatch(token) and value.startswith("0x"):
            csrs[token.split("_", 1)[1]] = int(value, 16)
            i += 2
        else:
            i += 1

    return writes, csrs, mem


def parse_spike_log(fname : str) -> dict[str, int]:
    """
    Parse spike log to generate linked list of Trace
    elements

    Only instructions executed from the elf file are traced, so the boot rom of the
    simulator is ignored. Where the trace holds a different encoding to the elf file
    (self modifying code), or the elf file has no instruction at an address of its code (data
    placed among the code, as an illegal instruction written with .word is), the encoding of the
    trace is used.

    The log of ``spike -l`` gives the instructions executed. With ``spike -l --log-commits``
    the privilege mode, traps, interrupts, register values and memory accesses of each instruction
    are also traced (see :any:`Trace`), and whether it changed the registers, CSRs and memory it
    wrote : the registers are followed from reset, and memory from the contents of the elf file. Each
    access to memory is translated and checked against physical memory protection (``accesses`` :
    :any:`Access`). Without ``--log-commits`` the values of the source registers are not known,
    and are left out : all but x0, which is always zero.

    The log is only read here. The trace is built from what it says by a :any:`Tracer`, as it is
    for any other simulator.

    :param fname: Filename of trace to parse
    :type fname: str
    :return: Number of instructions which were traced, ignored (outside the elf file),
             modified (differ from the elf file), committed and trapped
    :rtype: dict[str, int]
    """
    tracer = Tracer(_vlen_(fname))

    with open(fname) as f:
        for line in f:
            # Instruction about to be executed
            m = _pattern_.search(line)
            if m:
                tracer.fetch(int(m.group(1)), int(m.group(2), 16), int(m.group(3), 16))
                continue

            # Instruction completed
            m = _commit_.search(line)
            if m:
                tracer.commit(int(m.group(1)), int(m.group(2)), int(m.group(3), 16), int(m.group(4), 16), len(m.group(4)) // 2, *_log_(m.group(5)))
                continue

            # Instruction trapped
            m = _exception_.search(line)
            if m:
                tracer.exception(int(m.group(1)), m.group(2), int(m.group(3), 16))
                continue

            # Interrupt taken, in place of the instruction which was next
            m = _interrupt_.search(line)
            if m:
                tracer.interrupt(int(m.group(1)), int(m.group(2)), int(m.group(3), 16))
                continue

            # Trap value of the instruction which trapped
            m = _tval_.search(line)
            if m:
                tracer.tval(int(m.group(1)), int(m.group(2), 16))

    return tracer.end()


__all__ = [
    "parse_spike_log",
    ]
