"""
Generators of the privileged instruction coverage : ``ISA/Machine/{trap_return, wait_for_interrupt,
exceptions}`` and ``ISA/S/memory_management_fence``
"""

from avl_riscv_coverage import ISA, NoSnippet, Snippet, generator, operand_value


@generator(r"ISA/(?:Machine|S)/trap_return/(?P<mnemonic>mret|sret)")
def trap_return(g, target, mnemonic):
    point, name = target.point, target.bin

    if point == "mode":
        return g.execute(mnemonic, mode=name)
    if point == "transition":
        source, _, to = name.partition("_to_")
        return g.execute(mnemonic, mode=source, returns=to)
    if point == "exception":
        # Illegal below the mode it returns from
        return g.execute(mnemonic, mode=g.lower_mode() if name == "illegal_instruction" else "M")
    return None


@generator(r"ISA/(?:Machine|S)/wait_for_interrupt/wfi")
def wait_for_interrupt(g, target):
    point, name = target.point, target.bin

    if point == "mode":
        return g.execute("wfi", mode=name)

    if point == "exception":
        if name == "none":
            return g.execute("wfi")

        # With supervisor mode it is illegal in user mode. Without, where mstatus.TW says it is
        lower = g.lower_mode()
        if "S" in g.modes:
            return g.execute("wfi", mode="U")
        wait = g.execute("wfi")
        return Snippet(["    li      t0, 1 << 21", "    csrs    mstatus, t0", *g.enter(lower), *wait.lines, *g.enter("M"), "    li      t0, 1 << 21", "    csrc    mstatus, t0"])

    return None


@generator(r"ISA/(?:Machine|S)/memory_management_fence/sfence\.vma")
def memory_management_fence(g, target):
    point, name = target.point, target.bin

    if point == "mode":
        return g.execute("sfence.vma", mode=name)
    if point == "scope":
        index = ["all", "address", "address_space", "address_in_address_space"].index(name)
        return g.execute("sfence.vma", {"rs1": 10 if index & 1 else 0, "rs2": 11 if index & 2 else 0})
    if point == "exception":
        return g.execute("sfence.vma", mode="U" if name == "illegal_instruction" else "M")
    return None


@generator(r"ISA/Machine/exceptions")
def exceptions(g, target):
    mode, name = target.point, target.bin
    if mode not in g.modes:
        return None

    if name == "illegal_instruction":
        # A write of a read only CSR
        return g.execute("csrrw", {"csr": operand_value(ISA["csrrw"].operands["csr"], "machine_ro")}, mode=mode)
    if name == "breakpoint":
        return g.execute("ebreak", mode=mode)
    if name == "ecall":
        return g.execute("ecall", mode=mode)

    access, _, cause = name.partition("_")
    if access in ("load", "store") and cause in ("address_misaligned", "access_fault", "page_fault"):
        return g.execute("lw" if access == "load" else "sw", mode=mode, address={"address_misaligned": 1, "access_fault": "fault", "page_fault": "page"}[cause])

    raise NoSnippet(f"no snippet for the exception {name}")
