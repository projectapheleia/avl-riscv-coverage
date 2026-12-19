"""
"Zvkg", "Zvkned", "Zvknha", "Zvknhb", "Zvksed" and "Zvksh" Extensions for Vector Cryptography
=============================================================================================

The vector cryptography instructions : GHASH, AES, SHA-2, SM4 and SM3. Each works on element groups
- 4 elements of SEW (8 for SM3) taken together - and only where vl, vstart and the register group
fit whole groups. These are what is covered, with the round numbers of the key schedules; the
values of a cipher are not ISA coverage.

Specification
-------------

- *RISC-V Cryptography Extensions Volume II: Vector Instructions* : *Element Groups*, *Instruction
  Constraints*, *Zvkg*, *Zvkned*, *Zvknh[ab]*, *Zvksed*, *Zvksh*, and the pages of each instruction

Requires
--------

- Each extension for its covergroups
- The commit log (spike -l --log-commits) for vl and vstart

Coverage
--------

``ISA/Zvkg/ghash/<mnemonic>``, ``ISA/Zvkned/aes/<mnemonic>``, ``ISA/Zvknha/sha2/<mnemonic>``, ``ISA/Zvknhb/sha2/<mnemonic>``, ``ISA/Zvksed/sm4/<mnemonic>``, ``ISA/Zvksh/sm3/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Section: *Zvkg*, *Zvkned*, *Zvknh[ab]*, *Zvksed*, *Zvksh*
:Instructions: ghash (Zvkg) : vghsh.vv vgmul.vv; aes (Zvkned) : vaesef vaesem vaesdf vaesdm, .vv .vs,
 vaesz.vs vaeskf1.vi vaeskf2.vi; sha2 (Zvknha, Zvknhb) : vsha2ch.vv vsha2cl.vv vsha2ms.vv; sm4
 (Zvksed) : vsm4k.vi vsm4r.vv vsm4r.vs; sm3 (Zvksh) : vsm3c.vi vsm3me.vv

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - sew
     - All
     - 32, other; for sha2 with Zvknhb 32, 64, other
     - The width of an element. Only 32 is legal, and 64 for SHA-512 (Zvknhb)
   * - fit
     - All
     - exact, several, too_small
     - The register group (LMUL times VLEN) against the element group (EGW, 4 or 8 elements) :
       exactly one, room for several, or too small - which is reserved, and illegal
   * - groups
     - All
     - zero, one, several
     - The element groups vl holds
   * - vl_groups
     - All
     - whole, partial
     - vl is a multiple of the element group, or not - which is reserved, and illegal
   * - vstart
     - All
     - zero, whole, partial
     - Where the instruction starts : at the first element, at an element group, or within one
       - which is reserved, and illegal. An implementation may also refuse any vstart but zero,
       as the vector extension lets it for an arithmetic instruction : spike does
   * - tail
     - All
     - undisturbed, agnostic
     - The tail policy of vtype
   * - round
     - vaeskf1.vi vaeskf2.vi; vsm4k.vi; vsm3c.vi
     - in_range, out_of_range; 0 ... 7; zero, middle, last
     - The round number of a key schedule. AES takes the low 4 bits of the immediate : out of
       range - 0 or above 10 (vaeskf1), below 2 or above 14 (vaeskf2) - it has bit 3 inverted.
       SM4 uses the low 3 bits, each a round of 4 keys; SM3 rounds 0 to 31
   * - ignored_bit
     - vaeskf1.vi vaeskf2.vi
     - clear, set
     - Bit 4 of the immediate, which AES ignores : an immediate with it set gives the round of
       its low 4 bits
   * - exception
     - All
     - none, illegal_instruction
     - Illegal with a SEW, register group, vl or vstart which does not fit
"""

from avl_riscv_coverage import COVERPACKAGES, EXTENSIONS, ISA, VectorCoverPackage, extension_name, vector_type

SECTIONS = {
    "ghash": ("vghsh", "vgmul"),
    "aes": ("vaesef", "vaesem", "vaesdf", "vaesdm", "vaesz", "vaeskf1", "vaeskf2"),
    "sha2": ("vsha2ch", "vsha2cl", "vsha2ms"),
    "sm4": ("vsm4k", "vsm4r"),
    "sm3": ("vsm3c", "vsm3me"),
}

EXTENSION_NAMES = ("Zvkg", "Zvkned", "Zvknha", "Zvknhb", "Zvksed", "Zvksh", "Zvkn", "Zvks")


def section(mnemonic : str) -> str | None:
    op = mnemonic.split(".")[0]
    return next((s for s, ops in SECTIONS.items() if op in ops), None)


class Cryptography(VectorCoverPackage):

    def __init__(self, name : str) -> None:
        super().__init__(name, [k for k, v in ISA.items() if section(k) == name and extension_name(v.extension) in EXTENSION_NAMES])

    def build(self, mnemonic, enc, cg):
        egs = 8 if self.name == "sm3" else 4
        widths = [32, 64] if self.name == "sha2" and "ZVKNHB" in EXTENSIONS else [32]

        def configured(fn):
            def sampled(t):
                vt = vector_type(t)
                return None if vt is None or vt.vill else fn(t, vt)
            return sampled

        def fit(t, vt):
            group = vt.vlmax * vt.sew           # LMUL times VLEN
            needed = egs * vt.sew
            return "too_small" if group < needed else "exact" if group == needed else "several"

        self.point(cg, "sew", [str(w) for w in widths] + ["other"], configured(lambda t, vt: str(vt.sew) if vt.sew in widths else "other"))
        self.point(cg, "fit", ["exact", "several", "too_small"], configured(fit))
        self.point(cg, "groups", ["zero", "one", "several"], configured(lambda t, vt: "zero" if vt.vl == 0 else "one" if vt.vl <= egs else "several"))
        self.point(cg, "vl_groups", ["whole", "partial"], configured(lambda t, vt: "whole" if vt.vl % egs == 0 else "partial"))
        self.point(cg, "vstart", ["zero", "whole", "partial"], configured(lambda t, vt: "zero" if vt.vstart == 0 else "whole" if vt.vstart % egs == 0 else "partial"))
        self.point(cg, "tail", ["undisturbed", "agnostic"], configured(lambda t, vt: "agnostic" if vt.tail_agnostic else "undisturbed"))

        op = mnemonic.split(".")[0]
        if op in ("vaeskf1", "vaeskf2"):
            # The round is the low four bits of the immediate : bit 4 is ignored
            low, high = (1, 10) if op == "vaeskf1" else (2, 14)
            self.point(cg, "round", ["in_range", "out_of_range"], lambda t: "in_range" if low <= t.instr.operands["zimm5"] & 15 <= high else "out_of_range")
            self.point(cg, "ignored_bit", ["clear", "set"], lambda t: "set" if t.instr.operands["zimm5"] & 16 else "clear")
        elif op == "vsm4k":
            self.point(cg, "round", [str(r) for r in range(8)], lambda t: str(t.instr.operands["zimm5"] & 7))
        elif op == "vsm3c":
            self.point(cg, "round", ["zero", "middle", "last"], lambda t: "zero" if t.instr.operands["zimm5"] == 0 else "last" if t.instr.operands["zimm5"] == 31 else "middle")
        self.exception(cg, ["illegal_instruction"])


for name in SECTIONS:
    COVERPACKAGES.append(Cryptography(name))
