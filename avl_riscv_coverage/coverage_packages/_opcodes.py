import avl
from avl_riscv_coverage._coverage import COVERPACKAGES, CoverPackage
from avl_riscv_coverage._isa import ISA
from avl_riscv_coverage._trace import Trace


class Opcodes(CoverPackage):
    """
    Every instruction of the ISA has been executed.

    The covergroup has a coverpoint for each extension, with a bin for each of its instructions.
    """

    def __init__(self) -> None:
        super().__init__("Opcodes")

        self.index = None
        self.cg = avl.Covergroup("opcodes", None)

        # Coverpoint, and bin value, of each mnemonic
        self.cps = {}
        coverpoints = {}
        for k, v in ISA.items():
            if v.extension not in coverpoints:
                coverpoints[v.extension] = (self.cg.add_coverpoint(v.extension, lambda: self.index), [])
            cp, bins = coverpoints[v.extension]
            self.cps[k] = (cp, len(bins))
            cp.add_bin(k, len(bins))
            bins.append(k)

    def sample(self, trace : Trace) -> None:
        # Only the coverpoint of the instruction's extension can be hit
        cp, self.index = self.cps.get(trace.instr.encoding.mnemonic, (None, None))
        if cp is not None:
            cp.sample()

COVERPACKAGES.append(Opcodes())
