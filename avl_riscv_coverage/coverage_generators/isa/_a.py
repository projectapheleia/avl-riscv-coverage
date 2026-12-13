"""
Generators of the A extension coverage : ``ISA/A/{load_reserved_store_conditional,
atomic_memory_operation}/<mnemonic>``
"""

from avl_riscv_coverage import Snippet, class_value, generator

LRSC = ["lr.w", "sc.w", "lr.d", "sc.d"]
AMO = [f"amo{op}.{w}" for op in ("swap", "add", "xor", "and", "or", "min", "max", "minu", "maxu") for w in "wd"]

ORDERING = {"none": (0, 0), "rl": (0, 1), "aq": (1, 0), "aqrl": (1, 1)}

# What memory holds and rs2, which compare as each relation, signed or not
RELATIONS = {"less": (1, 2), "equal": (1, 1), "greater": (2, 1)}


def common(g, target, mnemonic):
    """The coverpoints every atomic instruction has"""
    if target.point == "ordering":
        aq, rl = ORDERING[target.bin]
        return g.execute(mnemonic, {"aq": aq, "rl": rl})
    if target.point == "exception":
        return g.memory_exception(mnemonic, target.bin)
    if target.point == "registers":
        return g.execute(mnemonic, g.registers(mnemonic, target.bin))
    return None


@generator(r"ISA/[^/]+/load_reserved_store_conditional/(?P<mnemonic>.+)")
def load_reserved_store_conditional(g, target, mnemonic):
    if mnemonic not in LRSC:
        return None

    if target.point == "result":
        store = g.execute(mnemonic)
        if target.bin == "success":
            # The reservation of a load reserved from the same address
            return Snippet(g.execute(mnemonic.replace("sc", "lr")).lines + store.lines)
        # A store conditional ends any reservation there is, so the next fails
        return Snippet(store.lines + store.lines)

    return common(g, target, mnemonic)


@generator(r"ISA/[^/]+/atomic_memory_operation/(?P<mnemonic>.+)")
def atomic_memory_operation(g, target, mnemonic):
    if mnemonic not in AMO:
        return None

    width = 32 if mnemonic.endswith(".w") else 64

    if target.point == "rs2_value":
        return g.execute(mnemonic, values={"rs2": class_value(target.bin, width)})
    if target.point == "memory_value":
        return g.execute(mnemonic, memory=class_value(target.bin, width))
    if target.point == "comparison":
        memory, rs2 = RELATIONS[target.bin]
        return g.execute(mnemonic, values={"rs2": rs2}, memory=memory)

    return common(g, target, mnemonic)
