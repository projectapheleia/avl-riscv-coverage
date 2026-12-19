from __future__ import annotations

import csv
import json
import os
from collections.abc import Iterable, Iterator

ISA: dict[str, Encoding] = {}
"""
Dictionary of all instruction encodings based on the reference instr_dict.json.

After :any:`extract_isa` it holds every encoding in the reference, indexed by the reference
name (so the RV32 form of ``slli`` is ``slli.rv32``). After :any:`prune_isa` it holds only
the encodings of the selected base and extensions, indexed by mnemonic.
"""

FIELDS: dict[str, tuple[int, int]] = {}
"""
Bit position (msb, lsb) of every operand field, read from the riscv-opcodes arg_lut.csv
"""

X_REGS: list[str] = [
    'zero', 'ra', 'sp', 'gp', 'tp', 't0', 't1', 't2',
    's0', 's1', 'a0', 'a1', 'a2', 'a3', 'a4', 'a5',
    'a6', 'a7', 's2', 's3', 's4', 's5', 's6', 's7',
    's8', 's9', 's10', 's11', 't3', 't4', 't5', 't6'
]
"""List of ABI integer registers"""

F_REGS: list[str] = [
    'ft0', 'ft1', 'ft2', 'ft3', 'ft4', 'ft5', 'ft6', 'ft7',
    'fs0', 'fs1', 'fa0', 'fa1', 'fa2', 'fa3', 'fa4', 'fa5',
    'fa6', 'fa7', 'fs2', 'fs3', 'fs4', 'fs5', 'fs6', 'fs7',
    'fs8', 'fs9', 'fs10', 'fs11', 'ft8', 'ft9', 'ft10', 'ft11'
]
"""List of ABI floating point registers"""

V_REGS: list[str] = [f"v{i}" for i in range(32)]
"""List of vector registers"""

_REG_NAMES_ = {"x": X_REGS, "f": F_REGS, "v": V_REGS}

# Fields used by riscv-opcodes which are missing from its arg_lut.csv.
# Positions are those of the variable bits in the instruction encoding (Zimop / Zcmop).
_EXTRA_FIELDS_ = {
    'mop_r_t_30': (30, 30),
    'mop_r_t_27_26': (27, 26),
    'mop_r_t_21_20': (21, 20),
    'mop_rr_t_30': (30, 30),
    'mop_rr_t_27_26': (27, 26),
    'c_mop_t': (10, 8),
}

# Registers a field can select
_FULL_ = tuple(range(32))
_PRIME_ = tuple(range(8, 16))               # x8-x15 / f8-f15 : 3 bit compressed register
_SREG_ = (8, 9, 18, 19, 20, 21, 22, 23)     # s0-s7 : Zcmp saved register

# Register fields : field -> (register file, registers indexed by field value)
_REG_FIELDS_ = {
    # Integer
    'rd': ('x', _FULL_),
    'rs1': ('x', _FULL_),
    'rs2': ('x', _FULL_),
    'rs3': ('x', _FULL_),
    'rt': ('x', _FULL_),
    'rd_n0': ('x', _FULL_),
    'rd_n2': ('x', _FULL_),
    'rs1_n0': ('x', _FULL_),
    'rd_rs1_n0': ('x', _FULL_),
    'c_rs1_n0': ('x', _FULL_),
    'c_rs2': ('x', _FULL_),
    'c_rs2_n0': ('x', _FULL_),
    'rd_p': ('x', _PRIME_),
    'rs1_p': ('x', _PRIME_),
    'rs2_p': ('x', _PRIME_),
    'rd_rs1_p': ('x', _PRIME_),
    'c_sreg1': ('x', _SREG_),
    'c_sreg2': ('x', _SREG_),
    # Floating point
    'fd': ('f', _FULL_),
    'fs1': ('f', _FULL_),
    'fs2': ('f', _FULL_),
    'fs3': ('f', _FULL_),
    'c_fs2': ('f', _FULL_),
    'fd_p': ('f', _PRIME_),
    'fs2_p': ('f', _PRIME_),
    # Vector
    'vd': ('v', _FULL_),
    'vs1': ('v', _FULL_),
    'vs2': ('v', _FULL_),
    'vs3': ('v', _FULL_),
}

# riscv-opcodes names every 5 bit register field of these instructions as an integer register
_KIND_OVERRIDES_ = {
    ('vfmv.f.s', 'rd'): 'f',
    ('vfmv.s.f', 'rs1'): 'f',
    ('vfmv.v.f', 'rs1'): 'f',
    ('vfmerge.vfm', 'rs1'): 'f',
    ('vfwadd.wf', 'rs1'): 'f',
    ('vfwsub.wf', 'rs1'): 'f',
    # Zfa fli : the rs1 field is an index into the table of constants
    ('fli.h', 'rs1'): 'imm',
    ('fli.s', 'rs1'): 'imm',
    ('fli.d', 'rs1'): 'imm',
    ('fli.q', 'rs1'): 'imm',
}

# Bit order of the immediate held in a field, most significant field bit first, as given in
# the instruction format diagrams of the unprivileged specification. Bits which are not
# listed are zero (so the decoded value is the scaled offset). A field which is not listed
# holds its value unmodified.
_FIELD_LAYOUT_ = {
    # S-type
    'imm12hi': '11:5',
    'imm12lo': '4:0',
    # B-type
    'bimm12hi': '12|10:5',
    'bimm12lo': '4:1|11',
    # J-type
    'jimm20': '20|10:1|11|19:12',
    # Vector
    'zimm6hi': '5',
    'zimm6lo': '4:0',
    # CI
    'c_imm6hi': '5',
    'c_imm6lo': '4:0',
    'c_nzimm6hi': '5',
    'c_nzimm6lo': '4:0',
    'c_nzuimm6hi': '5',
    'c_nzuimm6lo': '4:0',
    'c_nzimm10hi': '9',                 # c.addi16sp
    'c_nzimm10lo': '4|6|8:7|5',
    'c_nzimm18hi': '17',                # c.lui
    'c_nzimm18lo': '16:12',
    'c_uimm8sphi': '5',                 # c.lwsp
    'c_uimm8splo': '4:2|7:6',
    'c_uimm9sphi': '5',                 # c.ldsp
    'c_uimm9splo': '4:3|8:6',
    # CSS
    'c_uimm8sp_s': '5:2|7:6',           # c.swsp
    'c_uimm9sp_s': '5:3|8:6',           # c.sdsp
    # CIW
    'c_nzuimm10': '5:4|9:6|2|3',        # c.addi4spn
    # CL / CS
    'c_uimm7hi': '5:3',                 # c.lw / c.sw
    'c_uimm7lo': '2|6',
    'c_uimm8hi': '5:3',                 # c.ld / c.sd
    'c_uimm8lo': '7:6',
    # CB
    'c_bimm9hi': '8|4:3',
    'c_bimm9lo': '7:6|2:1|5',
    # CJ
    'c_imm12': '11|4|9:8|10|6|7|3:1|5',
    # Zcb
    'c_uimm2': '0|1',
    'c_uimm1': '1',
}

# Immediates which are sign extended
_SIGNED_ = {
    'imm12', 'bimm12', 'jimm20', 'simm5',
    'c_imm6', 'c_nzimm6', 'c_nzimm10', 'c_nzimm18', 'c_bimm9', 'c_imm12',
}

# Immediates where only some of the values of the field are defined
_LEGAL_ = {
    'rm': (0, 1, 2, 3, 4, 7),           # Rounding mode : 5 and 6 are reserved
    'fm': (0, 8),                       # Fence mode : normal and TSO
    'c_rlist': tuple(range(4, 16)),     # Zcmp : 0-3 are reserved
    'rnum': tuple(range(11)),           # AES round number : 11-15 are reserved
}

# Fields which the specification reserves, or whose canonical value is fixed. They are
# decoded, but coverage of their values is not meaningful.
_RESERVED_ = {
    ('fence', 'rd'),
    ('fence', 'rs1'),
    ('c.nop', 'c_nzimm6'),              # Any value other than 0 is a HINT
}


# Registers an instruction writes, which riscv-opcodes does not name as a destination
_WRITTEN_ = {
    ('cm.mvsa01', 'c_sreg1'),           # Zcmp : a0 and a1 are moved to the two saved registers
    ('cm.mvsa01', 'c_sreg2'),
}


class Operand:

    def __init__(self, name : str, kind : str, fields : list[str], mnemonic : str | None = None) -> None:
        """
        Operand of an instruction encoding.

        An operand is built from one or more fields of the encoding. Registers are decoded to
        the register number (so the 3 bit register of a compressed instruction decodes to
        8-15) and immediates to the value the instruction uses: split fields are joined, the
        bits are put in order, implied low zero bits are added and signed immediates are sign
        extended.

        :param name: Operand name (the field name, or the common name of a hi / lo field pair)
        :type name: str
        :param kind: 'x', 'f' or 'v' for an integer, floating point or vector register, 'csr' or 'imm'
        :type kind: str
        :param fields: Fields of the encoding holding the operand, most significant first
        :type fields: list[str]
        :param mnemonic: Instruction the operand belongs to
        :type mnemonic: str

        A register operand has a role : 'src' if the instruction reads it, 'dst' if it writes it and
        'both' for the combined rd / rs1 of the compressed instructions.
        """
        self.name = name
        self.kind = kind
        self.fields = fields
        self.signed = kind == "imm" and name in _SIGNED_
        self.reserved = (mnemonic, name) in _RESERVED_
        self._nonzero_ = False

        # Is the register read (src), written (dst) or both by the instruction
        self.role = None
        if kind in _REG_NAMES_:
            written = name[:2] in ("rd", "fd", "vd") or (mnemonic, name) in _WRITTEN_
            self.role = "both" if name.startswith("rd_rs1") else "dst" if written else "src"

        # (lsb in encoding, mask, lsb in value) of each contiguous run of bits
        self._slices_ = []
        self._map_ = None

        if kind in _REG_NAMES_:
            self._slices_ = self._layout_(fields[0], None, 0)
            self._map_ = _REG_FIELDS_.get(fields[0], (kind, _FULL_))[1]
            self.width = 5
            self.scale = 1
            values = set(self._map_)
            if "_n0" in name:
                values -= {0}
            if "_n2" in name:
                values -= {0, 2}
        else:
            # Fields without a layout are concatenated, the last field being the least significant
            shift = 0
            for f in reversed(fields):
                self._slices_ = self._layout_(f, _FIELD_LAYOUT_.get(f), shift) + self._slices_
                shift += FIELDS[f][0] - FIELDS[f][1] + 1

            bits = [lsb + i for _, mask, lsb in self._slices_ for i in range(mask.bit_length())]
            assert len(bits) == len(set(bits)), f"Bits of {name} assigned twice"
            self.width = max(bits) + 1
            self.scale = 1 << min(bits)

            if self.signed:
                values = range(-(1 << (self.width - 1)), 1 << (self.width - 1), self.scale)
            else:
                values = range(0, 1 << self.width, self.scale)

            legal = _LEGAL_.get(name, None)
            if legal is not None:
                values = set(legal)
            elif "nz" in name:
                # The range is kept as it is, 0 is removed when it is used
                self._nonzero_ = True

        self._values_ = values

    @staticmethod
    def _layout_(field : str, layout : str | None, shift : int) -> list[tuple[int, int, int]]:
        """
        Convert the layout of a field to slices

        :param field: Field name
        :type field: str
        :param layout: Bit order of the value in the field, or None when the field holds the value unmodified
        :type layout: str
        :param shift: Position of the field in the value, when it has no layout
        :type shift: int
        :return: (lsb in encoding, mask, lsb in value) of each contiguous run of bits
        :rtype: list[tuple[int, int, int]]
        """
        if field not in FIELDS:
            raise ValueError(f"Unknown operand : {field}")
        msb, lsb = FIELDS[field]

        if layout is None:
            return [(lsb, (1 << (msb - lsb + 1)) - 1, shift)]

        slices = []
        pos = msb
        for part in layout.split("|"):
            hi, _, lo = part.partition(":")
            hi = int(hi)
            lo = int(lo) if lo else hi
            n = hi - lo + 1
            pos -= n
            slices.append((pos + 1, (1 << n) - 1, lo))
        assert pos == lsb - 1, f"Layout of {field} ({layout}) does not fill bits {msb}:{lsb}"
        return slices

    def __str__(self) -> str:
        """
        Return a string representation of the Operand.

        :return: String representation of the Operand.
        :rtype: str
        """
        return f"{self.name}({self.kind}:{self.min}..{self.max})"

    __repr__ = __str__

    @property
    def type(self) -> str:
        """
        Coarse type of operand

        :return: 'reg' or 'imm'
        :rtype: str
        """
        return "reg" if self.kind in _REG_NAMES_ else "imm"

    @property
    def min(self) -> int:
        """Lowest legal value"""
        return next(iter(self.values()))

    @property
    def max(self) -> int:
        """Highest legal value"""
        if isinstance(self._values_, range):
            last = self._values_[-1]
            return last if not (self._nonzero_ and last == 0) else self._values_[-2]
        return max(self._values_)

    def __len__(self) -> int:
        """
        Number of legal values

        :return: Number of legal values
        :rtype: int
        """
        return len(self._values_) - (1 if self._nonzero_ else 0)

    def values(self) -> Iterator[int]:
        """
        Legal values of the operand, in ascending order

        :return: Iterator of values
        :rtype: Iterator[int]
        """
        if isinstance(self._values_, range):
            return (v for v in self._values_ if not (self._nonzero_ and v == 0))
        return iter(sorted(self._values_))

    def is_legal(self, value : int) -> bool:
        """
        Is the value one the specification defines for the operand

        :param value: Operand value
        :type value: int
        :return: True if legal
        :rtype: bool
        """
        return value in self._values_ and not (self._nonzero_ and value == 0)

    def restrict(self, values : Iterable[int]) -> None:
        """
        Restrict the legal values of the operand (e.g. to the 16 registers of RV32E)

        :param values: Values to keep
        :type values: Iterable[int]
        """
        self._values_ = set(self.values()) & set(values)
        self._nonzero_ = False

    def value_name(self, value : int) -> str:
        """
        Name of a value : the ABI name of a register, otherwise the number

        :param value: Operand value
        :type value: int
        :return: Name
        :rtype: str
        """
        if self.kind in _REG_NAMES_:
            return _REG_NAMES_[self.kind][value]
        return str(value)

    def decode(self, encoding : int) -> int:
        """
        Extract the operand value from an instruction encoding

        :param encoding: Instruction encoding
        :type encoding: int
        :return: Operand Value
        :rtype: int
        """
        value = 0
        for lsb, mask, shift in self._slices_:
            value |= ((encoding >> lsb) & mask) << shift

        if self._map_ is not None:
            return self._map_[value]

        if self.signed and value >> (self.width - 1):
            value -= 1 << self.width

        return value


class Encoding:

    def __init__(self, mnemonic : str, match : int, mask : int, size : int, base : str, extensions : list[str]) -> None:
        """
        Constructor

        :param mnemonic: Instruction mnemonic
        :type encode: str
        :param match: Opcode encoding bits
        :type match: int
        :param mask: Opcode encoding bit mask
        :type mask: int
        :param size: Instruction size in bytes
        :type size: int
        :param base: Instruction base (i.e. RV32/RV64, or RV when common to both)
        :type base: str
        :param extensions: List of extensions the instruction belongs to. An entry naming more than
                           one extension (e.g. C_D) requires all of them.
        :type extensions: list[str]
        """
        self.mnemonic = mnemonic
        self.match = match
        self.mask = mask
        self.size = size
        self.base = base
        self.extensions = extensions
        self.extension = extensions[0] if extensions else None
        self.operands : dict[str, Operand] = {}

    def __str__(self) -> str:
        """
        Return a string representation of the Encoding.

        :return: String representation of the Encoding.
        :rtype: str
        """
        s = "="*70 + "\n"
        for k,v in self.__dict__.items():
            if isinstance(v, list):
                s += f"{k:<16} : {','.join(v)}\n"
            elif isinstance(v, dict):
                s += f"{k:<16} : {','.join(str(o) for o in v.values())}\n"
            else:
                s += f"{k:<16} : {v}\n"
        s += "="*70 + "\n"
        return s

    def matches(self, encoding : int) -> bool:
        """
        Does an instruction encoding match

        :param encoding: Instruction encoding
        :type encoding: int
        :return: True on match
        :rtype: bool
        """
        return (encoding & self.mask) == self.match

    def decode(self, encoding : int) -> dict[str, int]:
        """
        Extract the value of every operand from an instruction encoding

        :param encoding: Instruction encoding
        :type encoding: int
        :return: Operand values, indexed by operand name
        :rtype: dict[str, int]
        """
        return {k: o.decode(encoding) for k, o in self.operands.items()}

    @classmethod
    def get_mnemonic(cls, encoding : int) -> str | None:
        """
        Extract Mnemonic from the encoding

        :param encoding: Post masking encoding
        :type encoding: int
        :return: String mnemonic, None if the encoding is not an instruction of the ISA
        :rtype: str
        """
        return cls.get_encoding(encoding).mnemonic

    @classmethod
    def get_encoding(cls, encoding : int) -> Encoding:
        """
        Find the Encoding an instruction encoding belongs to.

        Where encodings overlap (c.jr is c.mv with rs2 = 0) the most specific one is returned.

        :param encoding: Post masking encoding
        :type encoding: int
        :return: Encoding object, :any:`UNKNOWN` if the encoding is not an instruction of the ISA
        :rtype: Encoding
        """
        global _index_
        if _index_ is None:
            _index_ = _build_index_()

        hit = _cache_.get(encoding, None)
        if hit is None:
            hit = UNKNOWN
            # 16 bit encodings are indexed by quadrant, 32 bit encodings by major opcode
            for e in _index_.get(encoding & (0x7f if (encoding & 0b11) == 0b11 else 0b11), []):
                # All zeros is the defined illegal instruction, not c.addi4spn with a reserved immediate
                if encoding != 0 and (encoding & e.mask) == e.match:
                    hit = e
                    break
            _cache_[encoding] = hit
        return hit

    @classmethod
    def get_operand(cls, encoding : int, name : str) -> int:
        """
        Extract operand value from encoding

        :param encoding: Post masking encoding
        :type encoding: int
        :param name: name of operand
        :type name: str
        :return: Operand Value
        :rtype: int
        """
        return cls.get_encoding(encoding).operands[name].decode(encoding)


UNKNOWN = Encoding(None, 0, 0, 4, "RV", [])
"""Encoding returned for anything which is not an instruction of the ISA (its mnemonic is None)"""

# Decode index (built on demand) and cache of decoded encodings
_index_ : dict[int, list[Encoding]] | None = None
_cache_ : dict[int, Encoding] = {}


def _build_index_() -> dict[int, list[Encoding]]:
    """
    Index the ISA for decoding : most specific mask first, by the low bits of the encoding

    :return: Encodings indexed by quadrant (16 bit) or major opcode (32 bit)
    :rtype: dict[int, list[Encoding]]
    """
    index = {}
    for e in sorted(ISA.values(), key=lambda e: -bin(e.mask).count("1")):
        low = 0b11 if e.size == 2 else 0x7f
        assert (e.mask & low) == low, f"{e.mnemonic} does not have a fixed opcode"
        index.setdefault(e.match & low, []).append(e)
    return index


def _operands_(mnemonic : str, fields : list[str]) -> dict[str, Operand]:
    """
    Group the variable fields of an encoding into operands

    :param mnemonic: Instruction mnemonic
    :type mnemonic: str
    :param fields: Variable fields
    :type fields: list[str]
    :return: Operands indexed by name, in the order of the reference
    :rtype: dict[str, Operand]
    """
    operands = {}
    for f in fields:
        # Join the two halves of a split immediate
        name, parts = f, [f]
        if f[-2:] in ("hi", "lo") and f[:-2] + "hi" in fields and f[:-2] + "lo" in fields:
            name, parts = f[:-2], [f[:-2] + "hi", f[:-2] + "lo"]
        if name in operands:
            continue

        if (mnemonic, name) in _KIND_OVERRIDES_:
            kind = _KIND_OVERRIDES_[(mnemonic, name)]
        elif name in _REG_FIELDS_:
            kind = _REG_FIELDS_[name][0]
        elif name == "csr":
            kind = "csr"
        else:
            kind = "imm"

        operands[name] = Operand(name, kind, parts, mnemonic)
    return operands


def extract_isa(ref : str, arg_lut : str | None = None) -> None:
    """
    Extract ISAs from instr_dict.json

    :param ref: Location of instr_dict.json
    :type ref: str
    :param arg_lut: Location of the riscv-opcodes arg_lut.csv giving the position of each field.
                    Defaults to the file next to ref, then to the copy in the package.
    :type arg_lut: str
    """
    global _index_

    if arg_lut is None:
        arg_lut = os.path.join(os.path.dirname(os.path.abspath(ref)), "arg_lut.csv")
        if not os.path.exists(arg_lut):
            arg_lut = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arg_lut.csv")

    # Read field positions
    FIELDS.clear()
    FIELDS.update(_EXTRA_FIELDS_)
    with open(arg_lut) as f:
        for row in csv.reader(f, skipinitialspace=True):
            if len(row) == 3:
                FIELDS[row[0].strip()] = (int(row[1]), int(row[2]))

    # Read reference json
    with open(ref) as f:
        ref = json.load(f)

    ISA.clear()
    _cache_.clear()
    _index_ = None

    # Process instructions
    for k,v in ref.items():
        name = k.replace("_", ".")
        # The RV32 form of an instruction which differs from the RV64 form
        mnemonic = name.removesuffix(".rv32")

        base = list(set([e.split("_", 1)[0].upper() for e in v["extension"]]))
        assert len(base) == 1
        extensions = [e.split("_", 1)[1].upper() for e in v["extension"]]
        # The reference gives the RV64 rev8 to Zbb alone. Zbkb has it too, as it has the RV32 one
        if name == "rev8" and "ZBKB" not in extensions:
            extensions.append("ZBKB")

        # Extract match and mask
        match = int(v["match"], 16)
        mask = int(v["mask"], 16)

        # Extract size (compressed)
        size = 2 if not v["encoding"].endswith("11") else 4

        enc = Encoding(mnemonic, match, mask, size, base[0], extensions)
        enc.operands = _operands_(mnemonic, v["variable_fields"])
        ISA[name] = enc


# Extensions implied by an extension
_IMPLIES_ = {
    'G': ['I', 'M', 'A', 'F', 'D', 'ZICSR', 'ZIFENCEI'],
    'E': ['I'],                                 # Same instructions, 16 registers
    'B': ['ZBA', 'ZBB', 'ZBS'],
    'Q': ['D'],
    'D': ['F'],
    'F': ['ZICSR'],
    'V': ['ZICSR'],
    'ZFH': ['ZFHMIN', 'F'],
    'ZFHMIN': ['F'],
    'ZDINX': ['ZFINX'],
    'ZHINX': ['ZHINXMIN', 'ZFINX'],
    'ZHINXMIN': ['ZFINX'],
    'ZFA': ['F'],
    'C': ['ZCA'],
    'ZCB': ['ZCA'],
    'ZCD': ['ZCA', 'D'],
    'ZCF': ['ZCA', 'F'],
    'ZCE': ['ZCA', 'ZCB', 'ZCMP', 'ZCMT'],
    'ZCMP': ['ZCA'],
    'ZCMT': ['ZCA', 'ZICSR'],
    'ZCMOP': ['ZCA'],
    'ZK': ['ZKN', 'ZKR', 'ZKT'],
    'ZKN': ['ZBKB', 'ZBKC', 'ZBKX', 'ZKNE', 'ZKND', 'ZKNH'],
    'ZKS': ['ZBKB', 'ZBKC', 'ZBKX', 'ZKSED', 'ZKSH'],
    'ZICFISS': ['ZIMOP', 'ZICSR'],
    'H': ['S'],
    'S': ['U', 'ZICSR'],
}


# Extensions which only gather others : they define no instruction of their own
_GROUPS_ = ("ZK", "ZKN", "ZKS")

# Instructions of Zcb which are the short form of an instruction of another extension
# Zfinx, Zdinx, Zhinx and Zhinxmin : the instructions of F, D, Zfh and Zfhmin on the integer registers
_INX_ = {"F": "ZFINX", "D": "ZDINX", "ZFH": "ZHINX", "ZFHMIN": "ZHINXMIN"}
# ... but for those which only move a value between memory or the integer registers and a floating point register
_NOT_INX_ = {"flw", "fsw", "fld", "fsd", "flh", "fsh", "fmv.x.w", "fmv.w.x", "fmv.x.d", "fmv.d.x", "fmv.x.h", "fmv.h.x"}

_ZCB_NEEDS_ = {"c.mul": ("M",), "c.zext.h": ("ZBB",), "c.sext.b": ("ZBB",), "c.sext.h": ("ZBB",), "c.zext.w": ("ZBA",)}


def resolve_extensions(base : str, extensions : Iterable[str]) -> set[str]:
    """
    Expand a list of extensions with the extensions they imply.

    The result uses the names of riscv-opcodes, so it also holds SYSTEM (the machine mode
    instructions mret and wfi, always present), and V for any Zve* subset, as riscv-opcodes
    files their instructions under V. A compiler records every subset in the elf file of a
    program for V, so when V itself is named the subsets are dropped. A Zve* left in the result
    therefore means the processor has only that subset.

    :param base: RV32 or RV64
    :type base: str
    :param extensions: Extensions, in any case
    :type extensions: Iterable[str]
    :return: Upper case extension names
    :rtype: set[str]
    """
    exts = {e.upper() for e in extensions} | {"SYSTEM"}
    vector = "V" in exts

    while True:
        new = {i for e in exts for i in _IMPLIES_.get(e, [])}
        if "C" in exts and "D" in exts:
            new.add("ZCD")
        if "C" in exts and "F" in exts and base == "RV32":
            new.add("ZCF")
        if "ZAAMO" in exts and "ZALRSC" in exts:
            new.add("A")
        if any(e.startswith("ZVE") for e in exts):
            new.add("V")
        if new <= exts:
            return {e for e in exts if not e.startswith("ZVE")} if vector else exts
        exts |= new


def _cache_block_(enc : Encoding) -> str:
    """Extension of a cache block instruction : cbo.zero is of Zicboz, the rest are of Zicbom"""
    return "ZICBOZ" if enc.mnemonic == "cbo.zero" else "ZICBOM"


def _enabled_(enc : Encoding, tag : str, exts : set[str]) -> bool:
    """
    Is an encoding available through one of the extension tags of the reference

    :param enc: Encoding
    :type enc: Encoding
    :param tag: Extension tag (reference file name without the base, e.g. ZBA or C_D)
    :type tag: str
    :param exts: Resolved extensions
    :type exts: set[str]
    :return: True if available
    :rtype: bool
    """
    parts = tag.split("_")

    # The compressed files are named after C, but the instructions belong to Zca / Zcf / Zcd
    if parts == ["C", "D"]:
        return "ZCD" in exts
    if parts == ["C", "F"]:
        return "ZCF" in exts
    if parts[0] == "C":
        parts[0] = "ZCA"

    # riscv-opcodes has one file for the cache block instructions of Zicbom and Zicboz
    if parts == ["ZICBO"]:
        return _cache_block_(enc) in exts

    # Zcb : the short forms of instructions of other extensions are there only with them
    if "ZCB" in parts and not all(e in exts for e in _ZCB_NEEDS_.get(enc.mnemonic, ())) and \
            not (enc.mnemonic == "c.mul" and "ZMMUL" in exts):
        return False

    # Zmmul is the multiply subset of M
    if parts == ["M"] and "M" not in exts:
        return "ZMMUL" in exts and enc.mnemonic.startswith("mul")

    return all(p in exts for p in parts) or _in_x_(enc, tag, exts) is not None


def _in_x_(enc : Encoding, tag : str, exts : set[str]) -> str | None:
    """
    The extension through which a floating point instruction is available on the integer registers
    (Zfinx, Zdinx, Zhinx, Zhinxmin), where it is not through the floating point registers

    :return: The extension (ZFINX ...), None if it is not
    """
    parts = tag.split("_")
    if not any(p in _INX_ for p in parts) or all(p in exts for p in parts) or enc.mnemonic in _NOT_INX_ or parts[0] == "C":
        return None
    mapped = [_INX_.get(p, p) for p in parts]
    return mapped[-1] if all(p in exts for p in mapped) else None


def prune_isa(base : str, extensions : Iterable[str]) -> int:
    """
    Reduce the ISA to the instructions of a base and set of extensions, and index it by mnemonic.

    :param base: RV32 or RV64
    :type base: str
    :param extensions: Extensions. Implied extensions are added (see :any:`resolve_extensions`)
    :type extensions: Iterable[str]
    :return: Number of encodings removed
    :rtype: int
    """
    global _index_

    exts = resolve_extensions(base, extensions)
    before = len(ISA)

    keep = {}
    for enc in ISA.values():
        if enc.base not in ["RV", base]:
            continue

        tags = [t for t in enc.extensions if _enabled_(enc, t, exts)]
        if len(tags) == 0:
            continue

        assert enc.mnemonic not in keep, f"Duplicate encoding of {enc.mnemonic}"

        # An instruction shared by several extensions belongs to the first which defines it, not to
        # one which only gathers others (rol is of Zbb or Zbkb, not Zkn)
        # Of the bit manipulation extensions, B comes before those of cryptography which repeat it
        own = sorted((t for t in tags if t not in _GROUPS_), key=lambda t: t not in ("ZBA", "ZBB", "ZBC", "ZBS"))
        enc.extension = own[0] if own else tags[0]

        # On the integer registers : the floating point operands are integer registers. A double of
        # Zdinx in RV32 is a pair, named by its even register
        inx = _in_x_(enc, enc.extension, exts)
        if inx is not None:
            enc.extension = inx
            # fadd.d : one format. fcvt.s.d : the destination, then the source
            formats = enc.mnemonic.split(".")[1:]
            for name, o in enc.operands.items():
                if o.kind == "f":
                    o.kind = "x"
                    if base == "RV32" and formats and formats[0 if name.startswith("fd") else -1] == "d":
                        o.restrict(range(0, 32, 2))
        if enc.extension == "ZICBO":
            enc.extension = _cache_block_(enc)
        # amocas.q, and amocas.d in RV32 : rd and rs2 name a pair, whose first register is even. An odd one is reserved
        if enc.mnemonic == "amocas.q" or (enc.mnemonic == "amocas.d" and base == "RV32"):
            for name in ("rd", "rs2"):
                enc.operands[name].restrict(range(0, 32, 2))

        # RV32E / RV64E
        if "E" in exts:
            for o in enc.operands.values():
                if o.kind == "x":
                    o.restrict(range(16))

        keep[enc.mnemonic] = enc

    # zext.h of Zbb is the pack (RV32) or packw (RV64) of Zbkb with a second source of x0. With
    # both extensions the instruction is zext.h, so x0 is not a register pack can name
    if "zext.h" in keep:
        for enc in (keep.get(m, None) for m in ("pack", "packw")):
            if enc is not None and keep["zext.h"].match & enc.mask == enc.match:
                enc.operands["rs2"].restrict([v for v in enc.operands["rs2"].values() if v != 0])

    ISA.clear()
    ISA.update(keep)
    _cache_.clear()
    _index_ = None

    return before - len(ISA)


__all__ = [
    "ISA",
    "FIELDS",
    "X_REGS",
    "F_REGS",
    "V_REGS",
    "UNKNOWN",
    "Operand",
    "Encoding",
    "extract_isa",
    "resolve_extensions",
    "prune_isa",
]
