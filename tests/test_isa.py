import json
import random

import pytest
from avl_riscv_coverage import FIELDS, ISA, UNKNOWN, Encoding, prune_isa, resolve_extensions
from conftest import REF


def test_fields_tile_encoding():
    """The operand fields of every instruction are exactly the variable bits of its encoding"""
    with open(REF) as f:
        ref = json.load(f)

    for name, v in ref.items():
        variable = sum(1 << (31 - i) for i, c in enumerate(v["encoding"]) if c == "-")
        if not v["encoding"].endswith("11"):
            variable &= 0xffff

        covered = 0
        for field in v["variable_fields"]:
            msb, lsb = FIELDS[field]
            bits = ((1 << (msb - lsb + 1)) - 1) << lsb
            assert covered & bits == 0, f"{name} : {field} overlaps another field"
            covered |= bits
        assert covered == variable, name


def test_operand_round_trip():
    """Every bit of an operand's fields reaches the decoded value, and no other bit does"""
    for name, enc in ISA.items():
        for op in enc.operands.values():
            mask = 0
            for field in op.fields:
                msb, lsb = FIELDS[field]
                mask |= ((1 << (msb - lsb + 1)) - 1) << lsb
            bits = bin(mask).count("1")

            seen = set()
            for i in range(1 << min(bits, 8)):
                # Spread the pattern over the bits of the field, and set every other bit
                value, n, j = 0xffffffff & ~mask, i, 0
                for b in range(32):
                    if mask >> b & 1:
                        value |= ((n >> (j % 8)) & 1) << b
                        j += 1
                seen.add(op.decode(value))
                assert op.decode(value) == op.decode(value & mask), f"{name}.{op.name} depends on bits outside its fields"
            if bits <= 8:
                assert len(seen) == 1 << bits, f"{name}.{op.name} does not use all of its bits"


@pytest.mark.parametrize("encoding, mnemonic, operands", [
    (0x00000013, "addi", {"rd": 0, "rs1": 0, "imm12": 0}),
    (0xfff50513, "addi", {"rd": 10, "rs1": 10, "imm12": -1}),
    (0x00b50633, "add", {"rd": 12, "rs1": 10, "rs2": 11}),
    (0x02b50533, "mul", {"rd": 10, "rs1": 10, "rs2": 11}),
    (0x00008067, "jalr", {"rd": 0, "rs1": 1, "imm12": 0}),
    (0x00113c23, "sd", {"rs1": 2, "rs2": 1, "imm12": 24}),
    (0xfea42623, "sw", {"rs1": 8, "rs2": 10, "imm12": -20}),
    (0x01813083, "ld", {"rd": 1, "rs1": 2, "imm12": 24}),
    (0xfe0518e3, "bne", {"rs1": 10, "rs2": 0, "bimm12": -16}),
    (0x0000006f, "jal", {"rd": 0, "jimm20": 0}),
    (0xff5ff0ef, "jal", {"rd": 1, "jimm20": -12}),
    (0x000102b7, "lui", {"rd": 5, "imm20": 0x10}),
    (0x34202573, "csrrs", {"rd": 10, "rs1": 0, "csr": 0x342}),
    (0x03f51513, "slli", {"rd": 10, "rs1": 10, "shamtd": 63}),
    (0x30200073, "mret", {}),
    (0x10500073, "wfi", {}),
    (0x00000073, "ecall", {}),
    (0x00b57553, "fadd.s", {"fd": 10, "fs1": 10, "fs2": 11, "rm": 7}),
    (0x0ff0000f, "fence", {"fm": 0, "pred": 15, "succ": 15, "rd": 0, "rs1": 0}),
    # Compressed : registers are register numbers, immediates are scaled and sign extended
    (0x8082, "c.jr", {"rs1_n0": 1}),
    (0x4505, "c.li", {"rd_n0": 10, "c_imm6": 1}),
    (0x1141, "c.addi", {"rd_rs1_n0": 2, "c_nzimm6": -16}),
    (0x7179, "c.addi16sp", {"c_nzimm10": -48}),
    (0x0800, "c.addi4spn", {"rd_p": 8, "c_nzuimm10": 16}),
    (0xe406, "c.sdsp", {"c_rs2": 1, "c_uimm9sp_s": 8}),
    (0x60a2, "c.ldsp", {"rd_n0": 1, "c_uimm9sp": 8}),
    (0x6398, "c.ld", {"rd_p": 14, "rs1_p": 15, "c_uimm8": 0}),
    (0xc3d8, "c.sw", {"rs1_p": 15, "rs2_p": 14, "c_uimm7": 4}),
    (0xdd75, "c.beqz", {"rs1_p": 10, "c_bimm9": -4}),
    (0xbfe5, "c.j", {"c_imm12": -8}),
    (0x6785, "c.lui", {"rd_n2": 15, "c_nzimm18": 0x1000}),
    (0x9002, "c.ebreak", {}),
    (0x852e, "c.mv", {"rd_n0": 10, "c_rs2_n0": 11}),
    (0x9532, "c.add", {"rd_rs1_n0": 10, "c_rs2_n0": 12}),
    (0x9782, "c.jalr", {"c_rs1_n0": 15}),
    (0x0001, "c.nop", {"c_nzimm6": 0}),
    (0x2505, "c.addiw", {"rd_rs1_n0": 10, "c_imm6": 1}),
    (0xa422, "c.fsdsp", {"c_fs2": 8, "c_uimm9sp_s": 8}),
])
def test_decode_rv64gc(rv64gc, encoding, mnemonic, operands):
    enc = Encoding.get_encoding(encoding)
    assert enc.mnemonic == mnemonic
    assert enc.decode(encoding) == operands


@pytest.mark.parametrize("encoding, mnemonic, operands", [
    # The same encodings are different instructions in RV32
    (0x2505, "c.jal", {"c_imm12": 1568}),
    (0x6398, "c.flw", {"fd_p": 14, "rs1_p": 15, "c_uimm7": 0}),
    (0x01f51513, "slli", {"rd": 10, "rs1": 10, "shamtw": 31}),
    (0x0786, "c.slli", {"rd_rs1_n0": 15, "c_nzuimm6lo": 1}),
])
def test_decode_rv32gc(rv32gc, encoding, mnemonic, operands):
    enc = Encoding.get_encoding(encoding)
    assert enc.mnemonic == mnemonic
    assert enc.decode(encoding) == operands


def test_rv32_shift_amount(rv32gc):
    """A shift by 32 or more is not an RV32 instruction"""
    assert Encoding.get_mnemonic(0x03f51513) is None       # slli a0, a0, 63
    assert Encoding.get_mnemonic(0x1786) is None           # c.slli a5, 33
    assert "shamtw" in ISA["slli"].operands


def test_unknown(rv64gc):
    assert Encoding.get_encoding(0xffffffff) is UNKNOWN
    assert Encoding.get_mnemonic(0x0000) is None           # Defined illegal instruction
    assert Encoding.get_mnemonic(0x02b50533) == "mul"
    prune_isa("RV64", ["I"])
    assert Encoding.get_mnemonic(0x02b50533) is None
    assert Encoding.get_mnemonic(0x8082) is None


@pytest.mark.parametrize("base, extensions", [("RV64", ["G", "C"]), ("RV32", ["G", "C"]), ("RV64", ["G", "C", "B", "V", "ZFH", "ZFA", "ZICOND", "ZCB", "ZK", "S", "H"]),
                                              ("RV32", ["I", "M", "ZCA", "ZCB", "ZCMP", "ZCMT", "ZBA", "ZBB", "ZBS", "ZBKB"])])
def test_overlaps_are_nested(base, extensions):
    """Where two encodings of a pruned ISA overlap one is a special case of the other, so the most specific match is the instruction"""
    prune_isa(base, extensions)
    encs = list(ISA.values())
    for i, a in enumerate(encs):
        for b in encs[i + 1:]:
            common = a.mask & b.mask
            if a.size == b.size and (a.match & common) == (b.match & common):
                assert a.mask != b.mask and (common == a.mask or common == b.mask), f"{a.mnemonic} / {b.mnemonic}"


def test_most_specific_match(rv64gc):
    random.seed(0)
    for enc in ISA.values():
        for _ in range(50):
            bits = (random.getrandbits(8 * enc.size) & ~enc.mask) | enc.match
            hit = Encoding.get_encoding(bits)
            assert hit.matches(bits)
            assert hit is enc or (hit.mask & enc.mask) == enc.mask


def test_extensions():
    assert {"I", "M", "A", "F", "D", "ZICSR", "ZIFENCEI", "ZCA", "ZCD", "SYSTEM"} <= resolve_extensions("RV64", ["g", "c"])
    assert "ZCF" not in resolve_extensions("RV64", ["G", "C"])
    assert "ZCF" in resolve_extensions("RV32", ["G", "C"])
    assert {"ZBA", "ZBB", "ZBS"} <= resolve_extensions("RV64", ["B"])
    assert "V" in resolve_extensions("RV64", ["ZVE32X"])


def test_prune_extensions():
    prune_isa("RV32", ["I", "ZMMUL", "ZCA", "ZBB"])
    assert "mul" in ISA and "div" not in ISA
    assert "c.addi" in ISA and "c.fld" not in ISA and "c.flw" not in ISA
    assert "c.jal" in ISA and "c.addiw" not in ISA and "addiw" not in ISA
    assert "zext.h" in ISA and "rev8" in ISA and "rori" in ISA and "pack" not in ISA
    assert "mret" in ISA and "sret" not in ISA
    assert ISA["mul"].extension == "M" and ISA["c.jal"].extension == "C"


def test_rv32e():
    prune_isa("RV32", ["E"])
    assert "add" in ISA
    assert list(ISA["add"].operands["rd"].values()) == list(range(16))


def test_operand_values(rv64gc):
    ops = ISA["c.addi4spn"].operands
    assert list(ops["rd_p"].values()) == list(range(8, 16))
    assert (ops["c_nzuimm10"].min, ops["c_nzuimm10"].max, ops["c_nzuimm10"].scale, len(ops["c_nzuimm10"])) == (4, 1020, 4, 255)
    assert not ops["c_nzuimm10"].is_legal(0) and not ops["c_nzuimm10"].is_legal(6)

    assert list(ISA["c.lui"].operands["rd_n2"].values()) == [1] + list(range(3, 32))
    assert list(ISA["fadd.s"].operands["rm"].values()) == [0, 1, 2, 3, 4, 7]
    assert ISA["fadd.s"].operands["fd"].value_name(10) == "fa0"
    assert ISA["add"].operands["rd"].value_name(10) == "a0"
    assert (ISA["beq"].operands["bimm12"].min, ISA["beq"].operands["bimm12"].max) == (-4096, 4094)
    assert ISA["fence"].operands["rd"].reserved and not ISA["fence"].operands["pred"].reserved
