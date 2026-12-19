import argparse
import atexit
import json
import os
import sys
from pathlib import Path

from avl import Coverage

from ._coverage import COVERPACKAGES
from ._describe import descriptions
from ._elf import EXTENSIONS, INSTRUCTIONS, parse_elf
from ._exclusions import exclude_file, read_exclusions, warnings
from ._isa import ISA, extract_isa
from ._report import write_report
from ._setup import PACKAGES, REFERENCE, load_packages, sample
from ._simulators import SIMULATORS, parse_trace
from ._trace import TRACE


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
    parser.add_argument("--ref", type=str, default=REFERENCE, help=f"Pointer to instr_dict.json (generated from https://github.com/riscv/riscv-opcodes) (default: {REFERENCE})")
    parser.add_argument("--extensions", nargs="*", default=[], help="List of extensions to add to those of the elf file (e.g. the privileged extensions S H, which an elf file does not record)")
    parser.add_argument("--packages", nargs="*", action="extend", default=[], help="List of directories of python packages containing covergroups, in addition to those provided")
    parser.add_argument("--no-default-packages", action="store_true", help="Do not load the coverage packages provided with the tool")
    parser.add_argument("--elf", default=None, help="Elf file for testcase")
    parser.add_argument("--trace", default=None, help="Trace file : the log of spike (-l, with --log-commits for the coverage of values, modes and exceptions) "
                        "or of QEMU (one-insn-per-tb, -d exec,int,nochain, with cpu,fpu for the same)")
    parser.add_argument("--simulator", choices=list(SIMULATORS), default=None, help="Simulator which wrote the trace (default: told from the trace)")
    parser.add_argument("--output", default="output", help="Output directory for report")
    parser.add_argument("--exclude", nargs="*", action="extend", default=[], help="Exclusion files : bins left out of the coverage, written to <output>/coverage.excluded. "
                        "A file provided is given by its name : spike, qemu, rvfi or rvfi_no_csrs, the bins the trace of each cannot hit")
    parser.add_argument("--html", action="store_true", help="Generate the hierarchical HTML report (<output>/html/index.html)")
    parser.add_argument("--verbose", action="store_true", help="Verbose messages")

    args = parser.parse_args()

    def verbose(msg : str, end : str = "\n") -> None:
        if args.verbose:
            print(msg, end=end, flush=True)

    # Parse ISA
    # Creates reference dict for all encodings supported
    # Read the exclusions first : a mistake in one is found before the trace is read
    try:
        exclusions = read_exclusions(args.exclude)
    except (OSError, ValueError) as e:
        _fail_(str(e))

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
        stats = parse_trace(args.trace, args.simulator)
    except Exception as e:
        _fail_(f"failed to parse {args.trace} : {e}")

    verbose(f"{stats['traced']} instructions on {len(TRACE)} cores ({stats['ignored']} outside the elf ignored, {stats['modified']} differ from the elf)")
    if stats["committed"] == 0:
        verbose("No commit log (spike --log-commits, qemu -d cpu) : values, modes and exceptions are not covered")
    else:
        verbose(f"Commit log : {stats['committed']} instructions completed, {stats['trapped']} trapped")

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
    packages = ([] if args.no_default_packages else [PACKAGES]) + args.packages
    verbose(f"Adding coverage packages : {','.join(packages)} ... ", end="")

    try:
        load_packages(packages)
    except ValueError as e:
        _fail_(str(e))

    verbose(f"{len(COVERPACKAGES)} packages")

    # Process traces
    verbose("Processing Trace ... ", end="")

    sample()

    verbose("OK")

    # Move coverage.json to output
    verbose(f"Moving coverage.json to {args.output} ... ", end="")

    try:
        # Call the atexit to generate the report - then prevent pre-registered callback
        Coverage().__at_exit__()
        atexit.unregister(Coverage().__at_exit__)

        Path("coverage.json").replace(Path(os.path.join(args.output, "coverage.json")))
        excluded = exclude_file(os.path.join(args.output, "coverage.json"), exclusions)

        # What each level, covergroup and coverpoint is for. Not a .json : avl-coverage-analysis reads every .json as coverage
        groups = {}
        with open(os.path.join(args.output, "coverage.json")) as f:
            for row in json.load(f):
                points = groups.setdefault(str(row["covergroup"]), [])
                if str(row["name"]) not in points:
                    points.append(str(row["name"]))
        with open(os.path.join(args.output, "coverage.descriptions"), "w") as f:
            json.dump(descriptions(groups), f, indent=1)
    except Exception as e:
        _fail_(f"failed to relocate coverage.json to {args.output} : {e}")

    verbose("OK")

    if exclusions:
        unused = sum(1 for e in exclusions if not e.matched)
        verbose(f"Excluded {len(excluded)} bins, to {args.output}/coverage.excluded ({unused} of {len(exclusions)} exclusions name no bin of this elf)")
        for w in warnings(exclusions):
            print(f"WARNING : {w}")

    # Generate report
    if args.html:
        verbose(f"Generating report {args.output}/html/index.html ... ", end="")

        try:
            write_report([(Path(args.elf).stem, os.path.join(args.output, "coverage.json"))], os.path.join(args.output, "html"), f"{Path(args.elf).name} coverage")
        except (OSError, ValueError, KeyError, TypeError) as e:
            _fail_(f"could not write the report: {e}")

        verbose("OK")

if __name__ == "__main__":
    main()
