import argparse
import atexit
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

from avl import Coverage

from ._coverage import COVERPACKAGES
from ._elf import EXTENSIONS, INSTRUCTIONS, parse_elf
from ._isa import ISA, extract_isa
from ._spike import parse_spike_log
from ._trace import TRACE

# Path of the current script (__main__.py) and reference json file
script_path = os.path.dirname(os.path.abspath(__file__))
ref_path = os.path.join(script_path, "instr_dict.json")
packages_path = os.path.join(script_path, "coverage_packages")

def _fail_(msg : str) -> None:
    """
    Report an error and exit

    :param msg: Error message
    :type msg: str
    """
    print(f"ERROR : {msg}")
    sys.exit(1)

def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", type=str, default=ref_path, help=f"Pointer to instr_dict.json (generated from https://github.com/riscv/riscv-opcodes) (default: {ref_path})")
    parser.add_argument("--extensions", nargs="*", default=[], help="List of extensions to add to those of the elf file (e.g. the privileged extensions S H, which an elf file does not record)")
    parser.add_argument("--packages", nargs="*", action="extend", default=[], help="List of directories of python packages containing covergroups, in addition to those provided")
    parser.add_argument("--no-default-packages", action="store_true", help="Do not load the coverage packages provided with the tool")
    parser.add_argument("--elf", default=None, help="Elf file for testcase")
    parser.add_argument("--trace", default=None, help="Trace file (spike -l)")
    parser.add_argument("--output", default="output", help="Output directory for report")
    parser.add_argument("--html", action="store_true", help="Generate HTML report")
    parser.add_argument("--verbose", action="store_true", help="Verbose messages")

    args = parser.parse_args()

    def verbose(msg : str, end : str = "\n") -> None:
        if args.verbose:
            print(msg, end=end, flush=True)

    # Parse ISA
    # Creates reference dict for all encodings supported
    verbose(f"Parsing reference json file : {args.ref} ... ", end="")

    if args.ref is None or not os.path.exists(args.ref):
        _fail_(f"must supply a valid instruction reference json file (searched for: {args.ref})")

    try:
        extract_isa(args.ref)
    except Exception as e:
        _fail_(f"failed to parse {args.ref} : {e}")

    verbose(f"{len(ISA)} encodings")

    # Parse the elf file
    # Constructs the dicts of instructions and extensions in the elf, and prunes
    # the encodings of any other base or extension
    verbose(f"Parsing elf file : {args.elf} ... ", end="")

    if args.elf is None or not os.path.exists(args.elf):
        _fail_(f"must supply a valid elf file (searched for {args.elf})")

    try:
        parse_elf(args.elf, args.extensions)
    except Exception as e:
        _fail_(f"failed to parse {args.elf} : {e}")

    unknown = sum(1 for i in INSTRUCTIONS.values() if i.encoding.mnemonic is None)
    verbose(f"{len(INSTRUCTIONS)} instructions ({unknown} not decoded)")
    verbose(f"Base : {EXTENSIONS['base']}")
    verbose(f"Extensions : {' '.join(k for k in EXTENSIONS if k != 'base')}")
    verbose(f"Encodings : {len(ISA)}")

    # Parse Tracefile
    verbose(f"Parsing trace file : {args.trace} ... ", end="")

    if args.trace is None or not os.path.exists(args.trace):
        _fail_(f"must supply a valid trace (searched for: {args.trace})")

    try:
        stats = parse_spike_log(args.trace)
    except Exception as e:
        _fail_(f"failed to parse {args.trace} : {e}")

    verbose(f"{stats['traced']} instructions on {len(TRACE)} cores ({stats['ignored']} outside the elf ignored, {stats['modified']} differ from the elf)")

    if len(TRACE) == 0:
        _fail_(f"no instruction of {args.elf} was found in {args.trace}")

    # Create output directory
    verbose(f"Creating output directory : {args.output} ... ", end="")

    try:
        path = Path(args.output)
        path.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        _fail_(f"failed to create {args.output} : {e}")

    verbose("OK")

    # Create covergroups
    packages = ([] if args.no_default_packages else [packages_path]) + args.packages
    verbose(f"Adding coverage packages : {','.join(packages)} ... ", end="")

    for p in map(Path, packages):
        if not p.is_dir():
            _fail_(f"packages must be directories: {p}")

        for f in sorted(p.rglob("*.py")):
            package_name = os.path.basename(f).split(".",1)[0]
            package_spec = importlib.util.spec_from_file_location(package_name, Path(f))
            package_module = importlib.util.module_from_spec(package_spec)
            package_spec.loader.exec_module(package_module)

    verbose(f"{len(COVERPACKAGES)} packages")

    # Process traces
    verbose("Processing Trace ... ", end="")

    for core in sorted(TRACE):
        instr = TRACE[core]
        while instr is not None:
            # Sample all Coverpackages
            for p in COVERPACKAGES:
                p.sample(instr)

            instr = instr.next

    verbose("OK")

    # Move coverage.json to output
    verbose(f"Moving coverage.json to {args.output} ... ", end="")

    try:
        # Call the atexit to generate the report - then prevent pre-registered callback
        Coverage().__at_exit__()
        atexit.unregister(Coverage().__at_exit__)

        Path("coverage.json").replace(Path(os.path.join(args.output, "coverage.json")))
    except Exception as e:
        _fail_(f"failed to relocate coverage.json to {args.output} : {e}")

    verbose("OK")

    # Generate report
    if args.html:
        verbose(f"Generating report {args.output}/html/index.html ... ", end="")

        try:
            subprocess.run(
                ['avl-coverage-analysis', '--path', args.output, "--output", os.path.join(args.output, "html"), "--stats"],
                capture_output=True, text=True, check=True
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            _fail_(f"could not run avl-coverage-analysis: {e}")

        verbose("OK")

if __name__ == "__main__":
    main()
