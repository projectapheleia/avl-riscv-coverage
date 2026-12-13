#!/usr/bin/env python3
"""
Check that the coverage of two runs of a test is the same

    compare.py differences.txt [differences.txt ...] coverage.json coverage.json

Used where one elf is run on two simulators, to check the collection of coverage : what is
collected from the elf and the log of one simulator is what is collected from the elf and the log
of the other. Every bin of one must be a bin of the other, hit the same number of times.

It is not a check that the simulators are the same processor. Where they do not execute the test
the same way the coverage is not the same, and should not be : the differences files name those
bins, which are not compared. A line is

    <covergroup> : <coverpoint> : <bin>

and each of the three can hold wildcards (* and ?). Blank lines and lines starting with # are
ignored.
"""

import fnmatch
import json
import re
import sys


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    differences, coverage = sys.argv[1:-2], sys.argv[-2:]

    runs = []
    for path in coverage:
        with open(path) as f:
            runs.append({(str(r["covergroup"]), str(r["name"]), str(r["bin"])): r["count"] for r in json.load(f)})
    bins = sorted(runs[0].keys() | runs[1].keys())

    patterns = []
    for path in differences:
        with open(path) as f:
            lines = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
        patterns += [re.compile(fnmatch.translate(" : ".join(x.strip() for x in line.split(" : ")))) for line in lines]

    # Only a bin which was hit says anything of the collection : most bins are hit by neither run
    errors, hit, same, expected = [], 0, 0, 0
    for key in bins:
        counts = [run.get(key, None) for run in runs]
        if not any(counts) and None not in counts:
            continue
        hit += 1
        if counts[0] == counts[1]:
            same += 1
        elif any(pattern.match(" : ".join(key)) for pattern in patterns):
            expected += 1
        else:
            is_ = [f"{c:g}" if c is not None else "absent" for c in counts]
            errors.append(f"{' : '.join(key)}\n    is : {is_[0]} in {coverage[0]}, {is_[1]} in {coverage[1]}")

    # A run which traced nothing is not a run which agrees
    if hit == 0:
        errors.append("no bin is hit in either")

    for e in errors:
        print(f"FAIL  {e}")
    print(f"{'FAILED' if errors else 'PASSED'} : of the {hit} bins hit, {same} are hit the same number of times in {coverage[0]} and {coverage[1]} "
          f"({expected} are not compared, {len(errors)} differ). The other {len(bins) - hit} bins are hit in neither")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
