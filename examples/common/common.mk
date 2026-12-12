# Common rules for the examples : compile, run on spike, collect coverage
#
#   make sim      Build the elf, run it on spike, generate the coverage report and check the
#                 coverage against expected.txt
#   make clean    Remove everything generated
#
# Requires a RISCV GNU toolchain and spike. Override the tools from the command line or the
# environment if yours are named differently, e.g.
#
#   make sim RISCV_PREFIX=riscv-none-elf-

# The first toolchain found on the PATH, unless RISCV_PREFIX is given
RISCV_PREFIXES := riscv64-unknown-elf- riscv64-elf- riscv-none-elf- riscv32-unknown-elf- riscv64-unknown-linux-gnu- riscv64-linux-gnu-
RISCV_PREFIX   ?= $(firstword $(foreach p,$(RISCV_PREFIXES),$(if $(shell command -v $(p)gcc 2>/dev/null),$(p))) $(firstword $(RISCV_PREFIXES)))
CC             := $(RISCV_PREFIX)gcc
SPIKE          ?= spike
SPIKE_FLAGS    ?=
COVERAGE       ?= avl-riscv-coverage

# Test
TEST   ?= $(notdir $(CURDIR))
SRCS   ?= $(wildcard *.S *.c)
OUTPUT ?= output

# Architecture the test is compiled for, and spike models
MARCH ?= rv64gc
MABI  ?= lp64d
ISA   ?= $(MARCH)
HARTS ?= 1

# Coverage options
EXTENSIONS ?=
PACKAGES   ?=
COVERAGE_FLAGS ?= --html --verbose

# What 'make sim' builds
SIM_TARGET ?= $(OUTPUT)/coverage.json

# What the coverage must be : the examples check themselves, and are the tests of the tool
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
.PHONY: check-toolchain check-spike check-coverage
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

check-coverage:
	@command -v $(COVERAGE) >/dev/null 2>&1 || { \
		echo "ERROR : $(COVERAGE) not found."; \
		echo "        Install the development build (pip install .[dev]) or activate its virtual environment (source venv/bin/activate)"; \
		exit 1; }

$(TEST).elf: $(SRCS) $(COMMON)crt0.S $(COMMON)link.ld | check-toolchain
	$(CC) $(CFLAGS) -o $@ $(COMMON)crt0.S $(SRCS)

# -l logs every instruction executed : core, pc and encoding
# --log-commits adds what each did : privilege mode, register, CSR and memory writes. The coverage
# of values, modes and exceptions needs it
$(TEST).log: $(TEST).elf | check-spike
	$(SPIKE) -l --log-commits --log=$@ --isa=$(ISA) -p$(HARTS) $(SPIKE_FLAGS) $<

$(OUTPUT)/coverage.json: $(TEST).elf $(TEST).log $(wildcard $(addsuffix /*.py,$(PACKAGES))) | check-coverage
	$(COVERAGE) --elf $(TEST).elf --trace $(TEST).log --output $(OUTPUT) \
		$(if $(EXTENSIONS),--extensions $(EXTENSIONS)) $(if $(PACKAGES),--packages $(PACKAGES)) $(COVERAGE_FLAGS)

clean::
	rm -rf $(TEST).elf $(TEST).log $(OUTPUT)
