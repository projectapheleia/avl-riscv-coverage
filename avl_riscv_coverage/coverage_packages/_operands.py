import avl
from avl_riscv_coverage._coverage import COVERPACKAGES, CoverPackage, add_operand_bins
from avl_riscv_coverage._isa import ISA
from avl_riscv_coverage._trace import Trace


class Operands(CoverPackage):
    """
    Every operand of every instruction has taken each of its values.

    There is a covergroup for each instruction (operands.<mnemonic>) with a coverpoint for
    each operand. The bins are those of :any:`add_operand_bins`.
    """

    def __init__(self) -> None:
        super().__init__("Operands")

        self.operands = {}
        self.cgs = {}

        for k, v in ISA.items():
            operands = [o for o in v.operands.values() if not o.reserved]
            if len(operands) == 0:
                continue

            self.cgs[k] = avl.Covergroup(f"operands.{k}", None)
            for o in operands:
                cp = self.cgs[k].add_coverpoint(o.name, lambda name=o.name: self.operands[name])
                add_operand_bins(cp, o)

    def sample(self, trace : Trace) -> None:
        cg = self.cgs.get(trace.instr.encoding.mnemonic, None)
        if cg is not None:
            self.operands = trace.instr.operands
            cg.sample()

COVERPACKAGES.append(Operands())
