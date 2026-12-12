import json
import subprocess
import sys

import pytest
from avl_riscv_coverage import EXTENSIONS, INSTRUCTIONS, ISA, TRACE, extract_isa, parse_elf, parse_spike_log, prune_isa
from avl_riscv_coverage._elf import _parse_arch_string_
from conftest import REF, make_elf, make_trace

BASE = 0x80000000

# pc offset, encoding
PROGRAM = [
    (0x00, 0x1141),         # c.addi   sp, -16
    (0x02, 0xe406),         # c.sdsp   ra, 8(sp)
    (0x04, 0x00a00513),     # addi     a0, zero, 10
    (0x08, 0xfff50513),     # addi     a0, a0, -1
    (0x0c, 0xfe051ee3),     # bne      a0, zero, -4
    (0x10, 0x02b50533),     # mul      a0, a0, a1
    (0x14, 0x60a2),         # c.ldsp   ra, 8(sp)
    (0x16, 0x0141),         # c.addi   sp, 16
    (0x18, 0x8082),         # c.jr     ra
]


@pytest.mark.parametrize("arch, expected", [
    ("rv64i2p1_m2p0_a2p1_f2p2_d2p2_c2p0_zicsr2p0_zifencei2p0", {"base": "RV64", "I": "2p1", "M": "2p0", "A": "2p1", "F": "2p2", "D": "2p2", "C": "2p0", "ZICSR": "2p0", "ZIFENCEI": "2p0"}),
    ("rv32imac_zba_zbb", {"base": "RV32", "I": None, "M": None, "A": None, "C": None, "ZBA": None, "ZBB": None}),
    ("rv32i2p1m2p0_zve32x1p0_zvl128b1p0", {"base": "RV32", "I": "2p1", "M": "2p0", "ZVE32X": "1p0", "ZVL128B": "1p0"}),
    ("rv64gc_zic64b1p0_sstc", {"base": "RV64", "G": None, "C": None, "ZIC64B": "1p0", "SSTC": None}),
    ("rv32e2p0_xcustom1p0", {"base": "RV32", "E": "2p0", "XCUSTOM": "1p0"}),
    ("armv8", {}),
])
def test_arch_string(arch, expected):
    assert _parse_arch_string_(arch) == expected


def test_parse_elf(tmp_path):
    elf = tmp_path / "test.elf"
    make_elf(elf, [e for _, e in PROGRAM], data={0: 0x02b50533, 1: 0x00000013})
    parse_elf(elf)

    assert EXTENSIONS["base"] == "RV64"
    assert EXTENSIONS["C"] == "2p0"
    # Implied
    assert "ZCA" in EXTENSIONS and "ZCD" in EXTENSIONS and "SYSTEM" in EXTENSIONS

    # The ISA is that of the elf
    assert "addiw" in ISA and "c.jal" not in ISA and "sh1add" not in ISA

    # Data after the $d mapping symbol is not an instruction
    assert sorted(INSTRUCTIONS) == [BASE + pc for pc, _ in PROGRAM]
    assert [i.encoding.mnemonic for i in INSTRUCTIONS.values()] == ["c.addi", "c.sdsp", "addi", "addi", "bne", "mul", "c.ldsp", "c.addi", "c.jr"]
    assert INSTRUCTIONS[BASE].operands == {"rd_rs1_n0": 2, "c_nzimm6": -16}
    assert INSTRUCTIONS[BASE + 0x0c].operands == {"bimm12": -4, "rs1": 10, "rs2": 0}

    # Linked in program order
    first = INSTRUCTIONS[BASE]
    assert first.prev is None and first.next is INSTRUCTIONS[BASE + 2] and first.next.prev is first
    assert INSTRUCTIONS[BASE + 0x18].next is None


def test_parse_elf_extensions(tmp_path):
    """Extensions given by the user are added to those of the elf"""
    elf = tmp_path / "test.elf"
    make_elf(elf, [0x10200073])     # sret
    parse_elf(elf)
    assert INSTRUCTIONS[BASE].encoding.mnemonic is None

    extract_isa(REF)
    parse_elf(elf, ["s"])
    assert INSTRUCTIONS[BASE].encoding.mnemonic == "sret"


def test_parse_elf_rv32(tmp_path):
    elf = tmp_path / "test.elf"
    make_elf(elf, [0x2505, 0x01f51513, 0x0001], arch="rv32i2p1_m2p0_c2p0")
    parse_elf(elf)
    assert [i.encoding.mnemonic for i in INSTRUCTIONS.values()] == ["c.jal", "slli", "c.nop"]


def test_parse_spike(tmp_path):
    elf, log = tmp_path / "test.elf", tmp_path / "spike.log"
    make_elf(elf, [e for _, e in PROGRAM])
    parse_elf(elf)

    # Boot rom, then the program with the loop taken twice. The last instruction was modified.
    steps = [(0x1000, 0x00000297)] + [(BASE + pc, e) for pc, e in PROGRAM[:5]] + [(BASE + pc, e) for pc, e in PROGRAM[3:8]] + [(BASE + 0x18, 0x9002)]
    make_trace(log, steps)
    make_trace(log, [(BASE + 4, 0x00a00513)], core=1, mode="a")

    assert parse_spike_log(log) == {"traced": 12, "ignored": 1, "modified": 1}
    assert sorted(TRACE) == [0, 1]

    executed = []
    t = TRACE[0]
    while t is not None:
        executed.append(t.instr.encoding.mnemonic)
        assert t.next is None or t.next.prev is t
        t = t.next
    assert executed == ["c.addi", "c.sdsp", "addi", "addi", "bne", "addi", "bne", "mul", "c.ldsp", "c.addi", "c.ebreak"]
    assert TRACE[1].instr is INSTRUCTIONS[BASE + 4] and TRACE[1].next is None


def test_command_line(tmp_path):
    """Run the tool, and check the coverage it reports"""
    elf, log, out = tmp_path / "test.elf", tmp_path / "spike.log", tmp_path / "out"
    make_elf(elf, [e for _, e in PROGRAM])
    make_trace(log, [(BASE + pc, e) for pc, e in PROGRAM[:5]] + [(BASE + pc, e) for pc, e in PROGRAM[3:]])

    result = subprocess.run([sys.executable, "-m", "avl_riscv_coverage", "--elf", elf, "--trace", log, "--output", out, "--verbose"], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr

    with open(out / "coverage.json") as f:
        rows = json.load(f)
    hits = {(r["covergroup"], r["name"], r["bin"]): r["count"] for r in rows}

    # All instructions executed : a coverpoint for each extension, a bin for each instruction
    assert hits[("opcodes", "I", "addi")] == 3
    assert hits[("opcodes", "I", "bne")] == 2
    assert hits[("opcodes", "I", "add")] == 0
    assert hits[("opcodes", "M", "mul")] == 1
    assert hits[("opcodes", "C", "c.addi")] == 2
    assert hits[("opcodes", "C", "c.jr")] == 1
    assert hits[("opcodes", "C_D", "c.fld")] == 0
    assert {r["bin"] for r in rows if r["covergroup"] == "opcodes"} == set(ISA_RV64GC)

    # All operands of each instruction
    assert hits[("operands.addi", "rd", "a0")] == 3
    assert hits[("operands.addi", "rs1", "zero")] == 1
    assert hits[("operands.addi", "rs1", "a0")] == 2
    assert hits[("operands.addi", "imm12", "positive")] == 1
    assert hits[("operands.addi", "imm12", "negative")] == 2
    assert hits[("operands.addi", "imm12", "min")] == 0
    assert hits[("operands.bne", "bimm12", "negative")] == 2
    assert hits[("operands.c.addi", "c_nzimm6", "-16")] == 1
    assert hits[("operands.c.addi", "c_nzimm6", "16")] == 1
    assert ("operands.c.addi", "c_nzimm6", "0") not in hits
    assert hits[("operands.c.sdsp", "c_uimm9sp_s", "8")] == 1
    assert hits[("operands.c.jr", "rs1_n0", "ra")] == 1
    assert ("operands.c.jr", "rs1_n0", "zero") not in hits
    assert hits[("operands.mul", "rs2", "a1")] == 1
    # An instruction which was not executed has no operand hit
    assert all(r["count"] == 0 for r in rows if r["covergroup"] == "operands.add")
    # Instructions without operands have no group
    assert not any(r["covergroup"] == "operands.mret" for r in rows)


def test_command_line_errors(tmp_path):
    result = subprocess.run([sys.executable, "-m", "avl_riscv_coverage", "--elf", tmp_path / "missing.elf"], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 1 and "must supply a valid elf file" in result.stdout


def _isa_rv64gc():
    extract_isa(REF)
    prune_isa("RV64", ["G", "C"])
    return list(ISA)

ISA_RV64GC = _isa_rv64gc()
