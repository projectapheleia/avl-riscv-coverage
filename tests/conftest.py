import os
import struct

import pytest
from avl_riscv_coverage import _elf, _isa, _trace

REF = os.path.join(os.path.dirname(_isa.__file__), "instr_dict.json")


def make_elf(path, code : list[int], arch : str = "rv64i2p1_m2p0_a2p1_f2p2_d2p2_c2p0_zicsr2p0_zifencei2p0", addr : int = 0x80000000,
             data : dict[int, int] | None = None) -> None:
    """
    Write a minimal RISC-V elf file : .text, .riscv.attributes, .symtab

    :param path: File to write
    :param code: Instruction encodings (16 or 32 bit, told apart by the low bits)
    :param arch: Architecture string for Tag_RISCV_arch
    :param addr: Address of .text
    :param data: Data to place in .text after the code, marked with a $d mapping symbol {index: 32 bit word}
    """
    is64 = arch.startswith("rv64")

    text = b"".join(c.to_bytes(4 if c & 3 == 3 else 2, "little") for c in code)
    code_size = len(text)
    for word in (data or {}).values():
        text += word.to_bytes(4, "little")

    # Attributes : format 'A', vendor subsection "riscv", file sub-subsection, Tag_RISCV_arch (5)
    arch_attr = b"\x05" + arch.encode() + b"\x00"
    file_attr = b"\x01" + struct.pack("<I", 5 + len(arch_attr)) + arch_attr
    attrs = b"A" + struct.pack("<I", 4 + 6 + len(file_attr)) + b"riscv\x00" + file_attr

    strtab = b"\x00$x\x00$d\x00"
    shstrtab = b"\x00.text\x00.riscv.attributes\x00.symtab\x00.strtab\x00.shstrtab\x00"

    def sym(name, value):
        if is64:
            return struct.pack("<IBBHQQ", name, 0, 0, 1, value, 0)
        return struct.pack("<IIIBBH", name, value, 0, 0, 0, 1)

    symtab = sym(0, 0)[:0] + (b"\x00" * (24 if is64 else 16)) + sym(1, addr)
    if data:
        symtab += sym(4, addr + code_size)

    ehsize, shentsize = (64, 64) if is64 else (52, 40)
    sections = [
        # name, type, flags, addr, data, link, info, entsize
        (1, 1, 0x6, addr, text, 0, 0, 0),
        (7, 0x70000003, 0, 0, attrs, 0, 0, 0),
        (25, 2, 0, 0, symtab, 4, 1, 24 if is64 else 16),
        (33, 3, 0, 0, strtab, 0, 0, 0),
        (41, 3, 0, 0, shstrtab, 0, 0, 0),
    ]

    body = b""
    headers = b"\x00" * shentsize
    for name, typ, flags, saddr, sdata, link, info, entsize in sections:
        offset = ehsize + len(body)
        body += sdata
        if is64:
            headers += struct.pack("<IIQQQQIIQQ", name, typ, flags, saddr, offset, len(sdata), link, info, 1, entsize)
        else:
            headers += struct.pack("<IIIIIIIIII", name, typ, flags, saddr, offset, len(sdata), link, info, 1, entsize)

    ident = b"\x7fELF" + bytes([2 if is64 else 1, 1, 1, 0]) + b"\x00" * 8
    shoff = ehsize + len(body)
    if is64:
        header = ident + struct.pack("<HHIQQQIHHHHHH", 2, 243, 1, addr, 0, shoff, 0, ehsize, 0, 0, shentsize, len(sections) + 1, 5)
    else:
        header = ident + struct.pack("<HHIIIIIHHHHHH", 2, 243, 1, addr, 0, shoff, 0, ehsize, 0, 0, shentsize, len(sections) + 1, 5)

    with open(path, "wb") as f:
        f.write(header + body + headers)


def make_trace(path, steps : list[tuple[int, int]], core : int = 0, mode : str = "w") -> None:
    """
    Write a spike log

    :param path: File to write
    :param steps: Executed (pc, encoding)
    :param core: Core number
    :param mode: File mode ("a" to add a second core)
    """
    with open(path, mode) as f:
        for pc, enc in steps:
            width = 8 if enc & 3 == 3 else 4
            f.write(f"core {core:3}: 0x{pc:016x} (0x{enc:0{width}x}) disassembly\n")


@pytest.fixture(autouse=True)
def clean():
    """Every test starts from the complete reference ISA and no elf or trace"""
    _isa.extract_isa(REF)
    _elf.INSTRUCTIONS.clear()
    _elf.EXTENSIONS.clear()
    _trace.TRACE.clear()
    yield


@pytest.fixture
def rv64gc():
    _isa.prune_isa("RV64", ["G", "C"])


@pytest.fixture
def rv32gc():
    _isa.prune_isa("RV32", ["G", "C"])
