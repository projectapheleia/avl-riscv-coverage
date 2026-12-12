# Changelog

## [Unreleased]

### Added
- Coverage of all operands of each instruction (`operands.<mnemonic>` covergroups) and `add_operand_bins` to add the bins of an operand to any coverpoint.
- `Operand` class: the register file, legal values and decoded value of each operand of an encoding.
- `--extensions` adds extensions to those of the elf file (privileged extensions are not recorded in an elf file).
- `--no-default-packages`.
- `tools/update_reference.py` to regenerate the reference data from riscv-opcodes.
- Tests.
- Examples: basic, rv32, extensions, privileged, multicore, custom_package, regression and api.
- `X_REGS`, `F_REGS` and `V_REGS` register names are exported.

### Changed
- Reference data regenerated from riscv-opcodes a97ddb2 (2026-12-03), ratified extensions only. Floating point registers are now named as such (fd, fs1 ...).
- Operand field positions are read from the riscv-opcodes arg_lut.csv.
- Operand values are decoded: compressed registers are register numbers, split immediates are joined, reordered, scaled and sign extended.
- The elf file is read directly. riscv64-unknown-elf-objdump is no longer required, and data marked by mapping symbols is not decoded.
- `opcodes` has a coverpoint for each extension.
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
