"""
Report on a program and its execution, using avl_riscv_coverage as a library.

The three steps are those of the avl-riscv-coverage command:

1. extract_isa      Every instruction encoding of the reference (ISA)
2. parse_elf        The extensions of the elf (EXTENSIONS), which ISA is reduced to, and the
                    instructions of the program (INSTRUCTIONS), linked in program order
3. parse_spike_log  The instructions executed (TRACE), linked in execution order
"""

import argparse
import os
from collections import Counter

import avl_riscv_coverage
from avl_riscv_coverage import EXTENSIONS, INSTRUCTIONS, ISA, TRACE, extract_isa, parse_elf, parse_spike_log


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--elf", required=True, help="Elf file for testcase")
    parser.add_argument("--trace", required=True, help="Trace file (spike -l)")
    parser.add_argument("--extensions", nargs="*", default=[], help="Extensions to add to those of the elf file")
    args = parser.parse_args()

    extract_isa(os.path.join(os.path.dirname(avl_riscv_coverage.__file__), "instr_dict.json"))
    parse_elf(args.elf, args.extensions)
    stats = parse_spike_log(args.trace)

    print(f"Base       : {EXTENSIONS['base']}")
    print(f"Extensions : {' '.join(k for k in EXTENSIONS if k != 'base')}")
    print(f"Program    : {len(INSTRUCTIONS)} instructions")
    print(f"Executed   : {stats['traced']} instructions on {len(TRACE)} cores")

    # Walk the trace of each core, in execution order
    executed = Counter()
    for first in TRACE.values():
        trace = first
        while trace is not None:
            executed[trace.instr.pc] += 1
            trace = trace.next

    # Code which was never executed, as runs of consecutive instructions
    print("\nNever executed")
    dead = [i for pc, i in sorted(INSTRUCTIONS.items()) if pc not in executed]
    start = None
    for instr in dead:
        if start is None:
            start = instr
        # The run ends where the next instruction of the program was executed, or is missing
        if instr.next is None or instr.next.pc in executed:
            count = sum(1 for i in dead if start.pc <= i.pc <= instr.pc)
            print(f"  {start.pc:#x} - {instr.pc:#x} : {count} instructions")
            start = None
    print(f"  {len(dead)} of {len(INSTRUCTIONS)} instructions ({100 * len(dead) / max(len(INSTRUCTIONS), 1):.1f}%)")

    # The instructions executed most
    print("\nMost executed instructions")
    mnemonics = Counter()
    for pc, count in executed.items():
        mnemonics[INSTRUCTIONS[pc].encoding.mnemonic] += count
    for mnemonic, count in mnemonics.most_common(10):
        print(f"  {mnemonic or 'not decoded':<12} {count}")

    # How much of each extension appears in the program, and was executed
    print("\nInstructions of each extension : executed / in the program / in the ISA")
    compiled = {i.encoding.mnemonic for i in INSTRUCTIONS.values()}
    ran = {INSTRUCTIONS[pc].encoding.mnemonic for pc in executed}
    extensions = sorted({e.extension for e in ISA.values()})
    for extension in extensions:
        isa = {k for k, e in ISA.items() if e.extension == extension}
        print(f"  {extension:<12} {len(isa & ran):>4} / {len(isa & compiled):>4} / {len(isa):>4}")


if __name__ == "__main__":
    main()
