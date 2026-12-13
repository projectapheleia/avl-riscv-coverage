"""
Generators of the memory hazard coverage : ``Hazards/memory/...``

A snippet is two accesses of the same memory with nothing between them. Memory is filled with
one value, the earlier instruction stores a second and the later a third : whichever store the
coverage needs to have changed memory has.

The overlap ``partial`` needs an access which is not aligned. On a processor which does not
support one it raises an exception, and the bin is not hit.
"""

from avl_riscv_coverage import DISCONTINUITIES, ISA, NoSnippet, Snippet, generator

# Hazard -> (the earlier instruction stores, the later stores, coverpoint of the earlier, of the later)
HAZARDS = {
    "load_after_store": (True, False, "store", "load"),
    "store_after_store": (True, True, "first", "second"),
    "store_after_load": (False, True, "load", "store"),
    "load_after_store_across": (True, False, "store", "load"),
}

# Instruction of each type, by size of access
STORES = {"store": {4: "sw", 2: "sh"}, "float_store": {4: "fsw"}, "atomic": {4: "amoswap.w"}}
LOADS = {"load": {4: "lw", 2: "lh"}, "float_load": {4: "flw"}, "atomic": {4: "amoswap.w"}}

# Overlap -> (size, offset) of the earlier and of the later access
OVERLAPS = {"same": ((4, 0), (4, 0)), "inside": ((4, 0), (2, 0)), "covers": ((2, 0), (4, 0)), "partial": ((4, 0), (4, 2))}

# Before the two accesses : memory holds one value, t4 and ft8 a second, t5 and ft9 a third
SETUP = [
    "    la      t3, gen_data + 4096",
    "    li      t4, 0x11111111",
    "    sw      t4, 0(t3)",
    "    sw      t4, 4(t3)",
    "    li      t4, 0x22222222",
    "    li      t5, 0x33333333",
]


def access(stores : bool, kind : str, size : int, offset : int, first : bool) -> str:
    """
    A load or a store of the memory t3 points at

    :param stores: A store, otherwise a load
    :param kind: Type of instruction
    :param size: Size of the access in bytes
    :param offset: Offset from t3
    :param first: It is the earlier of the two
    :return: Line of assembly
    :raises NoSnippet: The processor has no such instruction
    """
    mnemonic = (STORES if stores else LOADS).get(kind, {}).get(size, None)
    if mnemonic is None or mnemonic not in ISA:
        raise NoSnippet(f"no {'store' if stores else 'load'} of {size} bytes of the type {kind}")

    data = ("t4", "ft8") if first else ("t5", "ft9")
    if mnemonic == "amoswap.w":
        return f"    amoswap.w t6, {data[0]}, (t3)"
    register = (data if stores else ("t6", "ft10"))[mnemonic.startswith("f")]
    return f"    {mnemonic:<7} {register}, {offset}(t3)"


@generator(r"Hazards/memory/(?P<hazard>[^/]+)")
def memory(g, target, hazard):
    if hazard not in HAZARDS:
        return None

    first_stores, second_stores, first, second = HAZARDS[hazard]
    kinds = ["store" if first_stores else "load", "store" if second_stores else "load"]
    overlap, between = "same", None

    if target.point == "overlap":
        overlap = target.bin
    elif target.point == "discontinuity":
        between = target.bin
    elif target.point == first:
        kinds[0] = target.bin
    elif target.point == second:
        kinds[1] = target.bin
    else:
        return None
    if overlap not in OVERLAPS or between not in (None, *DISCONTINUITIES):
        return None
    if hazard.endswith("_across") and between is None:
        between = "jump"

    sizes = OVERLAPS[overlap]
    lines = list(SETUP)
    if "float_store" in kinds:
        lines += ["    fmv.w.x ft8, t4", "    fmv.w.x ft9, t5"]
    earlier, later = access(first_stores, kinds[0], *sizes[0], True), access(second_stores, kinds[1], *sizes[1], False)

    # The discontinuity, to the later access. The handler of a trap is made that access
    after = []
    if between == "taken_branch":
        jump = "    beq     zero, zero, 7f"
    elif between == "jump":
        jump = "    j       7f"
    elif between == "trap":
        lines += ["    la      s2, 7f", "    csrrw   s2, mtvec, s2"]
        after = ["    csrw    mtvec, s2"]
        jump = "    ecall"
    elif between == "trap_return":
        lines += ["    la      t0, 7f", "    csrw    mepc, t0", "    li      t0, 3 << 11", "    csrs    mstatus, t0"]
        jump = "    mret"

    if between is None:
        return Snippet([*lines, earlier, later])
    return Snippet([*lines, earlier, jump, "    nop", "    .balign 4", "7:", later, *after])
