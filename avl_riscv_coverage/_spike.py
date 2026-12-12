import re

from ._elf import INSTRUCTIONS
from ._instr import Instruction
from ._trace import TRACE, Trace

_pattern_ = re.compile(
    r"core\s+(\d+):\s*0x([0-9a-fA-F]+)\s*\(0x([0-9a-fA-F]+)\)"
)

def parse_spike_log(fname : str) -> dict[str, int]:
    """
    Parse spike log (spike -l) to generate linked list of Trace
    elements

    Only instructions executed from the elf file are traced, so the boot rom of the
    simulator is ignored. Where the trace holds a different encoding to the elf file
    (self modifying code) the encoding of the trace is used.

    :param fname: Filename of trace to parse
    :type fname: str
    :return: Number of instructions which were traced, ignored (outside the elf file)
             and modified (differ from the elf file)
    :rtype: dict[str, int]
    """
    prev = {}
    stats = {"traced": 0, "ignored": 0, "modified": 0}

    with open(fname) as f:
        for line in f:
            m = _pattern_.search(line)
            if m:
                core, pc, encoding = m.groups()

                core = int(core)
                pc = int(pc, 16)
                encoding = int(encoding, 16)

                # Find instruction (based on pc)
                instr = INSTRUCTIONS.get(pc, None)

                if instr is None:
                    stats["ignored"] += 1
                    continue

                # The instruction is not that of the elf
                size = 4 if (encoding & 0b11) == 0b11 else 2
                if size != instr.size or (encoding & ((1 << (8 * size)) - 1)) != instr.encoding_bytes:
                    instr = Instruction(pc, encoding)
                    stats["modified"] += 1

                # Create Trace (instructions in execution order)
                trace = Trace(instr)
                stats["traced"] += 1

                # Create the Linked list
                if core not in TRACE:
                    TRACE[core] = trace

                # Link
                if core in prev:
                    prev[core].link(trace)
                prev[core] = trace

    return stats

__all__ = [
    "parse_spike_log",
    ]
