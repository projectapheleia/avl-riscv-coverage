"""
Generator of the branch covergroup of the custom_package example

A generator is given the bin to hit, and returns the snippet which hits it. Generator.execute writes
the snippet for one instruction : it loads the registers, and puts the instruction a taken branch
goes to where its offset says it is.
"""

from avl_riscv_coverage import ISA, generator

# The offset operand of the conditional branches
OFFSETS = ("bimm12", "c_bimm9")


@generator(r"branch")
def branch(g, target):
    # The bins which need the most : a branch, its outcome and its direction (beq, not taken, backwards)
    if target.point != "mnemonicXtakenXdirection":
        return None

    mnemonic, taken, direction = target.bin.split(", ")
    offset = next(o for o in ISA[mnemonic].operands if o in OFFSETS)

    # This coverage knows a branch was taken by where the next instruction is, so not to the instruction
    # after it. Whatever the offset, execute places the instruction which follows where the branch goes
    return g.execute(mnemonic, {offset: -16 if direction == "backwards" else 16}, taken=taken == "taken")


@generator(r"branch")
def branch_points(g, target):
    # The other coverpoints are each one side of the cross : any branch does
    if target.point == "mnemonic":
        return g.execute(target.bin)
    if target.point == "taken":
        return g.execute("beq", taken=target.bin == "taken")
    if target.point == "direction":
        return g.execute("beq", {"bimm12": -16} if target.bin == "backwards" else {})
    return None
