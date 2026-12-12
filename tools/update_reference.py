#!/usr/bin/env python3
"""
Regenerate the reference data bundled with avl-riscv-coverage from a checkout of
https://github.com/riscv/riscv-opcodes.

Two files are written into the avl_riscv_coverage package:

``instr_dict.json``
    The riscv-opcodes instruction dictionary. riscv-opcodes expresses a handful of real
    instructions only as pseudo-ops of an instruction owned by another base or extension,
    and so leaves them out of its default output:

    - the RV32 forms of the shifts (``slli``, ``c.srli``, ``rori``, ``bexti`` ...), which
      are pseudo-ops of the RV64 instruction with a narrower shift amount
    - ``zext.h`` (Zbb), a pseudo-op of ``pack`` / ``packw`` (Zbkb)

    Without them an RV32 program cannot decode its shifts and a Zbb-only program cannot
    decode ``zext.h``. They are added here, under the name riscv-opcodes gives them (the
    ``_rv32`` suffix is removed when the dictionary is loaded).

``arg_lut.csv``
    The bit position of every operand field, copied unmodified.

Usage::

    git clone https://github.com/riscv/riscv-opcodes
    python tools/update_reference.py riscv-opcodes
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "avl_riscv_coverage"

# Pseudo-ops which are instructions in their own right (in addition to any *_rv32)
PSEUDO_INSTRUCTIONS = {"zext_h"}


def generate(opcodes: Path, globs: list[str], pseudo: bool) -> dict:
    """
    Run riscv-opcodes and return the instr_dict.json it writes

    :param opcodes: riscv-opcodes checkout
    :param globs: Extension file globs to include
    :param pseudo: Include pseudo-ops
    :return: Instruction dictionary
    """
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [sys.executable, "-m", "riscv_opcodes", "-c"]
        if pseudo:
            cmd.append("-pseudo")
        subprocess.run(cmd + globs, cwd=tmp, env={"PYTHONPATH": str(opcodes / "src")}, check=True, capture_output=True)
        with open(Path(tmp) / "instr_dict.json") as f:
            return json.load(f)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("opcodes", type=Path, help="Path to a riscv-opcodes checkout")
    parser.add_argument("--unratified", action="store_true", help="Include unratified extensions (their encodings may overlap ratified ones)")
    parser.add_argument("--output", type=Path, default=PACKAGE, help=f"Output directory (default: {PACKAGE})")
    args = parser.parse_args()

    opcodes = args.opcodes.resolve()
    globs = ["rv*"] + (["unratified/rv*"] if args.unratified else [])

    instrs = generate(opcodes, globs, pseudo=False)
    pseudo = generate(opcodes, globs, pseudo=True)

    added = []
    for name, entry in pseudo.items():
        if name.endswith("_rv32") or name in PSEUDO_INSTRUCTIONS:
            if name not in instrs:
                added.append(name)
            # The pseudo output also carries the complete extension list of rev8_rv32
            instrs[name] = entry

    args.output.mkdir(parents=True, exist_ok=True)
    with open(args.output / "instr_dict.json", "w") as f:
        json.dump(dict(sorted(instrs.items())), f, indent=2)
        f.write("\n")
    shutil.copyfile(opcodes / "arg_lut.csv", args.output / "arg_lut.csv")

    print(f"{len(instrs)} instructions written to {args.output / 'instr_dict.json'}")
    print(f"Added from pseudo-ops: {', '.join(sorted(added))}")


if __name__ == "__main__":
    main()
