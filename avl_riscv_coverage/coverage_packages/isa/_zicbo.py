"""
"CMO" Extensions for Base Cache Management Operation ISA
========================================================

The cache block instructions : where in the block the address they are given lies, the modes
they were executed in, and the enables which let a less privileged mode use them or make them
illegal.

Specification
-------------

- Unprivileged ISA, *"CMO" Extensions for Base Cache Management Operation ISA* : *Cache-Block
  Management Instructions*, *Cache-Block Zero Instructions*, *Control and Status Register
  State*, *Traps*, *Effective Address Calculation*, and the pages of cbo.clean, cbo.flush,
  cbo.inval and cbo.zero

Requires
--------

- Zicbom for cbo.clean, cbo.flush and cbo.inval, Zicboz for cbo.zero
- The commit log (spike -l --log-commits)
- The size of a cache block, which an elf file does not record : 64 bytes, or as the environment
  variable ``AVL_RISCV_CACHE_BLOCK_SIZE`` gives

Coverage
--------

``ISA/Zicbom/cache_block_management/<mnemonic>``, ``ISA/Zicboz/cache_block_zero/cbo.zero``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

An operation on the whole of the cache block which holds an address : write it back, write it
back and forget it, forget it, or fill it with zeros.

:Section: *Cache-Block Management Instructions*, *Cache-Block Zero Instructions*
:Instructions: Zicbom : cbo.clean cbo.flush cbo.inval; Zicboz : cbo.zero

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - offset
     - All
     - first_byte, middle, last_byte
     - *Effective Address Calculation* : the address in rs1 is of any byte of the block, not of
       its start. The whole block is operated on wherever in it the address is
   * - mode
     - Processors with more than one mode
     - M, and S and U
     - The mode the instruction was executed in
   * - enable
     - cbo.clean cbo.flush cbo.zero, with more than one mode
     - enabled, disabled_by_menvcfg; and disabled_by_henvcfg with H, disabled_by_senvcfg with S
     - *Control and Status Register State* : below machine mode the instruction needs its
       enable in menvcfg (CBCFE for clean and flush, CBZE for zero), a guest also that in
       henvcfg, and user mode also that in senvcfg. If menvcfg disables the instruction,
       execution below machine mode raises an illegal instruction exception. Otherwise, a
       guest raises a virtual instruction exception if henvcfg disables it, or if senvcfg
       disables it in VU mode. Machine mode is always enabled
   * - enable
     - cbo.inval, with more than one mode
     - invalidate, flush, disabled_by_menvcfg; and flush_by_henvcfg, disabled_by_henvcfg with
       H, flush_by_senvcfg, disabled_by_senvcfg with S
     - The two-bit enable CBIE : 11 the instruction invalidates, 01 it is executed as a flush,
       00 it is illegal. menvcfg decides for supervisor mode, henvcfg as well for a guest, and
       senvcfg as well for user mode
   * - block
     - cbo.zero
     - changed, already_zero
     - The block held something to clear, or was zero already
   * - exception
     - All
     - none, access_fault; and illegal_instruction with more than one mode, page_fault with S,
       virtual_instruction and guest_page_fault with H
     - *Traps* : a fault is always a store fault, whichever access the operation makes. The
       illegal instruction is that of a mode whose enable is clear, and the virtual instruction
       that of a guest whose enable in henvcfg, or for VU in senvcfg, is clear

The bits of menvcfg, henvcfg and senvcfg are covered as fields of those CSRs by the CSR coverage; here
they are covered as what they do to the instructions. A CSR which the trace has not seen
written is taken to be zero, as it is from reset.

Limits
------

- The prefetches of Zicbop are hints encoded as ori with a destination of x0 : they are
  instructions of the base ISA to the reference encodings, and are not covered here
- What an operation does to a cache is not in the trace. Only cbo.zero changes what a program
  can see
"""

import os

from avl_riscv_coverage import COVERPACKAGES, EXTENSIONS, ISA, InstructionCoverPackage, describe, modes

MODES = modes()

# menvcfg / senvcfg / henvcfg
CBIE, CBCFE, CBZE = 4, 6, 7

MANAGEMENT = ["cbo.clean", "cbo.flush", "cbo.inval"]


def block_size() -> int:
    """
    The size of a cache block in bytes : 64, or as the environment variable
    AVL_RISCV_CACHE_BLOCK_SIZE gives. It is not something an elf file records.
    """
    return max(1, int(os.environ.get("AVL_RISCV_CACHE_BLOCK_SIZE", 64)))


def enable(t, mnemonic):
    """What the enables of the mode an instruction was executed in make of it. None if the mode is not known, or is machine mode"""
    if t.mode not in ("S", "U"):
        return None

    # The enable of each level which is above the mode : a guest is also below its hypervisor
    levels = [("menvcfg", t.state.get("menvcfg", 0))]
    if t.virtual:
        levels.append(("henvcfg", t.state.get("henvcfg", 0)))
    if t.mode == "U" and "S" in MODES:
        levels.append(("senvcfg", t.state.get("senvcfg", 0)))

    if mnemonic != "cbo.inval":
        bit = CBZE if mnemonic == "cbo.zero" else CBCFE
        return next((f"disabled_by_{name}" for name, value in levels if not value >> bit & 1), "enabled")

    result = "invalidate"
    for name, value in levels:
        field = value >> CBIE & 3
        if field == 0:
            return f"disabled_by_{name}"
        if field == 1 and result == "invalidate":
            result = "flush" if name == "menvcfg" else f"flush_by_{name}"
    return result


class CacheBlock(InstructionCoverPackage):

    def __init__(self, name, mnemonics) -> None:
        super().__init__(name, mnemonics)

    def build(self, mnemonic, enc, cg):
        size = block_size()

        def offset(t):
            if "rs1" not in t.src:
                return None
            o = t.src["rs1"] % size
            return "first_byte" if o == 0 else "last_byte" if o == size - 1 else "middle"

        self.point(cg, "offset", ["first_byte", "middle", "last_byte"], offset)

        if len(MODES) > 1:
            self.point(cg, "mode", MODES, lambda t: t.mode)
            below = (["henvcfg"] if "H" in EXTENSIONS else []) + (["senvcfg"] if "S" in MODES else [])
            if mnemonic == "cbo.inval":
                bins = ["invalidate", "flush", "disabled_by_menvcfg"] + [f"{what}_by_{name}" for name in below for what in ("flush", "disabled")]
            else:
                bins = ["enabled", "disabled_by_menvcfg"] + [f"disabled_by_{name}" for name in below]
            self.point(cg, "enable", bins, lambda t: enable(t, mnemonic))

        if mnemonic == "cbo.zero":
            self.point(cg, "block", ["changed", "already_zero"], lambda t: None if not t.committed or t.stored is None else "changed" if t.stored else "already_zero")

        self.exception(cg, ["access_fault"] + (["illegal_instruction"] if len(MODES) > 1 else []) + (["page_fault"] if "S" in MODES else []) +
                       (["virtual_instruction", "guest_page_fault"] if "H" in EXTENSIONS else []))


if any(m in ISA for m in MANAGEMENT):
    COVERPACKAGES.append(CacheBlock("cache_block_management", MANAGEMENT))
    describe("ISA/Zicbom", "Cache block management : write a block of the cache back to memory, forget it, or both. The instructions executed, their operands, and what each does.")

if "cbo.zero" in ISA:
    COVERPACKAGES.append(CacheBlock("cache_block_zero", ["cbo.zero"]))
    describe("ISA/Zicboz", "Cache block zero : fill a block of memory the size of a cache block with zeros. The instruction executed, its operand, and what it does.")
