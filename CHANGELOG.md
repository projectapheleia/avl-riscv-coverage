# Changelog

## [Unreleased]

### Added
- Coverage of what each instruction does for the extensions which had only their instructions and operands covered:
  - Zabha, Zacas, Zalasr and Zawrs (`_za.py`): the atomic memory operations of a byte and a halfword, as those of A; compare-and-swap, swapped or not, with rd as the value compared and the register pairs of amocas.q (and amocas.d in RV32); the loads with acquire and stores with release, each ordering, value and exception; and the wait on a reservation, held or not, from each mode, with mstatus.TW.
  - Zfbfmin, Zvfbfmin and Zvfbfwma (`_bf16.py`): the conversions between BFloat16 and single precision, scalar and vector, and the widening multiply-add, with the classes of the sources and results, the rounding modes and the flags. `fp_class` classifies a BFloat16 value (`bfloat`), and a quad precision one.
  - Zvbb and Zvbc (`_zvb.py`): the vector bit manipulation instructions with the configuration and mask they execute with, their extreme elements, the counts of leading and trailing zeros and of ones, the classes of the shift and rotate amounts, and the carry-less multiply.
  - Zvkg, Zvkned, Zvknha, Zvknhb, Zvksed and Zvksh (`_zvk.py`): vector cryptography against its element groups - the register group which holds one exactly, several or too few, vl and vstart of whole groups and not, the SEW - and the round numbers of the key schedules.
  - Q: the F and D coverage at quad precision (`_f_d.py`), and the quad forms of Zfa. `flen` is 128 with Q, and `FP_PRECISIONS` has q.
  - Zfinx, Zdinx, Zhinx and Zhinxmin: the instructions of F, D, Zfh and Zfhmin on the integer registers, with their loads, stores and moves left out, are in the ISA of a processor which has them in place of F, D, Zfh and Zfhmin, and covered by `_f_d.py` beneath their own extension. A value in an integer register is not NaN boxed; in RV32 a double of Zdinx is a pair of registers, whose classes are not covered.
  - Svinval: sinval.vma, sfence.w.inval and sfence.inval.ir from each mode, the scope of sinval.vma and whether it is between the other two (`ISA/Svinval/memory_management_fence`). Zifencei: fence.i from each mode, and whether a store changed an instruction since the fence.i before it (`ISA/Zifencei/instruction_fetch_fence`).
- amocas reads rd as well as writing it: `register_operands` and `registers_used` say so, with the second registers of a pair, and the trace gives its value before the instruction (`Trace.src`). `access_size` knows the loads and stores of Zalasr.
- Examples: za, fences, bf16, zvb, zvk, q and zfinx, a directed test of each. za, fences and zfinx run on spike and on QEMU; the others on spike, as QEMU has no Q and its log gives no vector registers.
- Toggle coverage plan, and the coverage package which implements it (`coverage_packages/toggles`): every bit of every integer and floating point register an instruction reads or writes has been both 0 and 1, by type of instruction (`Toggles/<registers>/<type>`, a coverpoint for each operand, a bin for each bit clear and set). A bit no instruction of the type can set without trapping has only the bin of being clear: above bit 9 of the result of a floating point comparison or fclass, the bits of the address of an atomic below its smallest access, and bit 0 of a return address (bit 1 too without C). The coverage packages are loaded, and reported, in the order ISA, CSR, memory, discontinuities, hazards, toggles.
- Example: toggles, a directed test of the toggle coverage, which runs on spike and on QEMU. The base of a load, store or atomic is given every bit by translating its accesses (machine mode with mstatus.MPRV) through a page at each end of the address space.
- The floating point arithmetic, minimum and maximum, and comparison instructions (F, D, Zfh, and fminm, fmaxm, fleq, fltq of Zfa) cross the classes of their sources: `fs1_classXfs2_class`, and for the fused multiply-adds also `fs1_classXfs3_class` and `fs2_classXfs3_class`. `FloatingPointCoverPackage.operand_classes` makes the crosses when asked, and returns the coverpoints of the classes.
- `Memory/Translation/cross/<scheme>`: the access (fetch, load, store), its mode (S, U), the size of the page and the result (translated, page_fault, access_fault) crossed, for each access whose translation reached a leaf. A level of its own, beside the covergroup of the scheme.
- Example: translation, a directed test of the translation cross through a leaf at each level of Sv39, Sv48 and Sv57, which runs on spike and on QEMU.
- `ISA/<extension>/same_registers/<mnemonic>`: which register the operands of an instruction both named, for each case of `registers` (rd_rs1, rd_rs2, rs1_rs2, all_same; or same) on each register every operand of the case can name - eight for a compressed operand, and the even ones for vmv2r.v (and the multiples of four and eight for vmv4r.v and vmv8r.v). `InstructionCoverPackage.registers` makes it, for every instruction it is called for; it is not made for cm.mvsa01, whose same register is a reserved encoding.
- Example: same_registers, a directed test of each case of the same register on every register, for an instruction of each kind, which runs on spike and on QEMU.
- Smepmp (`--extensions SMEPMP`): the accesses made while mseccfg.MML or MMWP is set are modelled and covered, in `Memory/PMP/smepmp`. With MML, each setting of L, R, W and X of the entry which matched against each mode (machine, below machine) and access (read, write, execute), the 96 cells of the table of Machine Mode Lockdown; memory no entry matches with MML, MMWP and both; and an access an entry matches only part of. `pmp_check` applies the rules of Smepmp (`MML_PERMISSIONS`), and gives the policy and the L, R, W and X of the entry. While MML or MMWP is set the rules without Smepmp - the `rule` of `Memory/PMP/access`, and `permission` and `applies` of each entry - have no bin.
- Example: smepmp, a directed test of the PMP coverage with Smepmp on two harts, which runs on spike and on QEMU.
- Example: fp_classes, a directed test of the floating point class crosses in half, single and double precision, which runs on spike and on QEMU.
- The qemu_spike example names the toggle bins of the hazards test which differ between spike and QEMU: those of the double precision registers it moves before writing, and of the address of the device tree.

### Fixed
- The examples run together (`make -j 8 sim`) no longer mix their output: each prints one line, `<example>: PASSED`, or if it fails `<example>: FAILED` and all its output (`examples/common/held.mk`). The runs within qemu_spike, regression and rvfi are held until each ends, when run in parallel.

## [v1.0.0] - 2026-12-13

### Added
- Discontinuity coverage plan, and the coverage packages which implement it (`coverage_packages/discontinuities`): the transfers of control, in the order they were executed. `Discontinuities/transfers` and `Discontinuities/transfer/<kind>` are each kind of transfer (taken branch, jump, call, indirect jump, indirect call, return, co-routine swap, exception, interrupt, trap return): its direction and distance, whether it left the page, the type of the instruction it reached and of the one which was not executed. `Discontinuities/sequence` is one transfer after another: a transfer by the first instruction another reached, the instructions from one to the next, and the outcomes of the last three branches and of two side by side. `Discontinuities/trap` is the trap as a transfer: the modes it was taken between, a trap straight after another, what an interrupt was taken after, how an address which could not be fetched was reached, and where a trap return went.
- `transfer` says which transfer an instruction is the first after (`TRANSFERS`), more finely than `discontinuity`: the kind of a jump from its link registers, the jumps of Zcmp and Zcmt, an interrupt, and the exception of a fetch. `flow`, `transfer_made`, `transfer_class` (`TRANSFER_CLASSES`), `branch_taken`, `successor` and `not_executed` are what it is written with.
- `NamedCoverPackage`: covergroups whose coverpoints have named bins, hit by naming one. It is what `AccessCoverPackage` was, without the accesses, for any package of the user's.
- `ISA/Machine/illegal`: why each instruction which raised an illegal instruction exception was illegal, by the mode it was executed in (the encodings of all zeros and all ones, an encoding which is not an instruction, a reserved encoding of one, a CSR refused for its privilege, as read-only, as not present or by the state of the processor, a privileged instruction, the floating point or vector state), and the trap value it left (the encoding or zero). `CSRS` is the CSRs which have coverage, by address.
- The floating point instructions (F, D, Zfh, Zfhmin, Zfa) have the coverpoint `exception`: illegal with the floating point state off, a reserved rounding mode, or frm not valid. That of the loads and stores, and of the compressed floating point loads and stores (`ISA/C/load_store`), has the bin `illegal_instruction`.
- Example: illegal, a directed test of each way an instruction is illegal, which runs on spike and on QEMU, and with the elf file stripped.
- Example: discontinuities, a directed test of the discontinuity coverage, which runs on spike and on QEMU.
- The coverage packages are loaded, and reported, in the order ISA, CSR, memory, discontinuities, hazards.
- ISA coverage of more extensions (`coverage_packages/isa`), each a file documented against the specification, with a directed example: bit manipulation (Zba, Zbb, Zbc, Zbs: `_b.py`), Zicond, half precision (Zfh, Zfhmin, in `_f_d.py`) and Zfa, code size reduction (Zcb, Zcmp, Zcmt: `_zc.py`), the cache block operations (Zicbom, Zicboz: `_zicbo.py`) and scalar cryptography (Zbkb, Zbkc, Zbkx, Zkn, Zks: `_zk.py`; the entropy source is the seed CSR).
- Vector coverage (`ISA/V`, `_v.py`): configuration, loads and stores, segments, integer, fixed point and floating point arithmetic, reductions, masks and permutation, each by element width, group size, vector length, masking and the values of the elements. `VectorCoverPackage`, `VectorType`, `vector_type`, `vector_active` and `vector_elements` are what it is written with. The trace holds the vector registers of an instruction as groups (`Trace.src`, `Trace.dst`), `Trace.vlen`, and a load or store which faults part way is a trap.
- Hypervisor coverage (`ISA/H`, `_h.py`): the hypervisor loads, stores and fences, trap returns between M, HS, U, VS and VU, what a hypervisor traps from its guest, environment calls and the exceptions of a guest. `CSR/Hypervisor` (`coverage_packages/csr/_hypervisor.py`) is the hypervisor and virtual supervisor CSRs. `Trace.virtual` says whether virtualisation was on: it is not in the spike log, and is followed from the traps, their delegation and the trap returns. Two stage address translation is not modelled.
- CSRs: seed (Zkr) and jvt (Zcmt); mseccfg.USEED and SSEED; mstatus.MPV and GVA; the causes and interrupts of the hypervisor extension.
- The vector coverage follows the embedded subsets (Zve32x ... Zve64d): the widest element and the floating point formats are those the subset names.
- Examples: bitmanip, zicond, zfh, zfa, zc, cbo, crypto, crypto32, vector, zvfh and hypervisor.
- One line descriptions of the vector instructions in the report.
- The cache block coverage follows the enables of a guest: henvcfg, and senvcfg for VU (`disabled_by_henvcfg`, `flush_by_henvcfg`).
- The hazard coverage counts the register list of cm.push, cm.pop, cm.popret and cm.popretz (the operand `list`), and both registers cm.mvsa01, cm.mva01s and cm.popretz write.
- The embedded vector subsets have no bin for vmulh, vmulhu, vmulhsu or vsmul of 64 bit elements.
- With both Zbb and Zbkb, pack or packw with x0 is zext.h: the operand coverage of pack has no bin for it.
- Without the commit log the values of the source registers are unknown, not zero: only the value of x0 is covered from a log of `spike -l` alone.
- Coverage of a core in a testbench, from its RISC-V Formal Interface (RVFI): `RvfiMonitor` (an `avl.Monitor`) writes an `RvfiItem` for each instruction which retires, and `RvfiCoverage` gives each to the `Tracer` and samples the coverage in the report phase. avl writes it to coverage.json with the other coverage of the testbench. The cause of a trap, interrupts, the floating point and vector registers, and the CSRs a core does not have on its RVFI are not covered. The overview page Coverage in a Testbench says how to add it to a testbench.
- The RVFI monitor reads every retire channel of a core which retires several instructions a cycle (NRET), taking NRET from the width of `rvfi_valid`. The rvfi example also runs with the RVFI of PicoRV32 repacked on two channels (`rtl/rvfi_pair.sv`), checked against spike as the first run is.
- `Tracer.trap`: an instruction trapped, for a reason the trace does not give. `Tracer.csr` and `Tracer.last`: the value the trace has for a CSR, and the instruction traced last on a core.
- `setup` does what the command line does before a trace is built, for a testbench: reads the ISA and the elf file, and loads the coverage packages (`load_packages`). `sample` samples the trace with every package.
- Example: rvfi, PicoRV32 in a cocotb testbench on Verilator, fetched at a fixed commit when it is run. Its coverage is compared with spike running the same elf, except the bins the end-of-test loop changes, which are listed in `differences.txt`.
- The execution log of QEMU is read as a trace, as an alternative to that of spike: `qemu-system-riscv64 -accel tcg,one-insn-per-tb=on -d exec,cpu,fpu,int,nochain`. `-d exec,int` gives the instructions executed and the traps taken; `cpu` and `fpu` add the privilege mode, register values, CSR writes and memory accesses, as the commit log of spike does, but for the vector registers and the CSRs QEMU does not log. The simulator is told from the trace, or given with `--simulator`.
- The trace is built by a `Tracer` which the simulators share: `parse_spike_log` and `parse_qemu_log` only read a log, and give what it says to the tracer. `parse_trace` reads the log of either (`SIMULATORS`, `trace_format`).
- The examples run on QEMU with `make sim SIM=qemu`. The startup code gives tohost a size, which the spike machine of QEMU needs.
- Examples: qemu, the default flow on QEMU; qemu_spike, which checks that the coverage collected from an elf and its log is the same from spike and from QEMU: three elfs run on both, every bin which is hit compared hit by hit (`common/compare.py`).
- Memory coverage plan, and the coverage packages which implement it (`coverage_packages/memory`). `Memory/PMP/access` is the rule which decided each access to physical memory, where it lay in the region and the size of a NAPOT region; `Memory/PMP/pmp<N>` is, for each entry, how it matched (TOR, NA4, NAPOT), what it permitted and refused, whether it was locked and its priority. `Memory/Translation/access` is whether an access was translated, and MPRV; `Memory/Translation/{sv32, sv39, sv48, sv57}` is the access and its mode, the size of the page, the permissions of the leaf, SUM and MXR, the accessed and dirty bits (Svadu), each reason for a page fault and its level, and an instruction across two pages.
- The trace says how each access to memory was translated and protected: `Trace.accesses`, each an `Access` with its translation (`Walk`) and PMP check (`Pmp`). They are worked out (`translate`, `pmp_check`) from the CSRs the trace has seen written and from the page tables in memory, and compared with what the trace says happened: an access they disagree on is marked, and is not covered.
- `AccessCoverPackage`, for coverage of the accesses in a package of the user's.
- Example: memory, a directed test of the memory coverage.
- CSR coverage plan, and the coverage packages which implement it (`coverage_packages/csr`): a covergroup for each CSR, `CSR/{Unprivileged, Machine, Supervisor}/<csr>`, with how it was accessed (read, write, set, clear), the mode it was accessed from, why an access was refused (`denied`), the value a write asked for and whether it was held as written or legalised, and a coverpoint for each field. PMP configuration is covered entry by entry. The cause coverpoints of mcause and scause, and the trap coverpoints of mtvec and stvec (direct or vectored), are hit by each exception and interrupt taken to the level, not by the values read and written.
- CSR coverage is made from definitions: `Csr`, with its fields `bit`, `enum`, `number`, `cause`, `vector` and `Field`, given to `add_csr_coverage`. The covergroups, the descriptions of the report and the documentation (`csr_plan`) all come from the definition.
- Interrupts are read from the spike log. `Trace.traps` is the traps taken to reach an instruction, each as (interrupt, code, mode), and `Trace.state` the CSRs as they were last written before it.
- A write of fcsr, which spike logs as its two fields, is a write of fcsr in the trace.
- The coverage packages are loaded, and reported, in the order of `coverage_packages/order.txt`: ISA, CSR, memory, hazards.
- Example: csr, a directed test of the CSR coverage.
- Hazard coverage plan, and the coverage packages which implement it (`coverage_packages/hazards`): an instruction which uses a register, memory or a CSR that the instruction executed before it used. Covered by type of instruction, for each operand: `Hazards/<registers>/{read_after_write, write_after_write, write_after_read}/<type>`, `Hazards/<registers>/registers`, `Hazards/memory/{load_after_store, store_after_store, store_after_load}` and `Hazards/csr/read_after_write`. A hazard is only counted if the write changed the value of the register, memory or CSR.
- Hazards across a discontinuity: `Hazards/<registers>/read_after_write_across/<type>` and `Hazards/memory/load_after_store_across`, for the first instruction after a taken branch, jump, trap or trap return which uses what the instruction before it wrote. `discontinuity` says which, if any, an instruction is the first after.
- Hazards with an instruction which was not executed: `Hazards/<registers>/read_after_squashed_write/<type>`, for the first instruction after a taken branch, jump, trap or trap return which reads a register the instruction placed after the discontinuity in the program would have written.
- The trace says what each instruction changed: `Trace.changes` (registers), `Trace.csr_changes` and `Trace.stored` (memory). Registers are followed from reset and memory from the contents of the elf file (`MEMORY`).
- `instruction_type` gives the type of an instruction (computational, load, branch, float_divide ...), `register_operands` and `registers_used` the registers it reads and writes - those a compressed instruction implies included - and `memory_used` and `access_size` its memory accesses.
- Example: hazards, a directed test of the hazard coverage.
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
- `has_value_bins`: whether `add_operand_bins` gives each value of an operand a bin of its own.

### Changed
- A floating point instruction is a write of fflags (and fcsr) only where it raises a flag which was clear. spike logs the raising of a flag which is already set as a write, which was sampled by the CSR coverage: it changes nothing, and is not in the log of QEMU. The hits of `CSR/Unprivileged/fflags` and `fcsr` are fewer.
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
- Coverage is collected about twice as fast from a long trace (the vector example: 77 s to 39 s). Where only one bin of a coverpoint can be hit, that bin alone is sampled. The coverage is unchanged.

### Fixed
- An illegal instruction written as data (`.word`, which the toolchain marks with a `$d` mapping symbol) was not traced when it was executed: it was counted as outside the elf file, and its exception was not covered with the instructions. What is executed in an executable section (`EXECUTABLE`) where the elf file has no instruction is now traced from the encoding the trace gives.
- An encoding longer than 32 bits was stepped over as 6 or 8 bytes when the elf file was read, so that all ones took the instructions after it out of the trace where no mapping symbol marked it as data (a stripped elf file). It is read as an encoding of 32 bits, which is not an instruction.
- A floating point instruction with a reserved rounding mode (5 or 6 in the rm field) raised an error. `rounding_mode` has the bin `reserved` for it.
- `discontinuity`, and so the hazard coverage across a discontinuity and of an instruction which was not executed: the jumps of Zcmt (cm.jt, cm.jalt) and the returns of Zcmp (cm.popret, cm.popretz) were not jumps; the first instruction of an interrupt handler, or of the handler of the exception of a fetch, was taken for the target of the branch or jump before it; and a taken branch to the instruction after it was not taken. It is now found as `transfer` is (`flow`).
- An instruction which spike logs as about to be executed, and then takes an interrupt in place of (a CSR instruction, as an interrupt is pending), was traced as if it had been executed, and again when it was. It is no longer traced until it is executed. `Tracer.interrupt` takes the address the interrupt was taken at.
- The trap value of an exception was given to an earlier instruction which had trapped without one (an environment call).
- Memory is followed by physical address where an access is translated, so a store through one mapping is seen by a load through another.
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
