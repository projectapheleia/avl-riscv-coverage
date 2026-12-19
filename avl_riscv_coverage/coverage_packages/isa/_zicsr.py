"""
"Zicsr" Extension for Control and Status Register (CSR) Instructions
====================================================================

The rules of the CSR instructions themselves : when a CSR is read and written, and which
accesses are legal from which mode. Which CSRs exist, and their fields, belong to the privileged
architecture and are not covered here.

Specification
-------------

- Unprivileged ISA, *"Zicsr" Extension for Control and Status Register (CSR) Instructions* :
  *CSR Instructions*
- Privileged ISA, *Control and Status Registers (CSRs)* : *CSR Address Mapping Conventions*

Requires
--------

- Zicsr
- The commit log (spike -l --log-commits) for mask, mode, legality and exception. access and
  privilege need only the instruction log

Coverage
--------

``ISA/Zicsr/csr_instructions/<mnemonic>``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A CSR instruction, whatever the CSR : whether it reads and writes, the privilege level of the
CSR against the mode it is accessed from, and whether the access is legal.

:Section: *CSR Instructions*; *CSR Address Mapping Conventions*
:Instructions: csrrw csrrs csrrc csrrwi csrrsi csrrci

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - access
     - All
     - write, read_write (csrrw csrrwi); read, read_write (the others)
     - Each row of the table of conditions determining whether a CSR instruction reads or writes
       the CSR. csrrw / csrrwi do not read the CSR when rd is x0. csrrs / csrrc do not write it
       when rs1 is x0, nor csrrsi / csrrci when the immediate is 0 - so cause none of the side
       effects of a write, and are legal on a read-only CSR
   * - mask
     - csrrs csrrc
     - zero, one, other, max_minus_one, max
     - The bit mask held in rs1
   * - privilege
     - All
     - user, supervisor, hypervisor, machine
     - The lowest privilege level which can access the CSR : bits 9:8 of its address
   * - mode
     - All
     - M, S, U
     - The privilege mode the instruction was executed in
   * - privilegeXmode
     - All
     - Cross of privilege and mode
     - Each level of CSR accessed from each mode : those the mode can access, and those it
       cannot
   * - legality
     - All
     - permitted, higher_privilege, write_read_only
     - By the address mapping conventions the access is permitted, is to a CSR of a higher
       privilege level than the mode, or is a write to a read-only CSR (bits 11:10 of the
       address are 11). With H, supervisor mode is the hypervisor (HS) and has the level of the
       hypervisor CSRs; VS has that of supervisor mode
   * - exception
     - All
     - none, illegal_instruction
     - An access which is not permitted, or to a CSR which does not exist, raises an illegal
       instruction exception
"""

from avl_riscv_coverage import COVERPACKAGES, EXTENSIONS, InstructionCoverPackage, modes, xlen

XLEN = xlen()

LEVELS = ["user", "supervisor", "hypervisor", "machine"]
MODE_LEVEL = {"U": 0, "S": 1, "M": 3}


def level(t) -> int:
    """The privilege of the mode of an instruction, as bits 9:8 of a CSR address. With the hypervisor
    extension supervisor mode is the hypervisor (HS), and has the hypervisor CSRs, unless virtualisation is on"""
    return 2 if t.mode == "S" and not t.virtual and "H" in EXTENSIONS else MODE_LEVEL[t.mode]


def writes(t) -> bool:
    """Does a CSR instruction write the CSR"""
    o = t.instr.operands
    if t.instr.encoding.mnemonic.startswith("csrrw"):
        return True
    return o.get("rs1", o.get("zimm5", 0)) != 0


class Zicsr(InstructionCoverPackage):

    def __init__(self) -> None:
        super().__init__("csr_instructions", ["csrrw", "csrrs", "csrrc", "csrrwi", "csrrsi", "csrrci"])

    def build(self, mnemonic, enc, cg):
        if mnemonic.startswith("csrrw"):
            self.point(cg, "access", ["write", "read_write"], lambda t: "write" if t.instr.operands["rd"] == 0 else "read_write")
        else:
            self.point(cg, "access", ["read", "read_write"], lambda t: "read_write" if writes(t) else "read")

        if mnemonic in ("csrrs", "csrrc"):
            self.value(cg, "mask", XLEN, lambda t: t.src.get("rs1", None), signed=False)

        def legality(t):
            csr = t.instr.operands["csr"]
            if t.mode is None:
                return None
            if level(t) < (csr >> 8) & 3:
                return "higher_privilege"
            return "write_read_only" if writes(t) and (csr >> 10) & 3 == 3 else "permitted"

        cp_privilege = self.point(cg, "privilege", LEVELS, lambda t: LEVELS[(t.instr.operands["csr"] >> 8) & 3])
        cp_mode = self.point(cg, "mode", modes(), lambda t: t.mode)
        cg.add_covercross("privilegeXmode", cp_privilege, cp_mode)
        self.point(cg, "legality", ["permitted", "higher_privilege", "write_read_only"], legality)
        self.exception(cg, ["illegal_instruction"])


COVERPACKAGES.append(Zicsr())
