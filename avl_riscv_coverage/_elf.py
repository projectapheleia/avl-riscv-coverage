import re
from collections.abc import Iterable
from pathlib import Path

from elftools.elf.elffile import ELFFile
from elftools.elf.sections import SymbolTableSection

from ._instr import Instruction
from ._isa import prune_isa, resolve_extensions

INSTRUCTIONS: dict[int, Instruction]= {}
"""Dictionary of all instructions based on contents of elf file, indexed by address"""

EXTENSIONS: dict[str, str] = {}
"""
Dictionary of all available extensions and their version based on properties of elf file.

Names are upper case. The base (RV32 / RV64) is held under the key 'base'. Extensions which are
implied by another, or which were added by the user, have the version None.
"""

MEMORY: list[tuple[int, bytes]] = []
"""Initial contents of memory : the (address, data) of each loadable segment of the elf file. Any other memory is zero"""

EXECUTABLE: list[tuple[int, int]] = []
"""
The (start, end) of each executable section of the elf file : its code, and the data placed among it.
What is executed there and is not in :any:`INSTRUCTIONS` is traced from the encoding the trace gives
"""

# Prefixes of extensions with a multi-letter name
_MULTI_LETTER_ = "zsx"


def _parse_arch_string_(arch_string : str) -> dict[str, str]:
    """
    Parse RISC-V architecture string like 'rv64i2p1_m2p0_a2p1...'

    Versions are optional, and the single letter extensions may be written without separators
    (rv64imac_zba, rv32i2p1m2p0).

    :param arch_string: Architectural definition string extracted from elf
    :type arch_string: str
    :returns Dictionary of extensions and versions
    :rtype : dict[str, str]
    """

    extensions = {}
    arch_string = arch_string.strip().lower()

    match = re.match(r'^rv(32|64)', arch_string)
    if not match:
        return extensions

    extensions['base'] = f"RV{match.group(1)}"

    # Split by underscore
    for part in arch_string[4:].split('_'):
        # Single letter extensions, each with an optional version, may be run together
        while part and part[0] not in _MULTI_LETTER_:
            match = re.match(r'^([a-z])(\d+(?:p\d+)?)?', part)
            if not match:
                break
            extensions[match.group(1).upper()] = match.group(2)
            part = part[match.end():]

        if not part:
            continue

        # Multi-letter extension. The name may contain digits (zve32x, zvl128b), so the
        # version is only what follows the name
        match = re.match(r'^([a-z][a-z0-9]*?)(\d+p\d+)?$', part)
        if match:
            extensions[match.group(1).upper()] = match.group(2)

    return extensions

def _parse_riscv_attributes_(section) -> dict[str, str]:
    """
    Extract the extensions from the .riscv.attributes section (Tag_RISCV_arch)

    :param section: .riscv.attributes section
    :type section: elftools.elf.sections.RISCVAttributesSection
    :returns Dictionary of extensions and versions
    :rtype : dict[str, str]
    """
    try:
        for subsection in section.iter_subsections():
            for subsubsection in subsection.iter_subsubsections():
                for attribute in subsubsection.iter_attributes("TAG_ARCH"):
                    return _parse_arch_string_(attribute.value)
    except Exception:
        pass

    # Not a well formed attributes section - look for the string
    match = re.search(rb'rv(32|64)[a-z0-9_]+', section.data())
    if match:
        return _parse_arch_string_(match.group(0).decode('ascii'))

    return {}

def _executable_(elf : ELFFile) -> list[tuple[int | None, int, bytes]]:
    """
    Find the executable sections of the elf file

    :param elf: Elf file
    :return: List of (section index, address, bytes). Without section headers (stripped) it is the
             executable segments, which have no index
    """
    SHF_EXECINSTR = 0x4

    sections = []
    for index, section in enumerate(elf.iter_sections()):
        if section['sh_type'] == 'SHT_PROGBITS' and section['sh_flags'] & SHF_EXECINSTR and section['sh_size'] > 0:
            sections.append((index, section['sh_addr'], section.data()))

    if not sections:
        PF_X = 0x1
        return [(None, s['p_vaddr'], s.data()) for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD' and s['p_flags'] & PF_X]

    return sections


def _code_ranges_(elf : ELFFile) -> list[tuple[int, bytes]]:
    """
    Find the code in the elf file.

    Code is the contents of the executable sections, without anything the mapping symbols
    ($d) mark as data (literal pools, jump tables).

    :param elf: Elf file
    :type elf: ELFFile
    :return: List of (address, bytes)
    :rtype: list[tuple[int, bytes]]
    """
    sections = _executable_(elf)

    # Mapping symbols : $x<isa> starts code, $d starts data
    mapping = {}
    for section in elf.iter_sections():
        if isinstance(section, SymbolTableSection):
            for symbol in section.iter_symbols():
                if symbol.name.startswith(("$x", "$d")) and isinstance(symbol['st_shndx'], int):
                    mapping.setdefault(symbol['st_shndx'], {})[symbol['st_value']] = symbol.name.startswith("$x")

    ranges = []
    for index, addr, data in sections:
        marks = sorted(mapping.get(index, {}).items())
        if not marks:
            ranges.append((addr, data))
            continue

        # Anything before the first mapping symbol is code
        if marks[0][0] > addr:
            marks.insert(0, (addr, True))
        ends = [m[0] for m in marks[1:]] + [addr + len(data)]
        for (start, is_code), end in zip(marks, ends, strict=True):
            if is_code and end > start:
                ranges.append((start, data[start - addr:end - addr]))

    return ranges

def parse_elf(elfpath : Path, extensions : Iterable[str] | None = None) -> None:
    """
    Parse given elf file.
    Extract class and instructions.

    The ISA is pruned (:any:`prune_isa`) to the base and extensions of the elf file before
    its instructions are decoded, as the same encoding is a different instruction in RV32
    and RV64 (c.jal / c.addiw) or with different extensions (c.fsdsp / cm.push).

    :param elfpath: path to elf file
    :type elfpath: path
    :param extensions: Extensions to add to those of the elf file. The privileged extensions
                       (S, H, Svinval, Sdext, Smrnmi ...) are not recorded in an elf file.
    :type extensions: Iterable[str]
    """

    with open(elfpath, "rb") as f:
        elf = ELFFile(f)

        # Check if it's RISC-V
        if elf.header['e_machine'] != 'EM_RISCV':
            raise ValueError (f"Not a RISC-V binary: {elf.header['e_machine']}")

        # Extract Extensions
        attrs_section = elf.get_section_by_name('.riscv.attributes')

        if not attrs_section:
            raise ValueError("No .riscv.attributes section found")

        EXTENSIONS.clear()
        EXTENSIONS.update(_parse_riscv_attributes_(attrs_section))

        # Discover mode
        base = EXTENSIONS.get("base", None)
        if base not in ["RV64", "RV32"]:
            raise ValueError(f"Unknown base architecture {base}")

        if (base == "RV64") != (elf.elfclass == 64):
            raise ValueError(f"Architecture {base} does not match the {elf.elfclass} bit elf class")

        # Add the user and implied extensions
        for e in extensions or []:
            EXTENSIONS.setdefault(e.upper(), None)
        resolved = resolve_extensions(base, [k for k in EXTENSIONS if k != "base"])
        for e in sorted(resolved):
            EXTENSIONS.setdefault(e, None)
        # The embedded vector subsets named with V itself say nothing more than V
        for e in [k for k in EXTENSIONS if k.startswith("ZVE") and k not in resolved]:
            del EXTENSIONS[e]

        # Reduce the ISA to that of the elf, so the instructions decode without ambiguity
        prune_isa(base, [k for k in EXTENSIONS if k != "base"])

        # Initial contents of memory
        MEMORY.clear()
        for segment in elf.iter_segments():
            if segment['p_type'] == 'PT_LOAD' and segment['p_filesz'] > 0:
                MEMORY.append((segment['p_paddr'], segment.data()))

        EXECUTABLE.clear()
        EXECUTABLE.extend((addr, addr + len(data)) for _, addr, data in _executable_(elf))

        # Extract instructions
        INSTRUCTIONS.clear()
        for addr, data in _code_ranges_(elf):
            offset = 0
            while offset + 2 <= len(data):
                parcel = int.from_bytes(data[offset:offset + 2], "little")

                # An encoding longer than 32 bits is of no standard extension : it is an illegal instruction of
                # 32 bits (all ones), as the processor and Instruction take it to be
                size = 2 if (parcel & 0b11) != 0b11 else 4

                if offset + size > len(data):
                    break

                encoding = int.from_bytes(data[offset:offset + size], "little")
                INSTRUCTIONS[addr + offset] = Instruction(addr + offset, encoding)

                offset += size

        # Link instructions to prev / next
        for instr in INSTRUCTIONS.values():
            n = INSTRUCTIONS.get(instr.pc + instr.size, None)
            instr.link(n)

__all__ = [
    "INSTRUCTIONS",
    "EXTENSIONS",
    "MEMORY",
    "EXECUTABLE",
    "parse_elf",
    ]
