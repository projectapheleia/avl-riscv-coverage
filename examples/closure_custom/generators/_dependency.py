"""
Generator of the dependency covergroup of the custom_package example

The coverage is of two instructions, one after the other, so the snippet is written as it is :
Generator.execute places the instructions which set an instruction up before it, which would
come between the two.
"""

from avl_riscv_coverage import X_REGS, Snippet, generator


@generator(r"dependency")
def dependency(g, target):
    if target.point == "register":
        register, source = target.bin, "rs1"
    elif target.point == "source":
        register, source = "t3", target.bin
    else:
        return None

    if register not in X_REGS:
        return None

    # Written, then read by the next instruction as the source. The other register is not the one written
    other = "a0" if register != "a0" else "a1"
    read = f"{register}, {other}" if source == "rs1" else f"{other}, {register}"
    return Snippet([
        "    .option push",
        "    .option norvc",
        f"    addi    {register}, zero, 1",
        f"    add     {other}, {read}",
        "    .option pop",
    ])
