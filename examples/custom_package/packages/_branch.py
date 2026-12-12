import avl
from avl_riscv_coverage import COVERPACKAGES, ISA, CoverPackage, Trace

# The offset operand of the conditional branches
OFFSETS = ("bimm12", "c_bimm9")


class Branch(CoverPackage):
    """
    Every conditional branch has been taken and not taken, in both directions.

    Whether a branch was taken is not part of the instruction : it is found from the
    instruction executed after it.
    """

    def __init__(self) -> None:
        super().__init__("Branch")

        # The conditional branches of this ISA (beq ... and, with Zca, c.beqz / c.bnez)
        self.mnemonics = [k for k, v in ISA.items() if any(o in v.operands for o in OFFSETS)]

        self.mnemonic = None
        self.taken = None
        self.backwards = None

        self.cg = avl.Covergroup("branch", None)

        cp_mnemonic = self.cg.add_coverpoint("mnemonic", lambda: self.mnemonic)
        for i, m in enumerate(self.mnemonics):
            cp_mnemonic.add_bin(m, i)

        cp_taken = self.cg.add_coverpoint("taken", lambda: self.taken)
        cp_taken.add_bin("taken", True)
        cp_taken.add_bin("not taken", False)

        cp_direction = self.cg.add_coverpoint("direction", lambda: self.backwards)
        cp_direction.add_bin("forwards", False)
        cp_direction.add_bin("backwards", True)

        self.cg.add_covercross("mnemonicXtakenXdirection", cp_mnemonic, cp_taken, cp_direction)

    def sample(self, trace : Trace) -> None:
        instr = trace.instr

        # Without a next instruction (end of trace) the outcome is unknown
        if instr.encoding.mnemonic not in self.mnemonics or trace.next is None:
            return

        offset = next(v for k, v in instr.operands.items() if k in OFFSETS)

        self.mnemonic = self.mnemonics.index(instr.encoding.mnemonic)
        self.taken = trace.next.instr.pc != instr.pc + instr.size
        self.backwards = offset < 0
        self.cg.sample()

COVERPACKAGES.append(Branch())
