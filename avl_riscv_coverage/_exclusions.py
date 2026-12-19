# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : bins left out of the coverage

"""
Exclusions : bins which cannot be hit, left out of the coverage

A bin which no test can hit only lowers the coverage, and hides the bins which a test could hit
but does not. An exclusion file names such bins, one line for each set of them :

.. code-block:: text

    # The memory of the processor has no hole : a load or store never raises an access fault
    ISA/*/load_store/* : exception : access_fault

    # QEMU has 16 performance-monitoring counters (3 to 18) : the others are not there
    CSR/*/*hpmcounter* : register : *2[0-9]
    CSR/*/*hpmcounter* : register : *3[01]

The three fields are a covergroup, a coverpoint of it and a bin of that, separated by `` : ``, and
each can hold the wildcards ``*``, ``?`` and ``[...]``. Each must match the whole name : a covergroup
of one instruction is a level beneath its section (``ISA/I/load_store/ld``), so ``ISA/I/load_store/*``
names them all. A ``*`` matches any characters, ``/`` among them. A line of one field excludes the
whole covergroup, and of two the whole coverpoint.

Lines starting with ``#`` are comments, and blank lines are ignored. The comment just before a set of
lines is the reason they are excluded, which the report shows beside each bin it excludes.

The command line excludes the bins of each file given to ``--exclude`` from coverage.json, and writes
them, each with its reason, to coverage.excluded beside it. The report (avl-riscv-coverage-report) shows
them apart from the coverage, and takes ``--exclude`` too : to leave bins out of a coverage.json
written in a testbench (:any:`RvfiCoverage`), or of tests merged.

Files are provided for each way of collecting a trace (:any:`EXCLUSIONS`), naming the bins which it
cannot hit, whatever the test. Give the name (``--exclude spike``) in place of a path :

- ``spike`` : what spike does not do, as it is usually run
- ``qemu`` : what the log of QEMU does not give, and what QEMU does not do
- ``rvfi`` : what the RVFI of a core does not give
- ``rvfi_no_csrs`` : with ``rvfi``, what the trace of an RVFI cannot work out when its monitor is given
  no CSRs (:any:`RvfiMonitor`), as it is by default

An excluded bin which a test hits is reported as a warning : the exclusion is wrong, or the test does
what it was thought it could not.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from fnmatch import translate
from pathlib import Path

EXCLUSIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exclusions")
"""The exclusion files provided : <name>.txt, for each way of collecting a trace"""

EXCLUDED_SUFFIX = ".excluded"
"""The bins left out of <name>.json are written to <name>.excluded. Not a .json : avl-coverage-analysis reads every .json as coverage"""


@dataclass
class Exclusion:
    """One line of an exclusion file"""

    fields : tuple[str, str, str]
    """Covergroup, coverpoint and bin, each a pattern"""
    reason : str
    """The comment before the line"""
    where : str
    """File and line : <file>:<line>"""
    hit : list[tuple[str, str, str, int]] = field(default_factory=list)
    """The bins it excluded which were hit : (covergroup, coverpoint, bin, hits)"""
    matched : int = 0
    """Number of bins it excluded"""

    def __post_init__(self) -> None:
        self._re_ = tuple(re.compile(translate(f)) for f in self.fields)

    def match(self, part : int, name : str) -> bool:
        """Whether field part (0 covergroup, 1 coverpoint, 2 bin) matches a name"""
        return self._re_[part].match(name) is not None


def exclusion_file(source : str) -> str:
    """
    The path of an exclusion file : the path given, or the file provided of that name (:any:`EXCLUSIONS`)

    :param source: Path, or name of a file provided ('spike', 'qemu', 'rvfi')
    :raises ValueError: There is neither
    """
    if os.path.isfile(source):
        return source
    provided = os.path.join(EXCLUSIONS, f"{source}.txt")
    if os.path.sep not in source and os.path.isfile(provided):
        return provided
    names = ", ".join(sorted(p.stem for p in Path(EXCLUSIONS).glob("*.txt")))
    raise ValueError(f"no exclusion file {source} (neither a file nor one provided : {names})")


def read_exclusions(sources : Iterable[str]) -> list[Exclusion]:
    """
    Read exclusion files

    :param sources: Path or name (:any:`exclusion_file`) of each file
    :return: Each line naming bins, in order
    :raises ValueError: A file is not found, or a line has more than three fields
    """
    exclusions = []
    for source in sources:
        path = exclusion_file(source)
        reason, comment = [], False
        with open(path) as f:
            for number, line in enumerate(f, 1):
                text = line.strip()
                if not text:
                    comment = False
                    continue
                if text.startswith("#"):
                    # A comment after anything but a comment starts the reason of the lines after it
                    if not comment:
                        reason = []
                    reason.append(text.lstrip("#").strip())
                    comment = True
                    continue
                comment = False
                parts = [p.strip() for p in text.split(" : ")]
                if len(parts) > 3 or not all(parts):
                    raise ValueError(f"{path}:{number} : not <covergroup> : <coverpoint> : <bin> : {text}")
                parts += ["*"] * (3 - len(parts))
                exclusions.append(Exclusion(tuple(parts), " ".join(r for r in reason if r), f"{source}:{number}"))
    return exclusions


def exclude(rows : list[dict], exclusions : list[Exclusion]) -> tuple[list[dict], list[dict]]:
    """
    Leave out of coverage the bins which exclusions name

    The first line to name a bin is its reason. Each exclusion counts the bins it excluded, and keeps
    those which were hit (:any:`Exclusion`).

    :param rows: Bins, as coverage.json holds them : covergroup, name (of the coverpoint), bin, at_least, count
    :param exclusions: The lines of exclusion files (:any:`read_exclusions`)
    :return: The bins kept, and those excluded, each with its reason and where it was excluded
    """
    if not exclusions:
        return rows, []
    kept, excluded = [], []
    groups, points = {}, {}
    for row in rows:
        group, point, name = str(row["covergroup"]), str(row["name"]), str(row["bin"])
        if group not in groups:
            groups[group] = [e for e in exclusions if e.match(0, group)]
        if (group, point) not in points:
            points[group, point] = [e for e in groups[group] if e.match(1, point)]
        by = next((e for e in points[group, point] if e.match(2, name)), None)
        if by is None:
            kept.append(row)
            continue
        by.matched += 1
        count = int(row.get("count", 0) or 0)
        if count:
            by.hit.append((group, point, name, count))
        excluded.append({**row, "reason": by.reason, "excluded_by": by.where})
    return kept, excluded


def exclude_file(path : str, exclusions : list[Exclusion]) -> list[dict]:
    """
    Leave out of a coverage.json the bins which exclusions name, and write them to <name>.excluded beside it

    The <name>.excluded of an earlier run is replaced, or removed if nothing is excluded now.

    :param path: coverage.json, which is rewritten without the bins excluded
    :param exclusions: The lines of exclusion files (:any:`read_exclusions`)
    :return: The bins excluded
    """
    sidecar = Path(path).with_suffix(EXCLUDED_SUFFIX)
    sidecar.unlink(missing_ok=True)
    with open(path) as f:
        rows = json.load(f)
    kept, excluded = exclude(rows, exclusions)
    if excluded:
        with open(path, "w") as f:
            json.dump(kept, f)
        sidecar.write_text(json.dumps(excluded, indent=0))
    return excluded


def read_excluded(path : str) -> list[dict]:
    """
    The bins excluded from a coverage.json : those of the <name>.excluded beside it, none if there is none

    :param path: coverage.json
    """
    sidecar = Path(path).with_suffix(EXCLUDED_SUFFIX)
    return json.loads(sidecar.read_text()) if sidecar.is_file() else []


def warnings(exclusions : list[Exclusion]) -> list[str]:
    """
    A warning for each exclusion which left out a bin that was hit : the exclusion is wrong, or the test
    does what it was thought it could not

    :param exclusions: Exclusions, after :any:`exclude`
    """
    result = []
    for e in exclusions:
        if e.hit:
            group, point, name, count = e.hit[0]
            more = f" and {len(e.hit) - 1} more" if len(e.hit) > 1 else ""
            result.append(f"{e.where} excludes bins which were hit : {group} : {point} : {name} ({count} hits){more}")
    return result


__all__ = [
    "EXCLUDED_SUFFIX",
    "EXCLUSIONS",
    "Exclusion",
    "exclude",
    "exclude_file",
    "exclusion_file",
    "read_excluded",
    "read_exclusions",
    "warnings",
    ]
