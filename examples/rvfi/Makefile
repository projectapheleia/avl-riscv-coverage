# The coverage of a core in a testbench, from its RVFI (RISC-V Formal Interface)
#
#   make sim     Fetch PicoRV32, build the elf, run it on PicoRV32 (cocotb and Verilator) and on spike,
#                and check that the coverage collected from the RVFI of the core is that from spike. It is
#                run twice on PicoRV32 : with its RVFI, and with it repacked on two retire channels (NRET=2)
#   make clean   Remove everything generated, and PicoRV32
#
# PicoRV32 (ISC licence) is fetched at a fixed commit into build/ : none of it is in this repository.
# Requires a RISCV GNU toolchain, spike, Verilator and cocotb (in the virtual environment of the tool).
#
# Open output/rvfi/coverage.json for the coverage of the core, or make report for its html report, which leaves
# out the bins no RVFI can hit, nor one whose monitor is given no CSRs (--exclude rvfi rvfi_no_csrs). The waveform of the simulation is dump.vcd.

PICORV32_URL ?= https://github.com/YosysHQ/picorv32.git
PICORV32_REV ?= ef203c2b0a3fb793280f5114941416c425c5b461
PICORV32     := $(CURDIR)/build/picorv32/picorv32.v

TEST  := rvfi
MARCH := rv32imc
MABI  := ilp32

# The toolchain, as common/common.mk finds it
RISCV_PREFIXES := riscv64-unknown-elf- riscv64-elf- riscv-none-elf- riscv32-unknown-elf- riscv64-unknown-linux-gnu- riscv64-linux-gnu-
RISCV_PREFIX   ?= $(firstword $(foreach p,$(RISCV_PREFIXES),$(if $(shell command -v $(p)gcc 2>/dev/null),$(p))) $(firstword $(RISCV_PREFIXES)))
SPIKE          ?= spike
COVERAGE       ?= avl-riscv-coverage

CFLAGS := -O1 -g -march=$(MARCH) -mabi=$(MABI) -mcmodel=medany -mno-relax -mriscv-attribute -Wa,-march-attr
CFLAGS += -static -nostdlib -nostartfiles -ffreestanding -T../common/link.ld

# cocotb, on Verilator whatever simulator the other examples are given (SIM=qemu)
override SIM        := verilator
TOPLEVEL_LANG       := verilog
COCOTB_TOPLEVEL     := example_hdl
COCOTB_TEST_MODULES := example
VERILOG_SOURCES     := $(PICORV32) $(CURDIR)/rtl/rvfi_pair.sv $(CURDIR)/rtl/example_hdl.sv
# Retire channels of the RVFI the monitor reads : 1, that of PicoRV32, or 2 (rtl/rvfi_pair.sv)
NRET                ?= 1
COMPILE_ARGS        += -DRISCV_FORMAL
# The waveform, dump.vcd
EXTRA_ARGS          += --trace --trace-structs
COCOTB_PLUSARGS     += +elf=$(CURDIR)/$(TEST).elf +hex=$(CURDIR)/$(TEST).hex +nret=$(NRET)
CUSTOM_SIM_DEPS     += $(TEST).hex
# Rebuilt when the flags here change, not only the sources
CUSTOM_COMPILE_DEPS += $(CURDIR)/Makefile
export PYTHONPATH   := $(CURDIR)/cocotb$(if $(PYTHONPATH),:$(PYTHONPATH))

include $(shell cocotb-config --makefiles)/Makefile.sim
include ../common/held.mk

sim: check

$(PICORV32):
	rm -rf build/picorv32
	git clone -q $(PICORV32_URL) build/picorv32
	git -C build/picorv32 checkout -q $(PICORV32_REV)

$(TEST).elf: start.S main.c ../common/link.ld
	$(RISCV_PREFIX)gcc $(CFLAGS) -o $@ start.S main.c

# The memory of the core is from 0x8000_0000
$(TEST).hex: $(TEST).elf
	$(RISCV_PREFIX)objcopy -O verilog --change-addresses=-0x80000000 $< $@

# The coverage from the core : avl writes coverage.json as the simulation ends
output/rvfi/coverage.json: $(COCOTB_RESULTS_FILE)
	mkdir -p $(dir $@)
	mv coverage.json $@

# The same, from the RVFI on two retire channels. It runs after the first, as both write coverage.json here
output/rvfi_nret2/coverage.json: output/rvfi/coverage.json
	rm -f results_nret2.xml
	$(call held,$(MAKE) NRET=2 COCOTB_RESULTS_FILE=results_nret2.xml results_nret2.xml)
	mkdir -p $(dir $@)
	mv coverage.json $@

# The coverage from spike
$(TEST).log: $(TEST).elf
	$(SPIKE) -l --log-commits --log=$@ --isa=$(MARCH) $<

# The command line writes coverage.json in its working directory, then moves it to --output. It runs in
# output/spike because, under make -j, the testbench may be writing its own coverage.json here at the same time.
output/spike/coverage.json: $(TEST).elf $(TEST).log
	mkdir -p $(dir $@)
	cd $(dir $@) && $(COVERAGE) --elf $(CURDIR)/$(TEST).elf --trace $(CURDIR)/$(TEST).log --output .

# Every bin is hit as many times from the core as from spike, but those named in differences.txt
.PHONY: check report
check: output/rvfi/coverage.json output/rvfi_nret2/coverage.json output/spike/coverage.json
	python3 ../common/compare.py differences.txt output/spike/coverage.json output/rvfi/coverage.json
	python3 ../common/compare.py differences.txt output/spike/coverage.json output/rvfi_nret2/coverage.json

report: output/rvfi/coverage.json
	avl-riscv-coverage-report $< --output output/rvfi/html --title "PicoRV32 coverage" --exclude rvfi rvfi_no_csrs

clean::
	rm -rf build output $(TEST).elf $(TEST).hex $(TEST).log coverage.json results.xml results_nret2.xml dump.vcd cocotb/__pycache__
