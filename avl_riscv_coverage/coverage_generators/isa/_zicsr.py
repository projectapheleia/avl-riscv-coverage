"""
Generators of the Zicsr coverage : ``ISA/Zicsr/csr_instructions/<mnemonic>``

A CSR instruction is given a CSR which nothing depends on : mtval in machine mode, fflags below it.
The CSRs themselves are the CSR coverage.
"""

from avl_riscv_coverage import ISA, class_value, generator, operand_value

CSR_INSTRUCTIONS = ["csrrw", "csrrs", "csrrc", "csrrwi", "csrrsi", "csrrci"]


def write(mnemonic):
    """Operands with which a CSR instruction writes the CSR : csrrw always does, the others with a source which is not zero"""
    return {"zimm5": 1} if "zimm5" in ISA[mnemonic].operands and not mnemonic.startswith("csrrw") else {}


def address(mnemonic, level):
    """A CSR of a privilege level, which can be read and written"""
    return operand_value(ISA[mnemonic].operands["csr"], f"{level}_rw")


@generator(r"ISA/[^/]+/csr_instructions/(?P<mnemonic>.+)")
def csr_instructions(g, target, mnemonic):
    if mnemonic not in CSR_INSTRUCTIONS:
        return None

    point, name = target.point, target.bin
    read_only = {"csr": operand_value(ISA[mnemonic].operands["csr"], "machine_ro")} | write(mnemonic)

    if point == "access":
        if name == "write":
            return g.execute(mnemonic, {"rd": 0})
        if name == "read":
            return g.execute(mnemonic, {"zimm5": 0} if "zimm5" in ISA[mnemonic].operands else {"rs1": 0})
        return g.execute(mnemonic, write(mnemonic))

    if point == "mask":
        return g.execute(mnemonic, values={"rs1": class_value(name, g.xlen, signed=False)})
    if point == "privilege":
        return g.execute(mnemonic, {"csr": address(mnemonic, name)})
    if point == "mode":
        return g.execute(mnemonic, mode=name)
    if point == "privilegeXmode":
        level, mode = name.split(", ")
        return g.execute(mnemonic, {"csr": address(mnemonic, level)}, mode=mode)

    if point == "legality":
        if name == "higher_privilege":
            return g.execute(mnemonic, {"csr": address(mnemonic, "machine")}, mode=g.lower_mode())
        return g.execute(mnemonic, read_only if name == "write_read_only" else {})

    if point == "exception":
        return g.execute(mnemonic, read_only if name == "illegal_instruction" else {})

    return None
