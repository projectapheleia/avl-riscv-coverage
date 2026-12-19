# Examples

Each example compiles a small bare metal program, runs it on spike with instruction logging
and generates coverage from the elf and the log. QEMU can be used in place of spike.

## Requirements

- The development build of avl-riscv-coverage (`pip install .[dev]`)
- A RISCV GNU toolchain. The programs are bare metal and link no libraries, so any will do
- [spike](https://github.com/riscv-software-src/riscv-isa-sim)
- [QEMU](https://www.qemu.org) (`qemu-system-riscv64`), for the qemu and qemu_spike examples and for `make sim SIM=qemu`

On macOS, with Homebrew:

```sh
brew install riscv64-elf-gcc
brew tap riscv-software-src/riscv
brew install riscv-isa-sim
brew install qemu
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

Each example prints `<example>: PASSED`, or `<example>: FAILED` and its output. Every example is run whatever the others do, and the run ends with the number run and passed and the names of any which failed, such as `43 examples run : 43 passed`; `make sim` fails if any did.

The report is `output/html/index.html` in the example directory.

## Running on QEMU

spike is the simulator of the examples. An example is run on QEMU with `SIM=qemu`:

```sh
cd basic
make sim SIM=qemu
```

The elf is the same: it is run on the spike machine of QEMU, which has the memory map and host interface of spike.
The log is `<test>.qemu.log` and the report `output_qemu/html/index.html`, so a test can be run on both. What is collected does not depend on the simulator: the coverage is the same from either wherever
the two execute the test the same way, which the qemu_spike example checks. They do not everywhere, and the `expected.txt` of an example is what spike does:

- the isa, csr, memory, zfh and zc examples fail on QEMU, which does not trap a misaligned load or store, sets the accessed and dirty bits of a page where spike raises a page fault, and has neither the time CSR nor all the performance counters of spike
- the cbo example fails: the stores of cbo.zero are not found in the log of QEMU, and it does not raise the access fault of spike
- the hypervisor and two_stage examples refuse to run on QEMU, which does not take the test into the guest: it loops, and the log grows without end
- the vector, zvfh, bf16, zvb, zvb32 and zvk examples are not run on QEMU: the vector registers are not read from its log
- the q example is not run on QEMU, which has no Q
- the regression example keeps one coverage for each test, so is run on one simulator or the other, from clean

The others pass on both.

`QEMU` is the simulator (default `qemu-system-riscv64`, or `qemu-system-riscv32` for an RV32 test) and `QEMU_FLAGS` anything else it is given.
`QEMU_CPU` is its cpu, which by default is made from `MARCH` as the ISA of spike is: `rv64gc_zba_zicond` is `rv64,h=false,zba=true,zicond=true`.
Only the hypervisor and vector extensions are taken from the base of `MARCH`: the cpu keeps the others QEMU gives it (F, D and C), whatever the base.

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
| [privileged](privileged) | Supervisor mode instructions, which an elf does not record, added with `--extensions`; an mret with an interrupt taken as soon as it returns, which has no transition |
| [fences](fences) | Svinval and Zifencei: the fine-grained address translation fence from each mode, with each scope, inside, opened, closed and outside its sequence and where it is illegal, and fence.i after a store changes an instruction |
| [illegal](illegal) | Illegal instructions: each way an instruction is illegal, in machine and user mode, with all ones written as data and the elf also stripped |
| [isa](isa) | The ISA coverage: a directed test of the corner cases the ISA coverage plan looks for, in machine and user mode |
| [csr](csr) | The CSR coverage: a directed test which sweeps every CSR from each mode, and takes each exception and interrupt to machine and supervisor mode |
| [smepmp](smepmp) | PMP with Smepmp: each setting of L, R, W and X of an entry with mseccfg.MML set, read, written and executed from machine and supervisor mode, and memory no entry matches with MML, MMWP and both, on two harts |
| [translation](translation) | The translation cross: a fetch, a load and a store from supervisor and user mode through a leaf at each level of Sv39, Sv48 and Sv57, translated, refused by the leaf and refused by PMP |
| [memory](memory) | The memory coverage: a directed test which makes every PMP entry match, permit and refuse, and raises each reason for a page fault through Sv39, Sv48 and Sv57; the store which sets the accessed and dirty bits refused by PMP |
| [bitmanip](bitmanip) | Bit manipulation (Zba, Zbb, Zbc, Zbs): a directed test of what each instruction does |
| [zicond](zicond) | Zicond: the conditional zero instructions, with each condition and value |
| [zfh](zfh) | Half precision floating point (Zfh): the floating point coverage at a third precision |
| [za](za) | Atomics beyond A (Zabha, Zacas, Zalasr, Zawrs): each operation of a byte and a halfword, compare-and-swap of each width and of a register pair (named by its even register), loads with acquire and stores with release, and the wait on a reservation in machine and user mode |
| [q](q) | Quad precision (Q): every instruction, written as .insn as gcc has no Q, with pairs of values of each class, each rounding mode, the conversions, and the loads and stores |
| [zfinx](zfinx) | Floating point in integer registers (Zfinx, Zdinx, Zhinx): every instruction on the integer registers, with values of each class in each precision |
| [fp_classes](fp_classes) | The floating point class crosses: every class of value against every other as the sources of the arithmetic, minimum and maximum, fused multiply-add and comparison instructions, in half, single and double precision |
| [same_registers](same_registers) | Which register two operands both named: each case of the same register on every register, for or, ori, bne, c.lw, c.sw, vmand.mm and vmv2r.v |
| [zfa](zfa) | Zfa: every constant of fli, the minimum and maximum of NaNs, rounding, the modular conversion and the quiet comparisons |
| [bf16](bf16) | BFloat16 (Zfbfmin, Zvfbfmin, Zvfbfwma): the conversions with single precision, scalar and vector, and the widening multiply-add, with each class, rounding mode, flag and vector configuration |
| [zc](zc) | Code size reduction (Zcb, Zcmp, Zcmt): the compressed loads and stores, push and pop of each register list, and the jump table |
| [cbo](cbo) | The cache block operations (Zicbom, Zicboz) from each mode, with each enable of menvcfg and senvcfg |
| [crypto](crypto), [crypto32](crypto32) | Scalar cryptography (Zk, Zks) in RV64 and RV32: the bit manipulation of cryptography, AES, SHA-2, SM3, SM4 and the entropy source |
| [vector](vector) | The vector extension: every instruction at each element width and group size, masked and unmasked, with the loads and stores which fault part way, and a stride of x0 and of a register holding zero |
| [zvfh](zvfh) | Half precision vectors (Zvfh): the test of the vector example, with the floating point instructions legal, and covered, at 16 bits |
| [zvb](zvb), [zvb32](zvb32) | Vector bit manipulation (Zvbb, Zvbc) in RV64 and RV32: each instruction at each width, on the extreme values and each class of shift amount, with each configuration and mask. In RV32 the scalar of the carry-less multiply is sign extended to an element of 64 bits |
| [zvk](zvk) | Vector cryptography (Zvkg, Zvkned, Zvknhb, Zvksed, Zvksh): each instruction with whole and partial element groups, register groups too small, a SEW not allowed, and each round number |
| [hypervisor](hypervisor) | The hypervisor extension: the hypervisor instructions in M, HS, U, VS and VU, two stage page faults, every trap return, traps taken to HS and VS (one followed by a trap to M before its handler runs), and the cache block operations of a guest: disabled by each of menvcfg, henvcfg and senvcfg, and with cbo.inval made a flush by henvcfg and by senvcfg |
| [two_stage](two_stage) | Two-stage translation: the first stage of a guest (vsatp) and the second of the hypervisor (hgatp), with every scheme of each and a leaf at each level of each, crossed; the permissions, U bit, MXR and accessed and dirty bits of each stage, with and without Svadu, and the store which sets them refused by the second stage and by PMP; hlvx against PMP, which must permit reading and executing; every reason for a page fault and a guest page fault at each level, of the address and of an entry of the first stage |
| [hazards](hazards) | The hazard coverage: a directed test which puts every type of instruction after every other, for each operand |
| [toggles](toggles) | The toggle coverage: every bit of every register operand of every type of instruction made 0 and 1, with the base of a load or store given all its bits by address translation |
| [discontinuities](discontinuities) | The discontinuity coverage: a directed test which makes every kind of transfer of control, near and far, one straight after another, and takes traps between every pair of modes, after each instruction which can let an interrupt in, and to a handler which cannot be fetched |
| [multicore](multicore) | Two harts in one trace |
| [qemu](qemu) | The default flow, run on QEMU in place of spike |
| [qemu_spike](qemu_spike) | The collection of coverage, checked to be the same from the log of spike and of QEMU: three elfs run on both, and every bin which is hit compared hit by hit (`common/compare.py`). The bins which differ because the simulators do are named in `differences*.txt`, each with its reason |
| [exclusions](exclusions) | Leaving out the bins a test cannot hit (`--exclude`): a misaligned load, trapped by spike and made by QEMU, with the exclusions provided for each simulator and those of the processor. Its coverage is whole on either, which it could be on neither without them. With V : the fields of a vector CSR read back on both, and the fixed point rounding mode, known on spike once vxrm is written and never on QEMU. A check held by one simulator is in `expected_spike.txt` or `expected_qemu.txt` |
| [custom_package](custom_package) | Adding coverage with `--packages`: branch outcomes and register dependencies, using the previous and next executed instruction |
| [regression](regression) | Several tests: one hierarchical report of them merged (`avl-riscv-coverage-report`), and ranked with `avl-coverage-analysis` |
| [api](api) | Using the library from python, without collecting coverage |

`common` holds what the examples share: the make rules (`common.mk`), the coverage check (`check.py`), the comparison of two runs (`compare.py`), the startup code
(`crt0.S`) and the linker script (`link.ld`). A program provides `main`, and returns 0 to pass.
