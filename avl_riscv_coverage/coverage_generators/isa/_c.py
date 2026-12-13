"""
Generators of the C extension coverage : ``ISA/C/alignment`` and ``ISA/C/{encoding, load_store,
control_transfer, computational, breakpoint}/<mnemonic>``
"""

import itertools

from avl_riscv_coverage import ISA, Encoding, NoSnippet, Snippet, class_value, default_value, encoding_of, generator, value_class

# Is an encoding a hint, given its operands with an excluded value. c.nop is the reverse
HINTS = {m: bool for m in ("c.addi", "c.li", "c.lui", "c.mv", "c.add", "c.slli", "c.srli", "c.srai")} | {"c.nop": lambda illegal: not illegal}
RESERVED = ["c.addi4spn", "c.addi16sp", "c.addiw", "c.lui", "c.lwsp", "c.ldsp", "c.jr"]

MEMORY = {
    "c.lwsp": 4, "c.ldsp": 8, "c.flwsp": 4, "c.fldsp": 8, "c.swsp": 4, "c.sdsp": 8, "c.fswsp": 4, "c.fsdsp": 8,
    "c.lw": 4, "c.ld": 8, "c.flw": 4, "c.fld": 8, "c.sw": 4, "c.sd": 8, "c.fsw": 4, "c.fsd": 8,
}

COMPUTATIONAL = [
    "c.li", "c.lui",
    "c.addi", "c.addiw", "c.addi16sp", "c.addi4spn", "c.slli", "c.srli", "c.srai", "c.andi",
    "c.mv", "c.add", "c.and", "c.or", "c.xor", "c.sub", "c.addw", "c.subw",
]

# An instruction of four bytes which does nothing, at whatever address it is
NOP = "    .insn   4, 0x00000013"


def operand(enc, *prefixes):
    """Name of the first operand of an encoding which starts with one of a list of prefixes"""
    return next((n for n in enc.operands if n.startswith(prefixes)), None)


@generator(r"ISA/C/alignment")
def alignment(g, target):
    point, name = target.point, target.bin

    if point == "instruction":
        size, _, aligned = name.partition("_bit_")
        return Snippet(["    .balign 4"] + ([] if aligned == "aligned" else ["    c.nop"]) + ["    c.nop" if size == "16" else NOP])

    if point == "page_boundary":
        if name == "within":
            return Snippet(["    .balign 4", NOP])
        # Its first half is the last two bytes of a page
        return Snippet(["    j       5f", "    .balign 4096", "    .zero   4094", "5:", NOP])

    if point == "target":
        # A jump which is not to the instruction after it
        return Snippet(["    j       5f", "    .balign 4", "    c.nop", "    c.nop"] + ([] if name == "aligned" else ["    c.nop"]) + ["5:", "    c.nop"])

    return None


def encodings(mnemonic):
    """Operands of an instruction with each combination of values the specification excludes, and what the encoding is then"""
    enc = ISA[mnemonic]
    hint, reserved = HINTS.get(mnemonic, None), mnemonic in RESERVED

    choices = []
    for o in enc.operands.values():
        usual = min(v for v in o.values() if v >= 10) if o.type == "reg" and any(v >= 10 for v in o.values()) else default_value(o)
        choices.append(list(dict.fromkeys([usual, 0, o.scale, 2])))

    for values in itertools.product(*choices):
        ops = dict(zip(enc.operands, values, strict=True))
        try:
            word = encoding_of(mnemonic, ops)
        except NoSnippet:
            continue
        # With some values it is another instruction. A value the field cannot hold is another value
        if Encoding.get_encoding(word).mnemonic != mnemonic:
            continue
        ops = enc.decode(word)

        illegal = [n for n, v in ops.items() if not enc.operands[n].is_legal(v)]
        if reserved and any(enc.operands[n].kind == "imm" or hint is None for n in illegal):
            yield "reserved", ops
        elif hint is not None and hint(illegal):
            yield "hint", ops
        else:
            yield "instruction", ops


@generator(r"ISA/C/encoding/(?P<mnemonic>.+)")
def encoding(g, target, mnemonic):
    if mnemonic not in ISA:
        return None

    wanted = None
    if target.point == "encoding":
        wanted = target.bin
    elif target.point == "exception":
        # A reserved encoding is illegal
        wanted = "reserved" if target.bin == "illegal_instruction" else "instruction"
    else:
        return None

    for kind, ops in encodings(mnemonic):
        if kind == wanted:
            return g.execute(mnemonic, ops, checked=False)
    raise NoSnippet(f"{mnemonic} has no {wanted} encoding")


@generator(r"ISA/C/load_store/(?P<mnemonic>.+)")
def load_store(g, target, mnemonic):
    if mnemonic not in MEMORY:
        return None

    if target.point == "alignment":
        return g.execute(mnemonic, address=0 if target.bin == "aligned" else int(target.bin.removeprefix("offset_")))
    if target.point == "registers":
        return g.execute(mnemonic, g.registers(mnemonic, target.bin, ("rd_p", "rs2_p", "rs1_p")))
    if target.point == "exception":
        return g.memory_exception(mnemonic, target.bin)
    return None


@generator(r"ISA/C/control_transfer/(?P<mnemonic>.+)")
def control_transfer(g, target, mnemonic):
    if mnemonic not in ("c.j", "c.jal", "c.jr", "c.jalr", "c.beqz", "c.bnez"):
        return None

    enc = ISA[mnemonic]
    point, name = target.point, target.bin
    offset = operand(enc, "c_imm12", "c_bimm9")
    rs1 = operand(enc, "rs1", "c_rs1")

    if point == "return_address_stack":
        return g.execute(mnemonic, {rs1: {"pop": 1, "push_same": 1, "pop_push": 5}[name]} if name in ("pop", "push_same", "pop_push") else {})
    if point == "target_lsb":
        return g.execute(mnemonic, values={"rs1": 1} if name == "set" else {})
    if point == "direction":
        return g.execute(mnemonic, {offset: {"backwards": -16, "self": 0}[name]} if name != "forwards" else {})
    if point == "taken":
        return g.execute(mnemonic, taken=name == "taken")
    if point == "takenXdirection":
        taken, direction = name.split(", ")
        return g.execute(mnemonic, {offset: -16} if direction == "backwards" else {}, taken=taken == "taken")
    if point == "value":
        return g.execute(mnemonic, values={"rs1": class_value(name, g.xlen)})
    return None


@generator(r"ISA/C/computational/(?P<mnemonic>.+)")
def computational(g, target, mnemonic):
    if mnemonic not in COMPUTATIONAL:
        return None

    enc = ISA[mnemonic]
    point, name = target.point, target.bin
    width = 32 if mnemonic.endswith("w") else g.xlen
    rs1 = operand(enc, "rd_rs1")
    rs2 = operand(enc, "rs2", "c_rs2")

    if point == "registers":
        return g.execute(mnemonic, g.registers(mnemonic, name, (rs1, rs2)))
    if point in ("rs1_value", "rs2_value"):
        return g.execute(mnemonic, values={point[:3]: class_value(name, width)})
    if point == "result":
        return g.find(mnemonic, lambda a, b, r: value_class(r, g.xlen) == name)
    return None


@generator(r"ISA/C/breakpoint/c\.ebreak")
def breakpoint(g, target):
    return g.execute("c.ebreak", mode=target.bin) if target.point == "mode" else None
