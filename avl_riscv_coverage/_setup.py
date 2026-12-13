# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : what is done before and after a trace is built

"""
Initialisation and sampling of the coverage

Call :any:`setup` once before constructing :any:`RvfiCoverage`. It reads the instruction encodings
(:any:`extract_isa`) and the elf file (:any:`parse_elf`), then loads the coverage packages
(:any:`load_packages`), each of which makes the covergroups of what the elf has. :any:`RvfiCoverage`
calls :any:`sample` during its report phase (:doc:`../overview/testbench`).

The command line does the same steps, but parses its trace before loading the coverage packages.
"""

from __future__ import annotations

import importlib.util
import os
from collections.abc import Iterable
from pathlib import Path

from ._coverage import COVERPACKAGES
from ._describe import document
from ._elf import parse_elf
from ._isa import extract_isa
from ._trace import TRACE

_ROOT_ = os.path.dirname(os.path.abspath(__file__))

REFERENCE = os.path.join(_ROOT_, "instr_dict.json")
"""The encodings of the ISA (generated from https://github.com/riscv/riscv-opcodes)"""

PACKAGES = os.path.join(_ROOT_, "coverage_packages")
"""The coverage packages provided with the tool"""


def _package_files_(directory : Path) -> list[Path]:
    """
    Python files of a directory of coverage packages, in the order they are loaded

    Covergroups are reported in the order they are created, so the order files are loaded in is the
    order of the report. A directory can hold an order.txt naming files or directories, one to a
    line : these are loaded first, in that order. Anything else follows in alphabetical order.

    :param directory: Directory of coverage packages
    :return: Files, searched for recursively
    """
    order = directory / "order.txt"
    first = [line.strip() for line in order.read_text().splitlines() if line.strip() and not line.startswith("#")] if order.is_file() else []
    entries = [directory / name for name in first if (directory / name).exists()]
    entries += sorted(e for e in directory.iterdir() if e not in entries)

    files = []
    for e in entries:
        if e.is_dir() and not e.name.startswith((".", "__")):
            files += _package_files_(e)
        elif e.suffix == ".py":
            files.append(e)
    return files


def load_packages(directories : Iterable[str]) -> None:
    """
    Load the coverage packages of each directory, which add their covergroups to :any:`COVERPACKAGES`

    The elf file must have been read (:any:`parse_elf`) : a package makes the covergroups of what it has.
    The documentation of each package describes its coverage in the report.

    :param directories: Directories of python files, searched recursively
    :raises ValueError: A path given is not a directory
    """
    for p in map(Path, directories):
        if not p.is_dir():
            raise ValueError(f"packages must be directories: {p}")

        for f in _package_files_(p):
            spec = importlib.util.spec_from_file_location(f.name.split(".", 1)[0], f)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            document(module.__doc__)


def setup(elf : str, extensions : Iterable[str] = (), packages : Iterable[str] = (), default_packages : bool = True,
          reference : str = REFERENCE) -> None:
    """
    Read the ISA and the elf file, and load the coverage packages : all that is done before a trace is built

    Call it once in a simulation, before building :any:`RvfiCoverage`.

    :param elf: The elf file the core executes
    :param extensions: Extensions to add to those of the elf file (e.g. the privileged extensions S H, which an elf file does not record)
    :param packages: Directories of coverage packages, in addition to those provided
    :param default_packages: Load the coverage packages provided with the tool (:any:`PACKAGES`)
    :param reference: The encodings of the ISA (:any:`REFERENCE`)
    """
    extract_isa(reference)
    parse_elf(elf, list(extensions))
    load_packages(([PACKAGES] if default_packages else []) + list(packages))


def sample() -> int:
    """
    Sample every instruction of the trace (:any:`TRACE`) with every coverage package, core by core

    :return: Number of instructions sampled
    """
    count = 0
    for core in sorted(TRACE):
        trace = TRACE[core]
        while trace is not None:
            for p in COVERPACKAGES:
                p.sample(trace)
            count += 1
            trace = trace.next
    return count


__all__ = [
    "PACKAGES",
    "REFERENCE",
    "load_packages",
    "sample",
    "setup",
    ]
