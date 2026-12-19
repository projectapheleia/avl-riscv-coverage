# AVL RISCV Coverage - Apheleia Verification Library RISCV Coverage Framework

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)


AVL RISCV Coverage has been developed by experienced, industry professional verification engineers to provide a framework \
and library of base classes for developing functional coverage for RISCV processors in [Python](https://www.python.org/).

Coverage is collected from the elf file of a test and a record of its execution, which can come from any of three sources:

| Source | What executes the test | Collected with |
|---|---|---|
| [**SPIKE**](#spike) | The [spike](https://github.com/riscv-software-src/riscv-isa-sim) instruction set simulator | `avl-riscv-coverage`, from the log of spike |
| [**QEMU**](#qemu) | The [QEMU](https://www.qemu.org) emulator | `avl-riscv-coverage`, from the log of QEMU |
| [**RVFI**](#rvfi) | The RTL of a core, in a [cocotb](https://www.cocotb.org) testbench | `RvfiMonitor` and `RvfiCoverage`, from the RISC-V Formal Interface of the core |

With SPIKE or QEMU no RTL simulation is needed. All three give what they report to the same tracer, so the coverage packages and the report are the same whichever is used. See [Collecting Coverage](#-collecting-coverage).

- Although a default instr_dict.json is provided, it can be overridden on the commandline.

- The elf file is read directly, no RISCV toolchain is needed.

- Coverage of the architecture is provided for the base and extensions of the elf file: the instructions, the CSRs, memory protection and translation, transfers of control, hazards between instructions, and the bits of the register values. See [Coverage Packages](#-coverage-packages).

- Additional coverage packages can be added from the commandline.

- Output is generated in AVL coverage.json and optionally rendered into a hierarchical html report, with the coverage of every level.

```sh
usage: avl-riscv-coverage [-h] [--ref REF] [--extensions [EXTENSIONS ...]] [--packages [PACKAGES ...]] [--no-default-packages] [--elf ELF] [--trace TRACE] [--simulator {spike,qemu}] [--output OUTPUT] [--exclude [EXCLUDE ...]] [--html] [--verbose]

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
  --exclude [EXCLUDE ...]
                        Exclusion files : bins left out of the coverage, written to <output>/coverage.excluded. A file provided is given by its name : spike, qemu, rvfi or rvfi_no_csrs, the bins the trace of each cannot hit
  --html                Generate the hierarchical HTML report (<output>/html/index.html)
  --verbose             Verbose messages
```

---

## 🔬 Collecting Coverage

### SPIKE

Run the test on spike with a log, and give the elf file and the log to `avl-riscv-coverage`:

```sh
spike -l --log-commits --log=test.log --isa=rv64gc test.elf
avl-riscv-coverage --elf test.elf --trace test.log --html
```

`-l` alone is enough for the coverage of instructions and their operands. `--log-commits` adds what each instruction did, and is needed for the coverage of values, modes and exceptions.

### QEMU

Run the test on QEMU, one instruction to a translation block, and give the elf file and the log to `avl-riscv-coverage`:

```sh
qemu-system-riscv64 -M spike -cpu rv64,h=false -nographic -bios test.elf \
    -accel tcg,one-insn-per-tb=on -d exec,cpu,fpu,int,nochain -D test.log
avl-riscv-coverage --elf test.elf --trace test.log --html
```

`-d exec,int` alone is enough for the coverage of instructions and their operands. `cpu` and `fpu` are needed for the coverage of values, modes and exceptions. QEMU logs less than spike: the vector registers and some memory accesses and CSRs are not traced.

Which simulator wrote a log is told from the log, or given with `--simulator`.

### RVFI

A core which has a [RISC-V Formal Interface](https://github.com/YosysHQ/riscv-formal/blob/main/docs/rvfi.md) is covered as its RTL is simulated, without a simulator log. In an AVL ([avl-core](https://pypi.org/project/avl-core/)) testbench, build an `RvfiMonitor` for each hart and one `RvfiCoverage`:

```python
import avl
import avl_riscv_coverage as rc
import cocotb

class env(avl.Env):
    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.monitor = rc.RvfiMonitor("monitor", self)
        self.coverage = rc.RvfiCoverage("coverage", self)
        self.monitor.item_export.connect(self.coverage.items)

    # run_phase : start the clock, reset the core, raise an objection and drop it when the program ends

@cocotb.test
async def test(dut):
    rc.setup("program.elf")
    avl.Factory.set_variable("env.monitor.hdl", dut.cpu)
    avl.Factory.set_variable("env.monitor.clk", dut.clk)
    await env("env", None).start()
```

coverage.json is written when the simulation ends, and `avl-riscv-coverage-report` makes the html report from it. RVFI has only the integer registers and does not give the cause of a trap, so the floating point and vector values, and the exceptions, are not covered.

### Which to use

| | SPIKE | QEMU | RVFI |
|---|---|---|---|
| Needs | spike | QEMU | The RTL of a core with an RVFI, and a cocotb testbench |
| Instructions and operands | ✅ | ✅ | ✅ |
| Integer values and privilege modes | ✅ | ✅ | ✅ |
| Exceptions and interrupts | ✅ | ✅ | ❌ |
| Floating point values, rounding modes and flags | ✅ | ✅ | ❌ |
| Vector values | ✅ | ❌ | ❌ |
| CSR writes | ✅ | Those QEMU logs | Those the monitor is given |
| Example | [basic](examples/basic) | [qemu](examples/qemu) | [rvfi](examples/rvfi) |

The detail of each is in the documentation: [trace](doc/source/overview/trace.rst) for SPIKE and QEMU, [testbench](doc/source/overview/testbench.rst) for RVFI.

### Exclusions

A bin which no test can hit only lowers the coverage. An exclusion file names such bins, one line for each set of them, with the reason in the comment before:

```text
# The memory of the processor has no hole : a load or store never raises an access fault
ISA/*/load_store/* : exception : access_fault
```

`--exclude` leaves them out of coverage.json, and writes them with their reasons to coverage.excluded, which the report lists apart. A file is provided for each way of collecting a trace, naming the bins it cannot hit, whatever the test: give its name in place of a path.

```sh
avl-riscv-coverage --elf test.elf --trace test.log --exclude spike exclusions.txt --html
avl-riscv-coverage-report coverage.json --exclude rvfi rvfi_no_csrs
```

See [exclusions](doc/source/overview/exclusions.rst), and the [exclusions](examples/exclusions) example.

## 🎯 Coverage Packages

Six groups of coverage packages are provided in [coverage_packages](avl_riscv_coverage/coverage_packages), and all are loaded unless `--no-default-packages` is given. Each group is a top level of the report. The extensions covered are those of the elf file and `--extensions`.

The coverage is of the architecture, not of an implementation: a CSR, field or value a processor does not have is a bin which stays open, for the user to waive.

| Group | Covers | Plan | Covergroups | Coverpoints | Bins |
|---|---|---|--:|--:|--:|
| [ISA](avl_riscv_coverage/coverage_packages/isa) | One instruction at a time: that it was executed, its operands, the cases its section of the specification singles out, and why it was illegal | [isa_plan](doc/source/coverage/isa_plan.rst) | 2,147 | 10,960 | 140,507 |
| [CSR](avl_riscv_coverage/coverage_packages/csr) | The registers: how each was accessed and refused, the values of its fields, and the traps taken to each privilege level | [csr_plan](doc/source/coverage/csr_plan.rst) | 91 | 631 | 1,651 |
| [Memory](avl_riscv_coverage/coverage_packages/memory) | Every fetch, load and store, as physical memory protection decided it and as its address was translated | [memory_plan](doc/source/coverage/memory_plan.rst) | 26 | 159 | 927 |
| [Discontinuities](avl_riscv_coverage/coverage_packages/discontinuities) | The transfers of control, in the order they were executed: each branch, jump, trap and trap return, one after another, and the traps as transfers | [discontinuities_plan](doc/source/coverage/discontinuities_plan.rst) | 18 | 67 | 587 |
| [Hazards](avl_riscv_coverage/coverage_packages/hazards) | Two instructions: one which uses a register, memory or a CSR the instruction before it used | [hazards_plan](doc/source/coverage/hazards_plan.rst) | 106 | 229 | 1,908 |
| [Toggles](avl_riscv_coverage/coverage_packages/toggles) | Every bit of every register an instruction reads or writes, clear and set, by type of instruction | [toggles_plan](doc/source/coverage/toggles_plan.rst) | 23 | 48 | 6,087 |
| **Total** | | | **2,411** | **12,094** | **151,667** |

The size of the coverage depends on the processor: a covergroup is only made for what the base and extensions of the elf file have. The numbers here and in the tables below are of an RV64GCV processor with B (Zba, Zbb, Zbc, Zbs), Zfh, Zfa, Zvfh, Zicond, Zicbom, Zicboz, Zk, Zks, Zicntr, Zihpm, Svadu and the S and H privileged extensions. Coverpoints include crosses.

Each package is documented in its own file, and that documentation is both the coverage plan and the reference: every covergroup, coverpoint and bin, and the section of the specification it comes from. The documentation pages are generated from it.

### ISA

One package for each chapter of the specification.

| Package | Covers | Covergroups | Coverpoints | Bins |
|---|---|--:|--:|--:|
| `_instructions.py` | Every instruction of each extension was executed, in every privilege mode it can be | 29 | 114 | 3,857 |
| `_operands.py` | Every operand of every instruction - its registers and immediates - took each of its values | 962 | 3,263 | 83,225 |
| `_rv_i.py` | RV32I / RV64I: the values each base instruction computes with, the cases its section singles out, and its exceptions | 97 | 304 | 4,091 |
| `_m.py` | M: the signs and extremes of multiplication and division, and the division cases with a defined result | 26 | 91 | 2,090 |
| `_a.py` | A: the orderings, outcomes and values of the atomic instructions | 42 | 130 | 3,188 |
| `_za.py` | Zabha, Zacas, Zalasr, Zawrs: atomics of a byte and a halfword, compare-and-swap (of a register pair for amocas.q), loads with acquire and stores with release, and the wait on a reservation | 60 | 188 | 3,935 † |
| `_f_d.py` | F, D, Q, Zfh, and Zfinx, Zdinx, Zhinx on the integer registers: rounding modes, operand classes and their crosses, results and exception flags, and where an instruction is illegal | 96 | 580 | 10,589 |
| `_zfa.py` | Zfa: constants, minimum and maximum, rounding to an integer, modular conversion, moves and quiet comparisons | 22 | 137 | 2,050 |
| `_bf16.py` | Zfbfmin, Zvfbfmin, Zvfbfwma: the conversions between BFloat16 and single precision, scalar and vector, and the widening multiply-add | 6 | 57 | 293 † |
| `_c.py` | C: where instructions can be, the hint and reserved encodings, and the coverage of the instruction each expands to | 56 | 125 | 655 |
| `_zc.py` | Zcb, Zcmp, Zcmt: the further loads, stores and extensions, function entry and exit, and table jumps | 26 | 72 | 511 \* |
| `_b.py` | B: the bits a shift or narrow operation discards, counts and indices at their extremes | 86 | 241 | 4,779 |
| `_zk.py` | Scalar cryptography: the part of a register an instruction uses and the part it must ignore | 50 | 115 | 2,324 |
| `_v.py` | V: every instruction with each vtype, vl, mask and policy, and the values of its elements | 639 | 5,691 | 22,666 |
| `_zvb.py` | Zvbb, Zvbc: the vector bit manipulation instructions, their extreme elements, counts and shift amounts, and the carry-less multiply | 20 | 186 | 750 † |
| `_zvk.py` | Zvkg, Zvkned, Zvknh, Zvksed, Zvksh: vector cryptography against its element groups - vl, vstart and the register group - and the round numbers | 21 | 151 | 375 † |
| `_zicsr.py` | Zicsr: when a CSR is read and written, and which accesses are legal from which mode | 6 | 38 | 166 |
| `_zicond.py` | Zicond: a value passed or replaced by zero | 4 | 12 | 312 |
| `_zicbo.py` | CMO: where in the cache block the address lies, the modes, and the enables | 4 | 17 | 69 |
| `_privileged.py` | Machine, S, Svinval, Zifencei: the privileged instructions and fences, the exceptions an instruction can raise and why an instruction was illegal, in each mode | 7 | 20 | 99 |
| `_h.py` | H: the hypervisor instructions, and what virtualisation changes, in the five modes | 21 | 82 | 347 |

\* Zcmp and Zcmt cannot be had with the compressed floating point instructions, so `_zc.py` is counted for RV64IMAC with Zba, Zbb, Zcb, Zcmp and Zcmt, and is not in the totals.

† The reference processor does not have these extensions: the package is counted for it with them added, and is not in the totals. Q, and Zfinx, Zdinx and Zhinx (which a processor has in place of F, D and Zfh), are covered by `_f_d.py`, Svinval by `_privileged.py`; they are not in its counts.

Where a package covers an instruction naming the same register twice (`registers`: rd_rs1, rs1_rs2, all_same ...) it also covers which register that was, on every register, in `ISA/<extension>/same_registers/<mnemonic>`. Those covergroups are in its counts.

#### Illegal instructions

Every instruction which raises an illegal instruction exception is covered, wherever it is in the elf file: one written as data (`.word`) is traced from the log.

| Where | Covers |
|---|---|
| `ISA/Machine/illegal` | Why it was illegal, for each mode it was executed in: the encodings of all zeros and all ones, an encoding which is not an instruction, a reserved encoding of one, a CSR refused for its privilege, as read-only, as not present or by the state of the processor, a privileged instruction, and the floating point or vector state. And the trap value it left: the encoding or zero |
| `ISA/Machine/exceptions` | That an illegal instruction was raised in each mode |
| `ISA/<extension>/<section>/<mnemonic>`: `exception` | That the instruction itself was illegal: the floating point instructions (the state off, a rounding mode which is reserved or not valid), the vector, privileged, CSR, cache block and hypervisor instructions, and the reserved encodings of C, Zcmp and Zk |
| `CSR/<level>/<csr>`: `denied` | Why a CSR instruction which named the CSR was refused |
| `CSR/<level>/mcause`, `scause`: `cause` | That it was taken to the level |

The [illegal](examples/illegal) example is the directed test. The cause of a trap is not on the RVFI of a core, so none of this is covered from one.

### CSR

One package for each privilege level.

| Package | Covers | Covergroups | Coverpoints | Bins |
|---|---|--:|--:|--:|
| `_unprivileged.py` | The floating point CSRs, the vector CSRs, and the counters and timers | 15 | 86 | 246 |
| `_machine.py` | Identification, trap setup and handling, configuration, memory protection and the counters | 42 | 269 | 707 |
| `_supervisor.py` | Trap setup and handling, configuration and address translation | 11 | 87 | 231 |
| `_hypervisor.py` | The CSRs with which a hypervisor controls a guest, and the virtual supervisor CSRs | 23 | 189 | 467 |

### Memory

| Package | Covers | Covergroups | Coverpoints | Bins |
|---|---|--:|--:|--:|
| `_pmp.py` | Each access to physical memory as the PMP entries decided it: which entry matched, how, what it permits, and whether it applied to the mode; with Smepmp, each setting of an entry against each mode and access | 17 | 85 | 297 |
| `_translation.py` | Each translated access: the scheme, the size of the page, its permissions against the access and mode (SUM, MXR), the accessed and dirty bits, each reason for a page fault, both stages of the translation of a guest (H), and each access from each mode to each size of page, translated and faulting | 9 | 74 | 630 |

### Discontinuities

A transfer is known by the first instruction after it. Nothing is predicted: the coverage is of what a test made an implementation do, not of what the implementation did.

| Package | Covers | Covergroups | Coverpoints | Bins |
|---|---|--:|--:|--:|
| `_transfers.py` | Each kind of transfer (taken branch, jump, call, indirect jump, indirect call, return, co-routine swap, exception, interrupt, trap return): its direction and distance, whether it left the page, the instruction it reached and the one which was not executed | 11 | 43 | 421 |
| `_sequences.py` | One transfer after another: a transfer by the first instruction another reached, the instructions from one to the next, and the outcomes of the last three branches and of two side by side | 3 | 16 | 103 |
| `_traps.py` | The trap as a transfer: the modes it was taken between, a trap straight after another, what an interrupt was taken after, how an address which could not be fetched was reached, and where a trap return went | 4 | 8 | 63 |

### Hazards

A hazard is only counted if the write which makes it one changed the value.

| Package | Covers | Covergroups | Coverpoints | Bins |
|---|---|--:|--:|--:|
| `_registers.py` | A register the instruction before used: by type of instruction, for every operand, across a branch, jump or trap, and from an instruction which was not executed | 101 | 211 | 1,845 |
| `_memory.py` | Memory the instruction before accessed, at least one of the two writing it | 4 | 13 | 44 |
| `_csr.py` | A CSR the instruction before wrote: read by a CSR instruction, or used without being named (rounding mode, flags, the state a trap return restores) | 1 | 5 | 19 |

### Toggles

A bit of a data path stuck at 0 or 1 is never seen while the values passing through it leave it unchanged. Covered by type of instruction, as the hazards are: a bit is carried by the unit which executes the instruction.

| Package | Covers | Covergroups | Coverpoints | Bins |
|---|---|--:|--:|--:|
| `_registers.py` | Every bit of every integer and floating point register operand, read or written, has been both 0 and 1, by type of instruction. A bit no instruction of the type can set (above bit 9 of fclass, the low bits of the address of an atomic, bit 0 of a return address) has no bin for being set | 23 | 48 | 6,087 |

Further packages are added with `--packages`; see [packages](doc/source/packages/packages.rst) for how to write one.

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
cd doc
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
