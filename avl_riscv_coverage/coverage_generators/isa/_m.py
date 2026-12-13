"""
Generators of the M extension coverage : ``ISA/M/{multiplication, division}/<mnemonic>``
"""

from avl_riscv_coverage import class_value, generator, sext, value_class, zext

# Signed operands of each instruction : (rs1, rs2)
MULTIPLY = {"mul": (True, True), "mulh": (True, True), "mulhsu": (True, False), "mulhu": (False, False), "mulw": (True, True)}
DIVIDE = {"div": True, "divu": False, "rem": True, "remu": False, "divw": True, "divuw": False, "remw": True, "remuw": False}


def common(g, target, mnemonic, width, signed):
    """The coverpoints multiplication and division share. signed is that of rs1, rs2 and the result"""
    point, name = target.point, target.bin

    if point == "registers":
        return g.execute(mnemonic, g.registers(mnemonic, name))
    if point in ("rs1_value", "rs2_value"):
        return g.execute(mnemonic, values={point[:3]: class_value(name, width, signed[point == "rs2_value"])})
    if point == "result":
        return g.find(mnemonic, lambda a, b, r: value_class(r, width, signed[2]) == name)
    return None


@generator(r"ISA/[^/]+/multiplication/(?P<mnemonic>.+)")
def multiplication(g, target, mnemonic):
    if mnemonic not in MULTIPLY:
        return None

    width = 32 if mnemonic.endswith("w") else g.xlen
    signed = MULTIPLY[mnemonic]
    name = target.bin

    def sources(a, b):
        return (sext if signed[0] else zext)(a, width), (sext if signed[1] else zext)(b, width)

    if target.point == "signs":
        def signs(a, b, r):
            a, b = sources(a, b)
            return name == ("_".join(n for n, s, v in (("rs1", signed[0], a), ("rs2", signed[1], b)) if s and v < 0) or "none")
        return g.find(mnemonic, signs)

    if target.point == "product":
        def product(a, b, r):
            a, b = sext(a, width), sext(b, width)
            return name == ("fits" if -(1 << (width - 1)) <= a * b < 1 << (width - 1) else "truncated")
        return g.find(mnemonic, product)

    return common(g, target, mnemonic, width, (*signed, True))


@generator(r"ISA/[^/]+/division/(?P<mnemonic>.+)")
def division(g, target, mnemonic):
    if mnemonic not in DIVIDE:
        return None

    width = 32 if mnemonic.endswith("w") else g.xlen
    signed = DIVIDE[mnemonic]
    ext = sext if signed else zext
    name = target.bin

    if target.point == "case":
        def case(a, b, r):
            a, b = ext(a, width), ext(b, width)
            return name == ("divide_by_zero" if b == 0 else "overflow" if signed and a == -(1 << (width - 1)) and b == -1 else "normal")
        return g.find(mnemonic, case)

    if target.point == "signs":
        def signs(a, b, r):
            a, b = sext(a, width), sext(b, width)
            return a != 0 and b != 0 and name == f"{'negative' if a < 0 else 'positive'}_{'negative' if b < 0 else 'positive'}"
        return g.find(mnemonic, signs)

    if target.point == "remainder":
        def remainder(a, b, r):
            a, b = ext(a, width), ext(b, width)
            return b != 0 and name == ("zero" if abs(a) % abs(b) == 0 else "non_zero")
        return g.find(mnemonic, remainder)

    return common(g, target, mnemonic, width, (signed, signed, signed))
