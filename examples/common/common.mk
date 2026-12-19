# Common rules for the examples : compile, run on a simulator, collect coverage
#
#   make sim             Build the elf, run it on spike, generate the coverage report and check
#                        the coverage against expected.txt
#   make sim SIM=qemu    The same, run on QEMU
#   make clean           Remove everything generated
#
# Requires a RISCV GNU toolchain and spike (or QEMU). Override the tools from the command line or
# the environment if yours are named differently, e.g.
#
#   make sim RISCV_PREFIX=riscv-none-elf-

# The first toolchain found on the PATH, unless RISCV_PREFIX is given
RISCV_PREFIXES := riscv64-unknown-elf- riscv64-elf- riscv-none-elf- riscv32-unknown-elf- riscv64-unknown-linux-gnu- riscv64-linux-gnu-
RISCV_PREFIX   ?= $(firstword $(foreach p,$(RISCV_PREFIXES),$(if $(shell command -v $(p)gcc 2>/dev/null),$(p))) $(firstword $(RISCV_PREFIXES)))
CC             := $(RISCV_PREFIX)gcc
SPIKE          ?= spike
SPIKE_FLAGS    ?=
QEMU_FLAGS     ?=
COVERAGE       ?= avl-riscv-coverage

# Test
TEST   ?= $(notdir $(CURDIR))
SRCS   ?= $(wildcard *.S *.c)
# The coverage of a test run on QEMU is kept apart from that of spike, so neither is taken for the other
OUTPUT ?= output$(if $(filter qemu,$(SIM)),_qemu)

# Architecture the test is compiled for, and the simulator models
MARCH ?= rv64gc
MABI  ?= lp64d
ISA   ?= $(MARCH)
HARTS ?= 1

# Simulator the test is run on : spike or qemu. The log of each has its own name, so a test can be
# run on both
SIM      ?= spike
# The simulator run : qemu, or spike for any other SIM (a SIM set for cocotb, verilator, runs spike here)
SIMULATOR := $(if $(filter qemu,$(SIM)),qemu,spike)
XLEN     := $(if $(filter rv32%,$(MARCH)),32,64)
QEMU     ?= qemu-system-riscv$(XLEN)
# The cpu of QEMU is that of MARCH : the hypervisor and vector extensions if its base has them, and
# each extension named after it. Zcmp and Zcmt take the place of the compressed instructions of D
comma     := ,
empty     :=
space     := $(empty) $(empty)
QEMU_BASE := $(patsubst rv$(XLEN)%,%,$(firstword $(subst _, ,$(MARCH))))
QEMU_EXTS := $(wordlist 2,99,$(subst _, ,$(MARCH)))
QEMU_CPU  ?= rv$(XLEN),h=$(if $(findstring h,$(QEMU_BASE)),true,false)$(if $(findstring v,$(QEMU_BASE)),$(comma)v=true)$(if $(filter zcmp zcmt,$(QEMU_EXTS)),$(comma)d=false)$(subst $(space),,$(QEMU_EXTS:%=$(comma)%=true))
LOG      ?= $(TEST)$(if $(filter qemu,$(SIM)),.qemu).log

# Coverage options
EXTENSIONS ?=
PACKAGES   ?=
# Exclusion files : bins the test cannot hit, left out of the coverage. spike, qemu and rvfi are those provided
EXCLUDE    ?=
COVERAGE_FLAGS ?= --html --verbose

# What 'make sim' builds
SIM_TARGET ?= $(OUTPUT)/coverage.json

# What the coverage must be : the examples check themselves, and are the tests of the tool. Several files
# may be given, each checked (one of each simulator, beside expected.txt)
EXPECTED ?= $(wildcard expected.txt)

COMMON := $(dir $(lastword $(MAKEFILE_LIST)))

# -mriscv-attribute / -march-attr : record the architecture in the elf (.riscv.attributes),
# which is where avl-riscv-coverage finds the base and extensions
CFLAGS ?= -O1 -g
CFLAGS += -march=$(MARCH) -mabi=$(MABI) -mcmodel=medany -mno-relax -mriscv-attribute -Wa,-march-attr
CFLAGS += -static -nostdlib -nostartfiles -ffreestanding -I$(COMMON) -T$(COMMON)link.ld

.PHONY: sim clean
.DEFAULT_GOAL := sim

sim: $(SIM_TARGET) check

# Fails if the coverage is not what the example expects (common/check.py)
.PHONY: check
check: $(SIM_TARGET)
	$(if $(EXPECTED),python3 $(COMMON)check.py $(EXPECTED) $(OUTPUT)/coverage.json,@true)

# Say what is missing, not just that a command was not found
.PHONY: check-toolchain check-spike check-qemu check-coverage
check-toolchain:
	@command -v $(CC) >/dev/null 2>&1 || { \
		echo "ERROR : no RISCV GNU toolchain found (looked for $(addsuffix gcc,$(RISCV_PREFIXES)))."; \
		echo "        Install one (macOS : brew install riscv64-elf-gcc) or set RISCV_PREFIX, e.g. make sim RISCV_PREFIX=/opt/riscv/bin/riscv64-unknown-elf-"; \
		exit 1; }

check-spike:
	@command -v $(SPIKE) >/dev/null 2>&1 || { \
		echo "ERROR : spike not found (looked for $(SPIKE))."; \
		echo "        Install it (macOS : brew tap riscv-software-src/riscv && brew install riscv-isa-sim) or set SPIKE, e.g. make sim SPIKE=/opt/riscv/bin/spike"; \
		exit 1; }

check-qemu:
	@command -v $(QEMU) >/dev/null 2>&1 || { \
		echo "ERROR : QEMU not found (looked for $(QEMU))."; \
		echo "        Install it (macOS : brew install qemu) or set QEMU, e.g. make sim SIM=qemu QEMU=/opt/qemu/bin/qemu-system-riscv64"; \
		exit 1; }

check-coverage:
	@command -v $(COVERAGE) >/dev/null 2>&1 || { \
		echo "ERROR : $(COVERAGE) not found."; \
		echo "        Install the development build (pip install .[dev]) or activate its virtual environment (source venv/bin/activate)"; \
		exit 1; }

$(TEST).elf: $(SRCS) $(COMMON)crt0.S $(COMMON)link.ld | check-toolchain
	$(CC) $(CFLAGS) -o $@ $(COMMON)crt0.S $(SRCS)

ifeq ($(SIM),qemu)
# QEMU logs a translation block, so has one instruction to a block (one-insn-per-tb) which is not
# chained to the next (nochain). The spike machine of QEMU has the memory and the host interface
# (tohost) of spike, so runs the same elf
# -d exec,int logs every instruction executed, and every trap taken : hart and pc
# cpu,fpu adds the privilege mode, registers and CSRs before each. The coverage of values, modes
# and exceptions needs them
# thread=single runs the harts in turn, so that what each logs is not mixed with what the others log
# The cpu has the extensions the test is compiled for (QEMU_CPU), as spike is given them (ISA)
$(LOG): $(TEST).elf | check-qemu
	$(QEMU) -M spike -cpu $(QEMU_CPU) -smp $(HARTS) -nographic -bios $< \
		-accel tcg,one-insn-per-tb=on,thread=single -d exec,cpu,fpu,int,nochain -D $@ $(QEMU_FLAGS) \
		|| { mv $@ $@.failed; echo "ERROR : $(TEST) failed on QEMU (log : $@.failed)"; exit 1; }
else
# -l logs every instruction executed : core, pc and encoding
# --log-commits adds what each did : privilege mode, register, CSR and memory writes. The coverage
# of values, modes and exceptions needs it
$(LOG): $(TEST).elf | check-spike
	$(SPIKE) -l --log-commits --log=$@ --isa=$(ISA) -p$(HARTS) $(SPIKE_FLAGS) $<
endif

$(OUTPUT)/coverage.json: $(TEST).elf $(LOG) $(wildcard $(addsuffix /*.py,$(PACKAGES))) $(wildcard $(EXCLUDE)) | check-coverage
	$(COVERAGE) --elf $(TEST).elf --trace $(LOG) --output $(OUTPUT) \
		$(if $(EXTENSIONS),--extensions $(EXTENSIONS)) $(if $(PACKAGES),--packages $(PACKAGES)) $(if $(EXCLUDE),--exclude $(EXCLUDE)) $(COVERAGE_FLAGS)

clean::
	rm -rf $(TEST).elf $(TEST).log $(TEST).qemu.log $(TEST).qemu.log.failed $(OUTPUT) output output_qemu
