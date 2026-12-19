#!/usr/bin/env python3
"""
Check the coverage of an example against what it is expected to be

    check.py expected.txt [expected.txt ...] coverage.json [coverage.json ...]

The examples are the tests of the tool : each says what its program must cover, and fails if it
does not. With several coverage files the check is of them merged. Several expected files (each
ending in .txt) are each checked : one held by both simulators, and one of each, for example.

A line of the expected file is one of

    <covergroup> : <coverpoint> : <bin> : <hits>      the bin was hit this many times
    <covergroup> : <coverpoint> : <bin> : absent      there is no such bin
    <covergroup> : <coverpoint> : <bin> : excluded    the bin was excluded (coverage.excluded, beside coverage.json)
    <covergroup> : <coverpoint> : covered : <percent>%  the bins of a coverpoint
    <level> : covered : <percent>%                    the bins beneath a level of the hierarchy
    <covergroup> : <coverpoint> : absent              there is no such coverpoint
    <level> : absent                                  there is no coverage beneath the level

<hits> and <percent> are a number, which must be equalled, or a comparison (>=1, >0, <100). A level
is a covergroup or any level above one (ISA/M, ISA/M/division, ISA/M/division/div). Blank lines and
lines starting with # are ignored.
"""

import json
import operator
import re
import sys
from pathlib import Path

OPERATORS = {"==": operator.eq, ">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt, "!=": operator.ne}


def compare(actual : float, expected : str) -> bool:
    m = re.fullmatch(r"(==|>=|<=|>|<|!=)?\s*(-?\d+(?:\.\d+)?)", expected.strip())
    if m is None:
        raise ValueError(f"not a number or a comparison : {expected}")
    return OPERATORS[m.group(1) or "=="](actual, float(m.group(2)))


def main() -> int:
    expected = [a for a in sys.argv[1:] if a.endswith(".txt")]
    coverage = [a for a in sys.argv[1:] if not a.endswith(".txt")]
    if not expected or not coverage:
        print(__doc__)
        return 2

    # Bins of every file, merged
    bins = {}
    for path in coverage:
        with open(path) as f:
            for r in json.load(f):
                key = (r["covergroup"], r["name"], r["bin"])
                count, at_least = bins.get(key, (0, r["at_least"]))
                bins[key] = (count + r["count"], at_least)

    # Bins excluded from the coverage, written beside it
    excluded = set()
    for path in coverage:
        sidecar = Path(path).with_suffix(".excluded")
        if sidecar.is_file():
            excluded |= {(r["covergroup"], r["name"], r["bin"]) for r in json.loads(sidecar.read_text())}

    def beneath(level):
        return [v for (cg, _, _), v in bins.items() if cg == level or cg.startswith(level + "/")]

    checks, errors = 0, []
    for name in expected:
        with open(name) as f:
            for number, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                fields = [x.strip() for x in line.split(" : ")]
                checks += 1

                try:
                    if len(fields) == 2 and fields[1] == "absent":
                        ok, actual = not beneath(fields[0]), "present"
                    elif len(fields) == 3 and fields[2] == "absent":
                        ok, actual = not any((cg, name) == tuple(fields[:2]) for cg, name, _ in bins), "present"
                    elif len(fields) == 3 and fields[1] == "covered":
                        under = beneath(fields[0])
                        if not under:
                            ok, actual = False, "no such level"
                        else:
                            percent = 100 * sum(1 for count, at_least in under if count >= at_least) / len(under)
                            ok, actual = compare(percent, fields[2].rstrip("%")), f"{percent:.1f}% of {len(under)} bins"
                    elif len(fields) == 4 and fields[2] == "covered":
                        point = [v for (cg, name, _), v in bins.items() if (cg, name) == tuple(fields[:2])]
                        if not point:
                            ok, actual = False, "no such coverpoint"
                        else:
                            percent = 100 * sum(1 for count, at_least in point if count >= at_least) / len(point)
                            ok, actual = compare(percent, fields[3].rstrip("%")), f"{percent:.1f}% of {len(point)} bins"
                    elif len(fields) == 4 and fields[3] == "excluded":
                        ok, actual = tuple(fields[:3]) in excluded, "present" if tuple(fields[:3]) in bins else "not excluded"
                    elif len(fields) == 4 and fields[3] == "absent":
                        ok, actual = tuple(fields[:3]) not in bins, "present"
                    elif len(fields) == 4:
                        if tuple(fields[:3]) not in bins:
                            ok, actual = False, "no such bin"
                        else:
                            count = bins[tuple(fields[:3])][0]
                            ok, actual = compare(count, fields[3]), f"{count:g}"
                    else:
                        raise ValueError("not understood")
                except ValueError as e:
                    ok, actual = False, str(e)

                if not ok:
                    errors.append(f"{name}:{number}: {line}\n    is : {actual}")

    for e in errors:
        print(f"FAIL  {e}")
    print(f"{'FAILED' if errors else 'PASSED'} : {checks - len(errors)} of {checks} checks of {' '.join(expected)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
