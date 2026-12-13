"""
Generators of the F and D extension coverage : ``ISA/{F, D}/{load_store, computational,
conversion_move, compare, classify}/<mnemonic>``

The result and the flags of an instruction are those of operands chosen for what the operation is :
a value added to zero is that value, one divided by three is inexact. A class of result or a flag
which no operands give has no snippet (an addition never underflows, and never gives a signaling NaN).
"""

import struct

from avl_riscv_coverage import FP_CLASSES, ISA, NoSnippet, class_value, float_bits, generator

PRECISION = {"s": 32, "d": 64}
INTEGER = {"w": (32, True), "wu": (32, False), "l": (64, True), "lu": (64, False)}
MEMORY = {"flw": 4, "fsw": 4, "fld": 8, "fsd": 8}

ROUNDING_MODES = {"rne": 0, "rtz": 1, "rdn": 2, "rup": 3, "rmm": 4, "dyn": 7, "invalid": 5}

FUSED = ("fmadd", "fmsub", "fnmadd", "fnmsub")

# Values which are not a class : (single, double)
CONSTANTS = {
    "max": (0x7f7fffff, 0x7fefffffffffffff),            # The largest finite value
    "tiny": (0x00800000, 0x0010000000000000),           # The smallest normal value
    "above_one": (0x3f800001, 0x3ff0000000000001),      # The value after one
}


def value(name, width, flen):
    """
    Bits of a register holding a floating point value : a class, a constant, a number, or any of
    these with - before it
    """
    if isinstance(name, str) and name.startswith("-"):
        return value(name[1:], width, flen) ^ (1 << (width - 1))

    if name in CONSTANTS:
        bits = CONSTANTS[name][width == 64]
    elif isinstance(name, str):
        return float_bits(name, width, flen)
    else:
        bits = int.from_bytes(struct.pack("<f" if width == 32 else "<d", name), "little")
    return bits | ((((1 << (flen - width)) - 1) << width) if flen > width else 0)


def opposite(name):
    """The class of the same magnitude and the other sign"""
    return name.replace("negative", "+").replace("positive", "negative").replace("+", "positive")


# Operands (fs1, fs2, fs3) which raise each flag, by operation
FLAGS = {
    "fadd": {"NV": ("positive_infinity", "negative_infinity"), "OF": ("max", "max"), "NX": (1.0, "tiny")},
    "fsub": {"NV": ("positive_infinity", "positive_infinity"), "OF": ("max", "-max"), "NX": (1.0, "tiny")},
    "fmul": {"NV": ("positive_infinity", "positive_zero"), "OF": ("max", "max"), "UF": ("tiny", "tiny"), "NX": ("above_one", "above_one")},
    "fdiv": {"NV": ("positive_zero", "positive_zero"), "DZ": (1.0, "positive_zero"), "OF": ("max", "tiny"), "UF": ("tiny", "max"), "NX": (1.0, 3.0)},
    "fsqrt": {"NV": (-1.0,), "NX": (2.0,)},
    "fmin": {"NV": ("signaling_nan", 1.0)},
    "fmax": {"NV": ("signaling_nan", 1.0)},
    "feq": {"NV": ("signaling_nan", 1.0)},
    "flt": {"NV": ("quiet_nan", 1.0)},
    "fle": {"NV": ("quiet_nan", 1.0)},
}
for _op in FUSED:
    FLAGS[_op] = {flag: (*operands, "positive_zero") for flag, operands in FLAGS["fmul"].items()}

# Values of fs1 and fs2 for each result of a comparison
COMPARE = {
    "feq": {"true": (1.0, 1.0), "false": (1.0, 2.0)},
    "flt": {"true": (1.0, 2.0), "false": (1.0, 1.0)},
    "fle": {"true": (1.0, 1.0), "false": (2.0, 1.0)},
}

SPECIAL = {
    "other": (1.0, 1.0), "opposite_zeros": ("positive_zero", "negative_zero"),
    "one_nan": ("quiet_nan", 1.0), "both_nan": ("quiet_nan", "quiet_nan"),
}

# The value converted to each class of integer result
TO_INTEGER = {
    "min": "negative_infinity", "negative": -5.0, "minus_one": -1.0, "zero": "positive_zero", "one": 1.0,
    "positive": 5.0, "other": 5.0, "max": "positive_infinity",
}

# Square roots which are each class
ROOTS = {"positive_zero": "positive_zero", "negative_zero": "negative_zero", "positive_infinity": "positive_infinity", "positive_normal": 1.0, "quiet_nan": -1.0}


def result_operands(op, name):
    """Operands (fs1, fs2, fs3) of an operation whose result is of a class"""
    if name == "signaling_nan" and not op.startswith("fsgnj"):
        raise NoSnippet("the result of an operation is never a signaling NaN")

    nan = name == "quiet_nan"
    if op == "fadd":
        return name, "negative_zero"
    if op == "fsub":
        return name, "positive_zero"
    if op in ("fmul", "fdiv"):
        return name, 1.0
    if op in ("fmin", "fmax", "fsgnj"):
        return name, name
    if op == "fsgnjn":
        return name, 1.0 if name.startswith("negative") else -1.0
    if op == "fsgnjx":
        return name, 1.0
    if op == "fsqrt":
        if name not in ROOTS:
            raise NoSnippet(f"no square root is {name}")
        return (ROOTS[name],)
    if op == "fmadd":
        return name, 1.0, "negative_zero"
    if op == "fmsub":
        return name, 1.0, "positive_zero"
    if op == "fnmadd":
        return name if nan else opposite(name), 1.0, "positive_zero"
    if op == "fnmsub":
        return name if nan else opposite(name), 1.0, "negative_zero"
    raise NoSnippet(f"no snippet for the result of {op}")


@generator(r"ISA/(?:F|D)/(?:load_store|computational|conversion_move|compare|classify)/(?P<mnemonic>f.+)")
def floating_point(g, target, mnemonic):
    if mnemonic not in ISA or g.flen is None:
        return None

    enc = ISA[mnemonic]
    point, name = target.point, target.bin

    if mnemonic in MEMORY:
        if point == "alignment":
            return g.execute(mnemonic, address=0 if name == "aligned" else int(name.removeprefix("offset_")))
        if point == "exception":
            return g.memory_exception(mnemonic, name)
        return None

    op, *formats = mnemonic.split(".")
    dst, src = formats[0], formats[-1]
    src_width = PRECISION.get(src, 32 if src == "w" else None)
    sources = [n for n in ("fs1", "fs2", "fs3") if n in enc.operands]

    def execute(operands, fixed=None, flags=False):
        """With each floating point source a value. To see a flag raised, none is set before"""
        snippet = g.execute(mnemonic, fixed, values={n: value(v, src_width, g.flen) for n, v in zip(sources, operands, strict=False)})
        if flags:
            snippet.lines.insert(0, "    csrw    fflags, zero")
        return snippet

    ones = [1.0] * len(sources)

    if point == "rounding_mode":
        return g.execute(mnemonic, {"rm": ROUNDING_MODES[name]})

    if point == "dynamic_rounding_mode":
        # The mode held by frm, which is put back : an invalid one makes every instruction which uses it illegal
        snippet = g.execute(mnemonic, {"rm": 7})
        return type(snippet)([*g.li(5, ROUNDING_MODES[name]), "    csrw    frm, t0", *snippet.lines, "    csrw    frm, zero"])

    if point in ("fs1_class", "fs2_class", "fs3_class"):
        return g.execute(mnemonic, values={point[:3]: float_bits(name, src_width, g.flen)})

    if point == "signs":
        a, _, b = name.partition("_")
        return execute([1.0 if a == "positive" else -1.0, 1.0 if b == "positive" else -1.0])

    if point == "special":
        return execute(SPECIAL[name])

    if point == "class":
        return execute([name])

    if point == "result" and op in COMPARE:
        return execute(COMPARE[op][name])

    if point == "result" and dst in INTEGER:
        return execute([TO_INTEGER[name]])

    if point == "flags":
        if name == "none":
            if src in INTEGER:
                return g.execute(mnemonic, values={"rs1": 1})
            return execute(ones, flags=True)

        if op == "fcvt":
            if dst in INTEGER:
                operands = {"NV": ("positive_infinity",), "NX": (1.5,)}
            elif src in INTEGER:
                # An integer with more bits than the significand
                if name != "NX":
                    raise NoSnippet(f"a conversion from an integer does not raise {name}")
                snippet = g.execute(mnemonic, values={"rs1": (1 << (24 if dst == "s" else 53)) + 1})
                snippet.lines.insert(0, "    csrw    fflags, zero")
                return snippet
            elif (dst, src) == ("s", "d"):
                operands = {"NV": ("signaling_nan",), "OF": ("max",), "UF": ("positive_subnormal",), "NX": (1 / 3,)}
            else:
                operands = {"NV": ("signaling_nan",)}
        else:
            operands = FLAGS.get(op, {})

        if name not in operands:
            raise NoSnippet(f"no operands of {op} raise {name}")
        return execute(operands[name], flags=True)

    if point == "result_class":
        if name not in FP_CLASSES:
            return None

        if op == "fcvt" and src in INTEGER:
            integer = {"positive_zero": 0, "positive_normal": 1, "negative_normal": -1}.get(name, None)
            if integer is None or (integer < 0 and not INTEGER[src][1]):
                raise NoSnippet(f"no integer converts to {name}")
            return g.execute(mnemonic, values={"rs1": class_value("minus_one" if integer < 0 else "one" if integer else "zero", g.xlen)})

        if op == "fcvt":
            if name == "signaling_nan":
                raise NoSnippet("the result of an operation is never a signaling NaN")
            if name.endswith("subnormal"):
                if (dst, src) != ("s", "d"):
                    raise NoSnippet("every single precision value is a normal double precision value")
                # The smallest single precision value, which is a normal double precision value
                smallest = struct.unpack("<f", (1).to_bytes(4, "little"))[0]
                return execute([-smallest if name.startswith("negative") else smallest])
            return execute([name])

        return execute(result_operands(op, name))

    return None
