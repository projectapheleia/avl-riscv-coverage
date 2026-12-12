"""
The python of the examples, run on a hand made elf and trace (the examples themselves need a
RISCV toolchain and spike).
"""

import json
import subprocess
import sys
from pathlib import Path

from conftest import make_elf, make_trace

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
BASE = 0x80000000

# pc offset, encoding
PROGRAM = [
    (0x00, 0x00a00513),     # addi     a0, zero, 10
    (0x04, 0xfff50513),     # addi     a0, a0, -1
    (0x08, 0xfe051ee3),     # bne      a0, zero, -4
    (0x0c, 0x00b50633),     # add      a2, a0, a1
    (0x10, 0x00c58463),     # beq      a1, a2, +8
    (0x14, 0x02b50533),     # mul      a0, a0, a1     (never executed)
    (0x18, 0x8082),         # c.jr     ra
]

# The loop is taken once, and the forward branch is taken
EXECUTED = [0x00, 0x04, 0x08, 0x04, 0x08, 0x0c, 0x10, 0x18]


def build(tmp_path):
    elf, log = tmp_path / "test.elf", tmp_path / "spike.log"
    code = dict(PROGRAM)
    make_elf(elf, [e for _, e in PROGRAM])
    make_trace(log, [(BASE + pc, code[pc]) for pc in EXECUTED])
    return elf, log


def test_custom_package(tmp_path):
    elf, log = build(tmp_path)
    out = tmp_path / "out"

    result = subprocess.run([sys.executable, "-m", "avl_riscv_coverage", "--elf", elf, "--trace", log, "--output", out, "--packages", EXAMPLES / "custom_package" / "packages"],
                            cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr

    with open(out / "coverage.json") as f:
        rows = json.load(f)
    hits = {(r["covergroup"], r["name"], r["bin"]): r["count"] for r in rows}

    # The provided coverage is still collected
    assert hits[("opcodes", "I", "addi")] == 3

    # bne : backwards, taken then not taken. beq : forwards, taken
    assert hits[("branch", "mnemonic", "bne")] == 2
    assert hits[("branch", "mnemonic", "beq")] == 1
    assert hits[("branch", "mnemonic", "c.beqz")] == 0
    assert hits[("branch", "taken", "taken")] == 2
    assert hits[("branch", "taken", "not taken")] == 1
    assert hits[("branch", "direction", "backwards")] == 2
    assert hits[("branch", "direction", "forwards")] == 1

    # a0 : addi -> addi, addi -> bne (twice). a2 : add -> beq, as rs2
    assert hits[("dependency", "register", "a0")] == 3
    assert hits[("dependency", "register", "a2")] == 1
    assert hits[("dependency", "register", "a1")] == 0
    assert hits[("dependency", "source", "rs1")] == 3
    assert hits[("dependency", "source", "rs2")] == 1


def test_api_report(tmp_path):
    elf, log = build(tmp_path)

    result = subprocess.run([sys.executable, EXAMPLES / "api" / "report.py", "--elf", elf, "--trace", log], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr

    out = result.stdout
    assert "Program    : 7 instructions" in out
    assert "Executed   : 8 instructions on 1 cores" in out
    assert "0x80000014 - 0x80000014 : 1 instructions" in out
    assert "1 of 7 instructions (14.3%)" in out
    assert "addi         3" in out
    # executed / in the program / in the ISA
    assert [line.split() for line in out.splitlines() if line.strip().startswith("M ")] == [["M", "0", "/", "1", "/", "13"]]
