from ._coverage import (
    COVERPACKAGES,
    FP_CLASSES,
    FP_FLAGS,
    ROUNDING_MODES,
    SIGNED_CLASSES,
    UNSIGNED_CLASSES,
    CoverPackage,
    InstructionCoverPackage,
    add_operand_bins,
    address,
    extension_name,
    extension_order,
    flen,
    fp_class,
    modes,
    relation,
    sext,
    value_class,
    xlen,
    zext,
)
from ._describe import describe, descriptions, document
from ._elf import EXTENSIONS, INSTRUCTIONS, parse_elf
from ._instr import Instruction
from ._isa import F_REGS, FIELDS, ISA, UNKNOWN, V_REGS, X_REGS, Encoding, Operand, extract_isa, prune_isa, resolve_extensions
from ._report import read_coverage, write_report
from ._semantics import what
from ._spike import parse_spike_log
from ._trace import TRACE, Trace

# Add version
__version__ : str = "0.0.1"

__all__ = [
    "COVERPACKAGES",
    "CoverPackage",
    "InstructionCoverPackage",
    "SIGNED_CLASSES",
    "UNSIGNED_CLASSES",
    "FP_CLASSES",
    "FP_FLAGS",
    "ROUNDING_MODES",
    "add_operand_bins",
    "sext",
    "zext",
    "value_class",
    "address",
    "describe",
    "descriptions",
    "document",
    "what",
    "extension_name",
    "extension_order",
    "relation",
    "fp_class",
    "modes",
    "xlen",
    "flen",
    "EXTENSIONS",
    "INSTRUCTIONS",
    "parse_elf",
    "Instruction",
    "FIELDS",
    "ISA",
    "UNKNOWN",
    "X_REGS",
    "F_REGS",
    "V_REGS",
    "extract_isa",
    "prune_isa",
    "resolve_extensions",
    "Encoding",
    "Operand",
    "parse_spike_log",
    "read_coverage",
    "write_report",
    "TRACE",
    "Trace",
]
