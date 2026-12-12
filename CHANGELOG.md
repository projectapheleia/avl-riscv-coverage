# Changelog

## [Unreleased]

### Added
- ISA coverage plan, and the coverage packages which implement it (`coverage_packages/isa`): the base integer ISA, M, A, F, D, C, Zicsr and the privileged instructions and exceptions, each documented against the sections of the specification it covers.
- The spike commit log (`spike -l --log-commits`) is read: the privilege mode, register values, CSR writes, memory accesses and exceptions of each instruction are held in the trace.
- `InstructionCoverPackage`, and helpers for coverage of values (`value_class`, `fp_class`, `relation`, `address`, `modes`, `xlen`, `flen`).
- `ISA/<extension>/instructions` has `machine_mode`, `supervisor_mode` and `user_mode` coverpoints: the instructions executed in each privilege mode, for a processor with more than one.
- The hierarchy is by extension, each with the same structure: `ISA/<extension>/instructions`, `ISA/<extension>/operands/<mnemonic>` and `ISA/<extension>/<section>/<mnemonic>`.
- Every level, covergroup and coverpoint is described in the report, beneath its heading and on hover. The descriptions are read from the documentation of the coverage packages (`document`), or given with `describe`, and written to `coverage.descriptions` beside `coverage.json`. `what` gives the one line meaning of an instruction.
- Covergroups are named by their place in a hierarchy (`ISA/M/division/div`), and `--html` writes a hierarchical report with the coverage of every level. `avl-riscv-coverage-report` writes the same report for one or more coverage.json files, merged.
- A directory of packages can hold an `order.txt` giving the order its files are loaded, and so reported, in.
- `Operand.role`: whether a register operand is a source, a destination or both.
- Coverage of all operands of each instruction (`ISA/<extension>/operands/<mnemonic>` covergroups) and `add_operand_bins` to add the bins of an operand to any coverpoint.
- `Operand` class: the register file, legal values and decoded value of each operand of an encoding.
- `--extensions` adds extensions to those of the elf file (privileged extensions are not recorded in an elf file).
- `--no-default-packages`.
- `tools/update_reference.py` to regenerate the reference data from riscv-opcodes.
- The examples check themselves: each has an `expected.txt` of what its coverage must be, and `make sim` fails if it differs.
- Examples: basic, rv32, extensions, privileged, isa, multicore, custom_package, regression and api.
- `X_REGS`, `F_REGS` and `V_REGS` register names are exported.

### Changed
- Reference data regenerated from riscv-opcodes a97ddb2 (2026-12-03), ratified extensions only. Floating point registers are now named as such (fd, fs1 ...).
- Operand field positions are read from the riscv-opcodes arg_lut.csv.
- Operand values are decoded: compressed registers are register numbers, split immediates are joined, reordered, scaled and sign extended.
- The elf file is read directly. riscv64-unknown-elf-objdump is no longer required, and data marked by mapping symbols is not decoded.
- `opcodes` is now the `any_mode` coverpoint of `ISA/<extension>/instructions`, a covergroup for each extension.
- The `compression` and `jump` example packages are replaced by the ISA coverage (`ISA/C/alignment`, `ISA/I/control_transfer`, `ISA/C/control_transfer`).
- The examples run spike with `--log-commits`.
- S implies U and Zicsr.
- `--packages` adds to the provided packages instead of replacing them.
- Mnemonics use `.` throughout (`c.jal`, not `c_jal`).

### Fixed
- 17 operand fields were extracted from the wrong bits (rd_p, rs1_n0, bs and most compressed immediates).
- Instructions were decoded before the ISA was reduced to the base of the elf file, so encodings shared by RV32 and RV64 (c.jal / c.addiw, c.flw / c.ld) could decode as the wrong instruction.
- Overlapping encodings (c.jr / c.mv, c.ebreak / c.jalr / c.add, c.nop / c.addi, c.addi16sp / c.lui) decoded as whichever came first; the most specific now wins.
- RV32 had no shift instructions (slli, srli, srai, c.slli, c.srli, c.srai, rori, bclri, bexti, binvi, bseti) and Zbb had no zext.h, as riscv-opcodes defines these as pseudo-ops.
- Ratified instructions hidden by the unratified Zbp encodings (rev8, brev8, orc.b, zip, unzip).
- Instructions needing two extensions (c.fld: C and D, fli.d: D and Zfa) and the machine mode instructions (mret, wfi) were always removed.
- Extensions with digits in their name (zve32x, zvl128b), unversioned architecture strings (rv64imac) and the G extension were not parsed correctly.
- An encoding which is not an instruction of the ISA raised an error after the ISA was reduced.
- The jump package never sampled compressed jumps, and failed on a jump at the end of the trace.
- Only core 0 of the trace was sampled.
- pyelftools was not listed as a dependency.

## [v0.0.1] - 2026-02-02

### Added
- First public release.
