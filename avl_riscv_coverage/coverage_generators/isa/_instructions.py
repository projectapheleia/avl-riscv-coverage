"""
Generators of ``ISA/<extension>/instructions`` : an instruction executed, in a mode
"""

from avl_riscv_coverage import ISA, generator

MODES = {"any_mode": "M", "machine_mode": "M", "supervisor_mode": "S", "user_mode": "U"}


@generator(r"ISA/[^/]+/instructions")
def instructions(g, target):
    if target.point in MODES and target.bin in ISA:
        return g.execute(target.bin, mode=MODES[target.point])
    return None
