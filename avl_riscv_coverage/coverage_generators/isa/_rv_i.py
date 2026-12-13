"""
Generators of the base integer ISA coverage : ``ISA/I/{computational, control_transfer, load_store,
memory_ordering, environment}/<mnemonic>``
"""

from avl_riscv_coverage import ISA, NoSnippet, class_value, generator, sext, value_class, zext

REG_IMM = ["addi", "slti", "sltiu", "xori", "ori", "andi", "slli", "srli", "srai", "addiw", "slliw", "srliw", "sraiw"]
UPPER = ["lui", "auipc"]
REG_REG = ["add", "sub", "sll", "slt", "sltu", "xor", "srl", "sra", "or", "and", "addw", "subw", "sllw", "srlw", "sraw"]

BRANCHES = ["beq", "bne", "blt", "bge", "bltu", "bgeu"]

LOADS = {"lb": 1, "lh": 2, "lw": 4, "ld": 8, "lbu": 1, "lhu": 2, "lwu": 4}
STORES = {"sb": 1, "sh": 2, "sw": 4, "sd": 8}

# Operands of each pseudoinstruction
IDIOMS = {
    "nop": {"rd": 0, "rs1": 0, "imm12": 0}, "mv": {"imm12": 0}, "seqz": {"imm12": 1}, "not": {"imm12": -1}, "snez": {"rs1": 0}, "sext.w": {"imm12": 0},
}

# Values of rs1 and rs2 which compare as each relation, signed or not
RELATIONS = {"less": (1, 2), "equal": (1, 1), "greater": (2, 1)}

# Values of rs1 and rs2 with each combination of sign bits
SIGNS = {"both_clear": (1, 2), "rs2_set": (1, -1), "rs1_set": (-1, 1), "both_set": (-1, -2)}

# Bits of the predecessor and successor sets of a fence
ACCESS = {"none": 0b0000, "memory": 0b0011, "io": 0b1100, "both": 0b1111}
ORDERINGS = {
    "pause": {"fm": 0, "pred": 0b0001, "succ": 0, "rd": 0, "rs1": 0},
    "fence.tso": {"fm": 8, "pred": 0b0011, "succ": 0b0011},
    "iorw_iorw": {"fm": 0, "pred": 0b1111, "succ": 0b1111},
    "other": {"fm": 0, "pred": 0b0011, "succ": 0b0011},
}

# Link registers
RETURN_ADDRESS_STACK = {"none": {}, "pop": {"rs1": 1}, "push": {"rd": 1}, "pop_push": {"rd": 1, "rs1": 5}, "push_same": {"rd": 1, "rs1": 1}}


@generator(r"ISA/(?:I|E)/computational/(?P<mnemonic>.+)")
def computational(g, target, mnemonic):
    if mnemonic not in REG_IMM + UPPER + REG_REG:
        return None

    point, name = target.point, target.bin
    width = 32 if mnemonic.endswith("w") else g.xlen
    unsigned = mnemonic in ("sltu", "sltiu")
    sub = mnemonic.startswith("sub")
    ext = zext if unsigned else sext

    def second(b):
        # rs2, or the immediate, as the bits the instruction uses
        return zext(b, width)

    if point == "registers":
        return g.execute(mnemonic, g.registers(mnemonic, name))
    if point == "destination":
        return g.execute(mnemonic, {"rd": 0} if name == "x0" else {})
    if point in ("rs1_value", "rs2_value"):
        return g.execute(mnemonic, values={point[:3]: class_value(name, width)})
    if point == "result":
        if mnemonic == "auipc":
            # The address of the instruction and an offset. The test is taken to be loaded where spike
            # loads it, in the upper half of the first 4GB : the largest offset takes it to the lower half
            if name == "positive":
                return g.execute(mnemonic, {"imm20": 0x80000})
            if name == "negative" and g.xlen == 32:
                return g.execute(mnemonic)
            raise NoSnippet("the result of auipc is the address of the test")
        return g.find(mnemonic, lambda a, b, r: value_class(r, width) == name)

    if point == "overflow":
        def overflow(a, b, r):
            total = sext(a, width) - sext(second(b), width) if sub else sext(a, width) + sext(second(b), width)
            return name == ("positive" if total >= 1 << (width - 1) else "negative" if total < -(1 << (width - 1)) else "none")
        return g.find(mnemonic, overflow)

    if point == "carry":
        def carry(a, b, r):
            if sub:
                return name == ("borrow" if zext(a, width) < second(b) else "no_borrow")
            return name == ("carry" if zext(a, width) + second(b) >= 1 << width else "no_carry")
        return g.find(mnemonic, carry)

    if point == "comparison":
        return g.find(mnemonic, lambda a, b, r: name == ("less" if ext(a, width) < ext(second(b), width) else "equal" if ext(a, width) == ext(second(b), width) else "greater"))

    if point == "shift_amount":
        return g.execute(mnemonic, values={"rs1": 5, "rs2": {"zero": 0, "one": 1, "other": 5, "max": width - 1}[name]})
    if point == "upper_bits":
        return g.execute(mnemonic, values={"rs1": 5, "rs2": 1 if name == "zero" else width + 1})

    if point == "idiom":
        # Any other immediate is not the idiom
        return g.execute(mnemonic, IDIOMS[name] if name in IDIOMS else {"imm12": 5} if "imm12" in ISA[mnemonic].operands else {})

    return None


@generator(r"ISA/(?:I|E)/control_transfer/(?P<mnemonic>.+)")
def control_transfer(g, target, mnemonic):
    if mnemonic not in ["jal", "jalr"] + BRANCHES:
        return None

    point, name = target.point, target.bin

    if point == "link":
        return g.execute(mnemonic, {"none": {"rd": 0}, "ra": {"rd": 1}, "t0": {"rd": 5}}.get(name, {}))
    if point == "return_address_stack":
        return g.execute(mnemonic, RETURN_ADDRESS_STACK[name])
    if point == "target_lsb":
        return g.execute(mnemonic, values={"rs1": 1} if name == "set" else {})

    if point == "direction":
        offset = "jimm20" if mnemonic == "jal" else "bimm12"
        return g.execute(mnemonic, {offset: {"backwards": -16, "self": 0}[name]} if name != "forwards" else {})

    if point == "taken":
        return g.execute(mnemonic, taken=name == "taken")
    if point == "takenXdirection":
        taken, direction = name.split(", ")
        return g.execute(mnemonic, {"bimm12": -16} if direction == "backwards" else {}, taken=taken == "taken")

    if point == "comparison":
        a, b = RELATIONS[name]
        return g.execute(mnemonic, values={"rs1": a, "rs2": b})
    if point == "signs":
        a, b = SIGNS[name]
        return g.execute(mnemonic, values={"rs1": a, "rs2": b})
    if point == "registers":
        return g.execute(mnemonic, g.registers(mnemonic, name, ("rs1", "rs2")))

    return None


@generator(r"ISA/(?:I|E)/load_store/(?P<mnemonic>.+)")
def load_store(g, target, mnemonic):
    size = LOADS.get(mnemonic, STORES.get(mnemonic, None))
    if size is None:
        return None

    point, name = target.point, target.bin

    if point == "alignment":
        return g.execute(mnemonic, address=0 if name == "aligned" else int(name.removeprefix("offset_")))
    if point == "exception":
        return g.memory_exception(mnemonic, name)
    if point == "destination":
        return g.execute(mnemonic, {"rd": 0} if name == "x0" else {})

    if mnemonic in LOADS:
        if point == "registers":
            return g.execute(mnemonic, g.registers(mnemonic, name, ("rd", "rs1")))
        if point == "value":
            top = 1 << (8 * size - 1)
            return g.execute(mnemonic, memory={"zero": 0, "positive": 1, "top_bit_clear": 1, "negative": top, "top_bit_set": top}[name])
    else:
        if point == "registers":
            return g.execute(mnemonic, g.registers(mnemonic, name, ("rs1", "rs2")))
        if point == "value":
            return g.execute(mnemonic, values={"rs2": class_value(name, 8 * size)})

    return None


@generator(r"ISA/[^/]+/memory_ordering/fence")
def memory_ordering(g, target):
    if target.point == "predecessor":
        return g.execute("fence", {"pred": ACCESS[target.bin]})
    if target.point == "successor":
        return g.execute("fence", {"succ": ACCESS[target.bin]})
    if target.point == "ordering":
        return g.execute("fence", ORDERINGS[target.bin])
    return None


@generator(r"ISA/[^/]+/environment/(?P<mnemonic>ecall|ebreak)")
def environment(g, target, mnemonic):
    return g.execute(mnemonic, mode=target.bin) if target.point == "mode" else None
