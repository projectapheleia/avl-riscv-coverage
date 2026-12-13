"""
Generators of the register hazard coverage : ``Hazards/{integer, floating_point}/...``

A snippet is two instructions with nothing between them : the earlier and the later of the
dependency, on a register they share. Everything either needs is put in place before the first.
One instruction stands for each type (``CHOICES``), as the coverage is of types.

- read after write : the earlier writes a value the register did not hold
- write after write, write after read : the later writes a value the register did not hold
- across a discontinuity : the earlier, the branch, jump, trap or trap return, an instruction
  which is not executed, then the later
- after a write which was not executed : the same, the instruction which is not executed being
  the one which would have written

Where the later instruction uses the register as an address, the earlier produces one if it can
(add, mul, div). The others produce an address with no memory, and the later instruction raises
an access fault : it is still counted as reading its operands. The return address of a jump is
that of padding placed after it.

The first instruction of a trap handler is made the later instruction by pointing mtvec at it.
"""

import struct

from avl_riscv_coverage import DISCONTINUITIES, F_REGS, ISA, X_REGS, NoSnippet, Snippet, generator, register_operands
from avl_riscv_coverage._generate import _DATA_MIDDLE_, _NO_MEMORY_

# Register file of each level
FILES = {"integer": "x", "floating_point": "f"}

# Kind of dependency : is the register read (0) or written (1) by the later and by the earlier instruction
RELATIONS = {
    "read_after_write": (0, 1),
    "write_after_write": (1, 1),
    "write_after_read": (1, 0),
    "read_after_write_across": (0, 1),
    "read_after_squashed_write": (0, 1),
}
ADJACENT = ("read_after_write", "write_after_write", "write_after_read")
SQUASHED = "read_after_squashed_write"

# Instructions which stand for each type. The first which has the operand is used
CHOICES = {
    "computational": ("add",),
    "multiply": ("mul",),
    "divide": ("div",),
    "load": ("lw",),
    "store": ("sw",),
    "branch": ("beq",),
    "jump": ("jal", "jalr"),
    "atomic": ("amoswap.w",),
    "csr": ("csrrw",),
    "system": ("sfence.vma",),
    "float_load": ("flw",),
    "float_store": ("fsw",),
    "float_computational": ("fadd.s", "fmadd.s"),
    "float_divide": ("fdiv.s",),
    "float_compare": ("feq.s",),
    "float_convert": ("fcvt.w.s", "fcvt.s.w"),
}

# Type used where the bin does not say, and the operand which reads and which writes
DEFAULT = {"x": "computational", "f": "float_computational"}
OPERAND = {"x": ("rs1", "rd"), "f": ("fs1", "fd")}

# Instructions whose rs1 is an address, and those which can produce any value, an address included
ADDRESSED = ("lw", "sw", "flw", "fsw", "amoswap.w")
LOADABLE = ("add", "mul", "div")

# Registers of the instructions : none a snippet uses for itself
POOL = (28, 29, 30, 31, 16, 17, 18, 19, 20, 21, 22, 23)

# CSRs which hold any value : one for each instruction of a pair
MTVAL, MEPC = 0x343, 0x341


def single(g, value : float, boxed : bool = True) -> int:
    """Bits of a single precision value, as a floating point register holds it"""
    bits = struct.unpack("<I", struct.pack("<f", value))[0]
    return bits | (((1 << g.flen) - 1) ^ 0xffffffff) if boxed else bits


def choose(kind : str, access : int, file : str, names : tuple = (), count : int = 1) -> tuple:
    """
    Instruction which stands for a type, with operands in a register file

    :param kind: Type of instruction
    :param access: Operands read (0) or written (1)
    :param file: Register file
    :param names: Operands it must have. Not given, the first it has
    :param count: Number of operands, where they are not given
    :return: (mnemonic, operands)
    :raises NoSnippet: No instruction stands for the type with these operands
    """
    for mnemonic in CHOICES.get(kind, ()):
        if mnemonic not in ISA:
            continue
        found = [n for n, (f, _) in register_operands(ISA[mnemonic])[access].items() if f == file]
        if names and all(n in found for n in names):
            return mnemonic, list(names)
        if not names and len(found) >= count:
            return mnemonic, found[:count]
    raise NoSnippet(f"no snippet for an instruction of the type {kind} with these operands")


class Part:

    def __init__(self, g, mnemonic : str, pools : dict, first : bool) -> None:
        """
        One instruction of a pair

        :param g: Generator
        :param mnemonic: Instruction
        :param pools: Registers not yet used, of each file. Those of the instruction are taken
        :param first: It is the earlier of the two
        """
        self.g = g
        self.mnemonic = mnemonic
        self.first = first
        self.reads, self.writes = register_operands(ISA[mnemonic])
        self.registers = {}
        for file, field in [*self.reads.values(), *self.writes.values()]:
            if field not in self.registers:
                self.registers[field] = (file, pools[file].pop(0))
        self.immediates = {}
        self.slot = 0 if first else 16
        self.csr = MTVAL

    def share(self, access : int, names : list, number : int) -> None:
        """Make operands the register the pair shares"""
        for name in names:
            file, field = (self.reads, self.writes)[access][name]
            self.registers[field] = (file, number)

    def value(self) -> int | float:
        """The value the instruction writes, unless another is asked for : different for each of the pair"""
        if self.mnemonic == "feq.s":
            return 1 if self.first else 0
        if any(file == "f" for file, _ in self.writes.values()):
            return 3.0 if self.first else 5.0
        return 12 if self.first else 40

    def lines(self) -> list[str]:
        """The instruction, and the padding a jump which is executed lands after"""
        fixed = {field: number for field, (_, number) in self.registers.items()}
        fixed.update(self.immediates)
        if "csr" in ISA[self.mnemonic].operands:
            fixed["csr"] = self.csr
        line = [self.g.insn(self.mnemonic, self.g.operands(self.mnemonic, fixed))]
        return line + ["    .zero   8"] if self.mnemonic == "jal" else line

    def setup(self, value : int | float | str, given : set, used : set) -> list[str]:
        """
        What the instruction needs to be executed, and to write a value

        :param value: Value it writes : a number, or for add, mul and div a symbol
        :param given: Registers which are not set up, as (file, number)
        :param used: Integer registers in use
        :return: Lines of assembly
        """
        g, m = self.g, self.mnemonic
        address = f"gen_data + {_DATA_MIDDLE_ + self.slot}"
        memory = csr = None

        if m == "add":
            sources = {"rs1": value, "rs2": 0}
        elif m in ("mul", "div"):
            sources = {"rs1": value, "rs2": 1}
        elif m == "lw":
            sources, memory = {"rs1": address}, value
        elif m == "sw":
            sources = {"rs1": address, "rs2": 1}
        elif m == "beq":
            # To the instruction after, taken or not
            sources = {"rs1": 1, "rs2": 2}
            self.immediates["bimm12"] = 4
        elif m == "jal":
            # Over the padding its return address is that of
            sources = {}
            self.immediates["jimm20"] = 12
        elif m == "jalr":
            sources = {"rs1": "7f" if self.first else "9f"}
        elif m == "amoswap.w":
            sources, memory = {"rs1": address, "rs2": 1}, value
        elif m == "csrrw":
            sources, csr = {"rs1": 77}, value
        elif m == "sfence.vma":
            sources = {"rs1": 4096, "rs2": 0}
        elif m == "flw":
            sources, memory = {"rs1": address}, single(g, value, False)
        elif m == "fsw":
            sources = {"rs1": address, "fs2": 1.0}
        elif m == "fadd.s":
            sources = {"fs1": value, "fs2": 0.0}
        elif m == "fmadd.s":
            sources = {"fs1": value, "fs2": 1.0, "fs3": 0.0}
        elif m == "fdiv.s":
            sources = {"fs1": value, "fs2": 1.0}
        elif m == "feq.s":
            sources = {"fs1": 1.0, "fs2": 1.0 if value == 1 else 2.0}
        elif m == "fcvt.w.s":
            sources = {"fs1": float(value)}
        elif m == "fcvt.s.w":
            sources = {"rs1": int(value)}
        else:
            raise NoSnippet(f"no snippet for {m}")

        lines = []
        if memory is not None:
            lines += g.store(memory, 4, self.slot, used)
        if csr is not None:
            (t,) = g.temporaries(1, used)
            lines += [*g.li(t, csr), f"    csrw    {self.csr:#x}, {g.x(t)}"]

        # The first operand of a register gives it its value
        done = set(given)
        for name, v in sources.items():
            file, field = self.reads[name]
            register = self.registers[field]
            if register in done:
                continue
            done.add(register)
            if file == "f":
                lines += g.load_float(register[1], single(g, v), used)
            elif isinstance(v, str):
                lines += [f"    la      {g.x(register[1])}, {v}"]
            else:
                lines += g.li(register[1], v)
        return lines


def sequence(g, file : str, relation : str, later : str, names : tuple = (), earlier : str | None = None, between : str = "jump",
             register : int | None = None, count : int = 1) -> Snippet:
    """
    Snippet for a dependency between two instructions

    :param g: Generator
    :param file: Level of the register file
    :param relation: Kind of dependency
    :param later: Type of the later instruction
    :param names: Operands of the later instruction which are the register. Not given, the first it has
    :param earlier: Type of the earlier instruction. Not given, that of the file
    :param between: Discontinuity between them, for a dependency across one
    :param register: The register. Not given, one is chosen
    :param count: Number of operands of the later instruction, where they are not given
    :return: Snippet
    :raises NoSnippet: There is no snippet for the dependency
    """
    kind = FILES[file]
    current, previous = RELATIONS[relation]
    adjacent, squashed = relation in ADJACENT, relation == SQUASHED

    pools = {f: [r for r in POOL if (f, r) != (kind, register)] for f in ("x", "f")}
    shared = (kind, register if register is not None else pools[kind].pop(0))
    saved = pools["x"].pop(0)

    b_mnemonic, b_names = choose(later, current, kind, names, count)
    a_mnemonic, a_names = choose(earlier or DEFAULT[kind], previous, kind)
    a, b = Part(g, a_mnemonic, pools, True), Part(g, b_mnemonic, pools, False)
    a.share(previous, a_names, shared[1])
    b.share(current, b_names, shared[1])

    used = {number for part in (a, b) for f, number in part.registers.values() if f == "x"} | {saved}
    setup, after = [], []
    (t,) = g.temporaries(1, used)

    if squashed:
        # The earlier instruction is not executed. The later reads what the register holds
        a.setup(a.value(), set(), used)
        setup += b.setup(b.value(), set(), used)
    elif current == 1:
        # The later instruction writes : a value which differs from that the earlier wrote or read
        b.csr = MEPC
        setup += a.setup(a.value(), set(), used) + b.setup(b.value(), set(), used)
    else:
        # The later instruction reads what the earlier wrote : an address, if that is what it is to it
        value = a.value()
        addressed = kind == "x" and "rs1" in b_names and b_mnemonic in ADDRESSED
        jumps = kind == "x" and "rs1" in b_names and b_mnemonic == "jalr"
        if addressed or jumps:
            if a_mnemonic in LOADABLE:
                value = "9f" if jumps else f"gen_data + {_DATA_MIDDLE_ + b.slot}"
            elif between == "trap" and not adjacent:
                raise NoSnippet("the first instruction of the handler would trap")
            elif a_mnemonic == "jal":
                # The return address is that of the padding after the jump
                if jumps:
                    b.immediates["imm12"] = 12 if adjacent else 20
            else:
                if a_mnemonic == "feq.s":
                    # 0 or 1 : the lowest offset keeps the address away from that of any device
                    if "imm12" in ISA[b_mnemonic].operands:
                        b.immediates["imm12"] = -2048
                else:
                    value = _NO_MEMORY_
                if jumps:
                    # Nothing is at the address : the handler continues after the jump
                    setup += g._resume_("9f", used)
                    after += [f"    la      {g.x(t)}, gen_frame", f"    SX      zero, GEN_RESUME({g.x(t)})"]

        # A value the earlier instruction does not write
        setup += g.li(shared[1], 0x5a5) if kind == "x" else g.load_float(shared[1], single(g, 7.0), used)
        setup += a.setup(value, set(), used) + b.setup(b.value(), {shared}, used)

    # The discontinuity, to the later instruction
    if adjacent:
        body = a.lines()
    else:
        if between == "taken_branch":
            jump = g.insn("beq", {"rs1": 0, "rs2": 0, "bimm12": 8})
        elif between == "jump":
            jump = g.insn("jal", {"rd": 0, "jimm20": 8})
        elif between == "trap":
            setup += [f"    la      {g.x(saved)}, 7f", f"    csrrw   {g.x(saved)}, mtvec, {g.x(saved)}"]
            after[:0] = [f"    csrw    mtvec, {g.x(saved)}"]
            jump = g.insn("ecall", {})
        elif between == "trap_return":
            setup += [f"    la      {g.x(t)}, 7f", f"    csrw    mepc, {g.x(t)}", *g.li(t, 3 << 11), f"    csrs    mstatus, {g.x(t)}"]
            jump = g.insn("mret", {})
        else:
            raise NoSnippet(f"no snippet for the discontinuity {between}")

        # The instruction after it is not executed : the one which would have written, or nothing
        skipped = a.lines()[0] if squashed else g.insn("addi", {"rd": 0, "rs1": 0, "imm12": 0})
        body = ([] if squashed else a.lines()) + [jump, skipped]

    return Snippet(setup + ["    .balign 4", *body, "7:", *b.lines(), "9:", *after])


@generator(r"Hazards/(?P<file>integer|floating_point)/registers")
def registers(g, target, file):
    kind = FILES[file]
    names = X_REGS if kind == "x" else F_REGS
    if target.point not in RELATIONS or target.bin not in names:
        return None
    return sequence(g, file, target.point, DEFAULT[kind], (OPERAND[kind][RELATIONS[target.point][0]],), register=names.index(target.bin))


@generator(r"Hazards/(?P<file>integer|floating_point)/(?P<relation>[^/]+)/(?P<later>[^/]+)")
def dependency(g, target, file, relation, later):
    if relation not in RELATIONS:
        return None

    # Which operands depend on the instruction before : one, or two at once
    if target.point == "operands":
        if target.bin == "several":
            return sequence(g, file, relation, later, count=2)
        return sequence(g, file, relation, later, (target.bin,))

    if target.point == "discontinuity":
        if target.bin not in DISCONTINUITIES:
            return None
        return sequence(g, file, relation, later, between=target.bin)

    # An operand, and the type of the earlier instruction
    return sequence(g, file, relation, later, (target.point,), earlier=target.bin)
