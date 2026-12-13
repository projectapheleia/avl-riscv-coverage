# Illegal instructions
#
# A directed test of the ways an instruction is illegal : an encoding which is not an instruction
# (all zeros, all ones, a reserved function, an extension the processor does not have), a reserved
# encoding of an instruction (a compressed immediate, a rounding mode), an instruction whose state
# is off or not valid (mstatus.FS, frm), and one its mode is not permitted (a CSR, mret). Each is
# executed in machine mode, and the first and the last kinds in user mode.
#
# All ones cannot be written as an instruction (.insn refuses it), so is data (.4byte) : the elf
# file has no instruction there, and it is traced from the log. The coverage is collected again
# from the elf file stripped, which has no mapping symbols to say where the data is, and must be
# the same.
#
# User mode is not recorded in an elf file, so is given with --extensions.

EXTENSIONS := U

include ../common/common.mk

# The same log, with the elf file stripped
STRIP := $(RISCV_PREFIX)strip

sim: check-stripped

$(TEST).stripped.elf: $(TEST).elf
	$(STRIP) -o $@ $<

$(OUTPUT)/stripped/coverage.json: $(TEST).stripped.elf $(LOG) | check-coverage
	$(COVERAGE) --elf $< --trace $(LOG) --output $(OUTPUT)/stripped --extensions $(EXTENSIONS)

.PHONY: check-stripped
check-stripped: $(OUTPUT)/stripped/coverage.json
	python3 $(COMMON)check.py $(EXPECTED) $<
