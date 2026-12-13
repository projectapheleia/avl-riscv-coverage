"""
Generators of ``ISA/<extension>/operands/<mnemonic>`` : an instruction executed with an operand in a bin
"""

from avl_riscv_coverage import ISA, generator, operand_value


@generator(r"ISA/[^/]+/operands/(?P<mnemonic>.+)")
def operands(g, target, mnemonic):
    if mnemonic not in ISA or target.point not in ISA[mnemonic].operands:
        return None
    return g.execute(mnemonic, {target.point: operand_value(ISA[mnemonic].operands[target.point], target.bin)})
