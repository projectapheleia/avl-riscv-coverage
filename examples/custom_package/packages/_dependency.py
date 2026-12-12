import avl
from avl_riscv_coverage import COVERPACKAGES, X_REGS, CoverPackage, Instruction, Trace


def written(instr : Instruction) -> int | None:
    """
    Integer register an instruction writes

    :param instr: Instruction
    :return: Register number, None if it does not write one
    """
    for name, operand in instr.encoding.operands.items():
        # rd, rd_n0, rd_p, rd_rs1_p ...
        if operand.kind == "x" and name.startswith("rd"):
            return instr.operands[name]
    return None


def read(instr : Instruction) -> dict[str, int]:
    """
    Integer registers an instruction reads

    :param instr: Instruction
    :return: Register numbers, indexed by source (rs1 / rs2)
    """
    sources = {}
    for name, operand in instr.encoding.operands.items():
        if operand.kind != "x":
            continue
        # rs1, rs1_p, rs1_n0, c_rs1_n0, rd_rs1_p ...
        if "rs1" in name:
            sources["rs1"] = instr.operands[name]
        elif "rs2" in name:
            sources["rs2"] = instr.operands[name]
    return sources


class Dependency(CoverPackage):
    """
    An instruction reads the register written by the instruction executed before it - the
    case a pipeline has to forward, or stall, for.

    Covered for each register, and for each source operand.
    """

    def __init__(self) -> None:
        super().__init__("Dependency")

        self.register = None
        self.source = None

        self.cg = avl.Covergroup("dependency", None)

        cp_register = self.cg.add_coverpoint("register", lambda: self.register)
        for i, name in enumerate(X_REGS):
            # zero is never a dependency
            if i != 0:
                cp_register.add_bin(name, i)

        cp_source = self.cg.add_coverpoint("source", lambda: self.source)
        cp_source.add_bin("rs1", 1)
        cp_source.add_bin("rs2", 2)

    def sample(self, trace : Trace) -> None:
        if trace.prev is None:
            return

        register = written(trace.prev.instr)
        if register is None or register == 0:
            return

        for source, value in read(trace.instr).items():
            if value == register:
                self.register = register
                self.source = 1 if source == "rs1" else 2
                self.cg.sample()

COVERPACKAGES.append(Dependency())
