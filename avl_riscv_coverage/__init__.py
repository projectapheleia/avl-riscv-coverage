from ._coverage import COVERPACKAGES, CoverPackage, add_operand_bins
from ._elf import EXTENSIONS, INSTRUCTIONS, parse_elf
from ._instr import Instruction
from ._isa import F_REGS, FIELDS, ISA, UNKNOWN, V_REGS, X_REGS, Encoding, Operand, extract_isa, prune_isa, resolve_extensions
from ._spike import parse_spike_log
from ._trace import TRACE, Trace

# Add version
__version__ : str = "0.0.1"

__all__ = [
    "COVERPACKAGES",
    "CoverPackage",
    "add_operand_bins",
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
    "TRACE",
    "Trace",
]
