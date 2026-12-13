# Examples

Each example compiles a small bare metal program, runs it on spike with instruction logging
and generates coverage from the elf and the log.

## Requirements

- The development build of avl-riscv-coverage (`pip install .[dev]`)
- A RISCV GNU toolchain. The programs are bare metal and link no libraries, so any will do
- [spike](https://github.com/riscv-software-src/riscv-isa-sim)

On macOS, with Homebrew:

```sh
brew install riscv64-elf-gcc
brew tap riscv-software-src/riscv
brew install riscv-isa-sim
```

The toolchain is found on the PATH under any of the usual prefixes (`riscv64-unknown-elf-`,
`riscv64-elf-`, `riscv-none-elf-` ...) and spike as `spike`. To use others:

```sh
make sim RISCV_PREFIX=/opt/riscv/bin/riscv64-unknown-elf- SPIKE=/opt/riscv/bin/spike
```

## Running

```sh
# All examples
make -j 8 sim
make -j 8 clean

# One example
cd basic
make sim
make clean
```

The report is `output/html/index.html` in the example directory.

## Self checking

The examples are also the tests of the tool. A program returns 0 to pass, and its coverage is checked against
the `expected.txt` of the example (`common/check.py`): `make sim` fails if a bin was not hit the number of times
expected, or a level of the hierarchy is not covered as expected.

```
# <covergroup> : <coverpoint> : <bin> : <hits>
ISA/M/division/div : case : divide_by_zero : 1
ISA/I/load_store/lw : exception : covered : 100%
ISA/I/instructions : supervisor_mode : absent
```

## Examples

| Example | Shows |
|---|---|
| [basic](basic) | The default flow: an RV64GC C program, the coverage provided with the tool, the html report |
| [rv32](rv32) | An RV32 program. The base is read from the elf; a test which closes the operand coverage of the shifts |
| [extensions](extensions) | Extensions beyond GC (Zba, Zbb, Zbs, Zicond), taken from the architecture the elf was compiled for |
| [privileged](privileged) | Supervisor mode instructions, which an elf does not record, added with `--extensions` |
| [isa](isa) | The ISA coverage: a directed test of the corner cases the ISA coverage plan looks for, in machine and user mode |
| [csr](csr) | The CSR coverage: a directed test which sweeps every CSR from each mode, and takes each exception and interrupt to machine and supervisor mode |
| [memory](memory) | The memory coverage: a directed test which makes every PMP entry match, permit and refuse, and raises each reason for a page fault through Sv39, Sv48 and Sv57 |
| [bitmanip](bitmanip) | Bit manipulation (Zba, Zbb, Zbc, Zbs): a directed test of what each instruction does |
| [zicond](zicond) | Zicond: the conditional zero instructions, with each condition and value |
| [zfh](zfh) | Half precision floating point (Zfh): the floating point coverage at a third precision |
| [zfa](zfa) | Zfa: every constant of fli, the minimum and maximum of NaNs, rounding, the modular conversion and the quiet comparisons |
| [zc](zc) | Code size reduction (Zcb, Zcmp, Zcmt): the compressed loads and stores, push and pop of each register list, and the jump table |
| [cbo](cbo) | The cache block operations (Zicbom, Zicboz) from each mode, with each enable of menvcfg and senvcfg |
| [crypto](crypto), [crypto32](crypto32) | Scalar cryptography (Zk, Zks) in RV64 and RV32: the bit manipulation of cryptography, AES, SHA-2, SM3, SM4 and the entropy source |
| [vector](vector) | The vector extension: every instruction at each element width and group size, masked and unmasked, with the loads and stores which fault part way |
| [zvfh](zvfh) | Half precision vectors (Zvfh): the test of the vector example, with the floating point instructions legal, and covered, at 16 bits |
| [hypervisor](hypervisor) | The hypervisor extension: the hypervisor instructions in M, HS, U, VS and VU, two stage page faults, every trap return, traps taken to HS and VS, and the cache block operations of a guest: disabled by each of menvcfg, henvcfg and senvcfg, and with cbo.inval made a flush by henvcfg and by senvcfg |
| [hazards](hazards) | The hazard coverage: a directed test which puts every type of instruction after every other, for each operand |
| [multicore](multicore) | Two harts in one trace |
| [custom_package](custom_package) | Adding coverage with `--packages`: branch outcomes and register dependencies, using the previous and next executed instruction |
| [regression](regression) | Several tests: one hierarchical report of them merged (`avl-riscv-coverage-report`), and ranked with `avl-coverage-analysis` |
| [closure](closure) | Coverage closure: a test generated from the coverage of another (`avl-riscv-coverage-generate`), with a snippet for each bin it missed. The two merged cover every instruction in every mode, and every operand |
| [closure_custom](closure_custom) | Coverage closure of your own coverage, with `--generators`: a generator for each covergroup of custom_package, and `--scope` to keep the test to them |
| [api](api) | Using the library from python, without collecting coverage |

`common` holds what the examples share: the make rules (`common.mk`), the coverage check (`check.py`), the startup code
(`crt0.S`) and the linker script (`link.ld`). A program provides `main`, and returns 0 to pass.
