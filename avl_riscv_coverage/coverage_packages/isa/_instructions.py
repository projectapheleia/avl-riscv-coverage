"""
Instructions
============

Every instruction of each extension has been executed, and has been executed in every privilege
mode it can be.

Specification
-------------

- Unprivileged ISA : the instruction listings of every extension of the processor
- Privileged ISA, *Privilege Levels* : an instruction which is not privileged can be executed in
  any mode

Requires
--------

- Any ISA. The extensions are those of the elf file and ``--extensions``
- any_mode needs only the instruction log (spike -l). The modes need the commit log (spike -l
  --log-commits)

Coverage
--------

``ISA/<extension>/instructions``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which instructions of the extension have been executed. The first thing to close : an
instruction which is never executed has no other coverage either.

:Section: The instruction listing of the extension
:Instructions: Every instruction of the extension

.. list-table::
   :header-rows: 1
   :widths: 16 18 28 38

   * - Coverpoint
     - Applies to
     - Bins
     - Purpose
   * - any_mode
     - All
     - A bin for each instruction of the extension, named by its mnemonic
     - The instruction has been executed, in whatever privilege mode. It is hit whether the
       instruction completes or traps
   * - machine_mode, supervisor_mode, user_mode
     - Processors with more than one mode
     - A bin for each instruction which can complete in the mode
     - The instruction has been executed in the mode. An instruction which can only complete in
       a more privileged mode has no bin : mret in supervisor and user mode, the supervisor
       instructions (sret, sfence.vma ...) in user mode. That they trap there is covered by the
       trap_return and exception coverage

The modes are named in full, as M is also an extension. They are covered only for a processor
with more than one mode : with machine mode alone everything is executed in it, and a coverpoint
for the mode would repeat any_mode.

Supervisor mode is a mode of the processor with ``--extensions S``, and user mode with
``--extensions U`` or ``S``.
"""

import avl
from avl_riscv_coverage import COVERPACKAGES, ISA, CoverPackage, Trace, describe, extension_name, extension_order, modes

# Instructions which raise an illegal-instruction exception below the mode
MACHINE_ONLY = ("mret", "mnret", "dret")
SUPERVISOR_EXTENSIONS = ("S", "H", "SVINVAL", "SVINVAL_H")


# Named in full : M is also an extension
MODE_NAMES = {None: "any_mode", "M": "machine_mode", "S": "supervisor_mode", "U": "user_mode"}


class Instructions(CoverPackage):

    def __init__(self) -> None:
        super().__init__("Instructions")

        self.index = None

        describe("ISA", "The instruction set architecture, one instruction at a time. A level for each extension of the processor, each with the instructions "
                        "executed, their operands, and a level for each section of the specification which says what the instructions do.")

        # Instructions of each extension, extensions in the order of the hierarchy
        extensions = {}
        for k, v in sorted(ISA.items(), key=lambda kv: extension_order(extension_name(kv[1].extension))):
            extensions.setdefault(extension_name(v.extension), []).append(k)

        # A processor with machine mode alone executes everything in it : a coverpoint for the mode would repeat any_mode
        each = modes() if len(modes()) > 1 else []

        # (mode, mnemonic) -> (bin, bin value). The mode None is any mode
        self.bins = {}
        for extension, mnemonics in extensions.items():
            cg = avl.Covergroup(f"ISA/{extension}/instructions", None)
            describe(f"ISA/{extension}", f"The {extension} extension : its instructions and their operands. What the instructions do is not covered yet.", default=True)
            for mode in [None] + each:
                available = [k for k in mnemonics if mode is None or self.available(k, ISA[k].extension, mode)]
                if not available:
                    continue
                cp = cg.add_coverpoint(MODE_NAMES[mode], lambda: self.index)
                for index, k in enumerate(available):
                    cp.add_bin(k, index)
                    self.bins[(mode, k)] = (cp.get_child(k), index)

    @staticmethod
    def available(mnemonic : str, extension : str, mode : str) -> bool:
        """
        Can an instruction complete in a mode

        :param mnemonic: Instruction
        :param extension: Extension of the instruction
        :param mode: Privilege mode
        :return: True if it can
        """
        if mode == "M":
            return True
        if mnemonic in MACHINE_ONLY:
            return False
        return mode == "S" or extension not in SUPERVISOR_EXTENSIONS

    def sample(self, trace : Trace) -> None:
        # In any mode, and in the mode when it is known. Only the bin of the instruction can be hit, so
        # it alone is sampled : sampling the coverpoint would check the bin of every instruction
        for mode in (None,) if trace.mode is None else (None, trace.mode):
            b, self.index = self.bins.get((mode, trace.instr.encoding.mnemonic), (None, None))
            if b is not None:
                b.sample(self.index)


COVERPACKAGES.append(Instructions())
