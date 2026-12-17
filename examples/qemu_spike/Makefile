# One elf, run on spike and on QEMU : the coverage collected is the same
#
# The log of each simulator has its own parser, and what each parser finds is given to the one
# tracer which builds the trace. So what is collected from an elf and its log does not depend on
# the simulator which wrote the log, which this example checks for three tests, bin by bin and
# hit by hit :
#
#   modes     The test of the privileged example : machine and supervisor mode, a trap, CSRs
#   program   The C program of the basic example : values, loads and stores
#   hazards   The test of the hazards example : every extension of rv64gc, atomics, floating point
#
#   output/<test>/spike   The coverage from the log of spike
#   output/<test>/qemu    The coverage from the log of QEMU, of the same elf
#   html/index.html       The report of all six (chosen at the top of the page)
#
# It is the collection which is checked, not the simulators : they are not the same processor, and
# where they do not execute a test the same way its coverage is not the same. The bins that leaves
# are named, each with its reason, and are not compared : those of the loop every test ends in
# (differences.txt), and those of a test (differences_<test>.txt). Every other bin which is hit must be hit as often from both
# (common/compare.py), or make sim fails.

TESTS := modes program hazards

SRCS_modes   := ../privileged/test.S
SRCS_program := ../basic/main.c
SRCS_hazards := ../hazards/test.S

# spike makes a misaligned access, as QEMU does, if it is told to
ISA_hazards  := rv64gc_zicclsm

EXTENSIONS := S

include ../common/held.mk

.PHONY: sim clean
.DEFAULT_GOAL := sim

sim: html/index.html

# Keep the coverage of each run : make would remove it as an intermediate file
.SECONDARY:

# One run of the common flow for each test on each simulator, without its own html report. The run
# on QEMU follows that on spike, as the two share the elf
output/%/spike/coverage.json: $(SRCS_modes) $(SRCS_program) $(SRCS_hazards)
	$(call held,$(MAKE) -f ../common/common.mk TEST=$* SRCS=$(SRCS_$*) $(if $(ISA_$*),ISA=$(ISA_$*)) SIM=spike OUTPUT=output/$*/spike EXTENSIONS="$(EXTENSIONS)" COVERAGE_FLAGS=--verbose EXPECTED= sim)

output/%/qemu/coverage.json: output/%/spike/coverage.json
	$(call held,$(MAKE) -f ../common/common.mk TEST=$* SRCS=$(SRCS_$*) SIM=qemu OUTPUT=output/$*/qemu EXTENSIONS="$(EXTENSIONS)" COVERAGE_FLAGS=--verbose EXPECTED= sim)

# Fails if a bin is not the same from the two simulators
output/%/compared: output/%/spike/coverage.json output/%/qemu/coverage.json differences.txt $(wildcard differences_*.txt)
	python3 ../common/compare.py differences.txt $(wildcard differences_$*.txt) output/$*/spike/coverage.json output/$*/qemu/coverage.json
	touch $@

html/index.html: $(TESTS:%=output/%/compared)
	mkdir -p coverage
	for t in $(TESTS); do for s in spike qemu; do \
		cp output/$$t/$$s/coverage.json coverage/$${t}_$$s.json; \
		cp output/$$t/$$s/coverage.descriptions coverage/$${t}_$$s.descriptions; \
	done; done
	avl-riscv-coverage-report coverage --output html --title "spike and QEMU"

clean:
	rm -rf $(TESTS:%=%.elf) $(TESTS:%=%.log) $(TESTS:%=%.qemu.log) $(TESTS:%=%.qemu.log.failed) output coverage html
