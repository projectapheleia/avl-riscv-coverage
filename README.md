# AVL RISCV Coverage - Apheleia Verification Library RISCV Coverage Framework

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.7%2B-blue)](https://www.python.org/)


AVL  RISCV Coverage has been developed by experienced, industry professional verification engineers to provide a framework \
and library of base classes for developing functional coverage for RISCV processors in [Python](https://www.python.org/) using \
the compiled test code and trace files. Coverage can be generated from higher level models with no HDL intermediate.

- Although a default instr_dict.json is provided, it can be overridden on the commandline.

- An elf file and a trace are required: the log of [spike](https://github.com/riscv-software-src/riscv-isa-sim) or of [QEMU](https://www.qemu.org). The elf file is read directly, no RISCV toolchain is needed.

- Coverage of all instructions executed, and of all operands of each instruction, is provided for the base and extensions of the elf file.

- Additional coverage packages can be added from the commandline.

- Output is generated in AVL coverage.json and optionally rendered into a hierarchical html report, with the coverage of every level.

- A test which completes the coverage can be generated from it: a snippet of assembly for each bin which was not hit (`avl-riscv-coverage-generate`).

```sh
usage: avl-riscv-coverage [-h] [--ref REF] [--extensions [EXTENSIONS ...]] [--packages [PACKAGES ...]] [--no-default-packages] [--elf ELF] [--trace TRACE] [--simulator {spike,qemu}] [--output OUTPUT] [--html] [--verbose]

options:
  -h, --help            show this help message and exit
  --ref REF             Pointer to instr_dict.json (generated from https://github.com/riscv/riscv-opcodes) (default: ./avl-riscv-coverage/avl_riscv_coverage/instr_dict.json)
  --extensions [EXTENSIONS ...]
                        List of extensions to add to those of the elf file (e.g. the privileged extensions S H, which an elf file does not record)
  --packages [PACKAGES ...]
                        List of directories of python packages containing covergroups, in addition to those provided
  --no-default-packages
                        Do not load the coverage packages provided with the tool
  --elf ELF             Elf file for testcase
  --trace TRACE         Trace file : the log of spike (-l, with --log-commits for the coverage of values, modes and exceptions) or of QEMU (one-insn-per-tb, -d exec,int,nochain, with cpu,fpu for the same)
  --simulator {spike,qemu}
                        Simulator which wrote the trace (default: told from the trace)
  --output OUTPUT       Output directory for report
  --html                Generate the hierarchical HTML report (<output>/html/index.html)
  --verbose             Verbose messages
```

```sh
usage: avl-riscv-coverage-generate [-h] [--output OUTPUT] [--scope [SCOPE ...]] [--generators [GENERATORS ...]] [--entry ENTRY] [--missing MISSING] [--no-default-generators] [--clint CLINT] [--ref REF] [--verbose] coverage [coverage ...]

positional arguments:
  coverage              coverage.json files, or directories of them. They are merged

options:
  -h, --help            show this help message and exit
  --output OUTPUT       Assembly file to write (default: closure.S)
  --scope [SCOPE ...]   Levels of the hierarchy to close (e.g. ISA/M ISA/I/operands). Default: all
  --generators [GENERATORS ...]
                        List of directories of python files containing generators, in addition to those provided
  --entry ENTRY         Name of the function the test is (default: main)
  --missing MISSING     File to write the bins which have no snippet to, each with the reason
  --no-default-generators
                        Do not load the generators provided with the tool
  --clint CLINT         Address of the core local interruptor, whose timer ends a wfi (default: 0x2000000)
  --ref REF             Pointer to instr_dict.json (default: ./avl-riscv-coverage/avl_riscv_coverage/instr_dict.json)
  --verbose             List the bins which have no snippet
```

---

## 📦 Installation

### Using `pip`
```sh
# Standard build
pip install avl-riscv-coverage

# Development build
pip install avl-riscv-coverage[dev]
```

### Install from Source
```sh
git clone https://github.com/projectapheleia/avl-riscv-coverage.git
cd avl-riscv-coverage

# Standard build
pip install .

# Development build
pip install .[dev]
```

Alternatively if you want to create a [virtual environment](https://docs.python.org/3/library/venv.html) rather than install globally a script is provided. This will install, with edit privileges to local virtual environment.

This script assumes you have [Graphviz](https://graphviz.org/download/) installed, so the documentation will build out of the box.


```sh
git clone https://github.com/projectapheleia/avl-riscv-coverage.git
cd avl-riscv-coverage
source avl-riscv-coverage.sh
```

## 📖 Documentation

In order to build the documentation you must have installed the development build.

### Build from Source
```sh
cd docs
make html
<browser> build/html/index.html
```
## 🏃 Examples

In order to run all the examples you must have installed the development build, a RISCV GNU toolchain and [spike](https://github.com/riscv-software-src/riscv-isa-sim). The two examples which run on [QEMU](https://www.qemu.org) need it too.
See [examples](examples/README.md) for what each example shows.

To run all examples:

```sh
cd examples

# To run
make -j 8 sim

# To clean
make -j 8 clean
```

To run an individual example:

```sh
cd examples/THE EXAMPLE YOU WANT

# To run
make sim

# To clean
make clean
```

---


## 🧪 Tests

The examples are the tests. Each checks the coverage of its program against its `expected.txt`, and `make sim` fails if it differs.

```sh
cd examples
make -j 8 sim
```

## 🧹 Code Style & Linting

This project uses [**Ruff**](https://docs.astral.sh/ruff/) for linting and formatting.

Check code for issues:

```sh
ruff check .
```

Automatically fix common issues:

```sh
ruff check . --fix
```

## 📧 Contact

- Email: avl@projectapheleia.net
- GitHub: [projectapheleia](https://github.com/projectapheleia)
