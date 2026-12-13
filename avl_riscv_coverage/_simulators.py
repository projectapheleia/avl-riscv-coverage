# Copyright 2025 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : the simulators whose log can be read

"""
The simulators whose log can be read as a trace

Each has a parser which reads its log, and gives what it says to the :any:`Tracer` they share.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from ._qemu import parse_qemu_log
from ._spike import parse_spike_log

SIMULATORS : dict[str, tuple[str, Callable[[str], dict[str, int]]]] = {
    "spike": (r"core\s+\d+:", parse_spike_log),
    "qemu": (r"Trace\s+\d+:|riscv_cpu_do_interrupt:", parse_qemu_log),
}
"""Each simulator : how a line of its log starts, and the parser of its log"""


def trace_format(fname : str) -> str | None:
    """
    The simulator which wrote a trace (:any:`SIMULATORS`), from its first lines

    :param fname: Filename of trace
    :type fname: str
    :return: 'spike' or 'qemu', None if it is not the log of either
    :rtype: str | None
    """
    with open(fname) as f:
        for _, line in zip(range(1000), f, strict=False):
            for simulator, (pattern, _parser) in SIMULATORS.items():
                if re.match(pattern, line):
                    return simulator
    return None


def parse_trace(fname : str, simulator : str | None = None) -> dict[str, int]:
    """
    Parse the log of a simulator to generate linked list of Trace elements

    :param fname: Filename of trace to parse
    :type fname: str
    :param simulator: 'spike' or 'qemu'. None to tell from the trace (:any:`trace_format`)
    :type simulator: str | None
    :return: Number of instructions which were traced, ignored (outside the elf file),
             modified (differ from the elf file), committed and trapped
    :rtype: dict[str, int]
    """
    found = trace_format(fname)
    if simulator is not None and simulator not in SIMULATORS:
        raise ValueError(f"no such simulator : {simulator}")
    if found is None and simulator is None:
        raise ValueError("not the log of spike (spike -l) or of QEMU (qemu-system-riscv64 -d exec)")
    if simulator is not None and found is not None and simulator != found:
        raise ValueError(f"the log of {found}, not of {simulator}")
    return SIMULATORS[simulator or found][1](fname)


__all__ = [
    "SIMULATORS",
    "parse_trace",
    "trace_format",
    ]
