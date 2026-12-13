# Coverage closure of your own coverage
#
# A generator is to avl-riscv-coverage-generate what a coverage package is to avl-riscv-coverage :
# a python file, in a directory given on the command line. Here the coverage is that of the
# custom_package example, and generators/ has a generator for each of its two covergroups :
#
#   generators/_branch.py       Each conditional branch taken and not taken, forwards and backwards
#   generators/_dependency.py   An instruction which reads the register the one before it wrote
#
# --scope keeps the test to those two covergroups : without it there would also be a snippet for
# each bin of the coverage provided with the tool. The first test is the C program of custom_package.

PACKAGES := ../custom_package/packages
SCOPE    := branch dependency

.PHONY: sim clean
.DEFAULT_GOAL := sim

sim: output/closure/coverage.json
	python3 ../common/check.py expected.txt output/first/coverage.json output/closure/coverage.json

output/first/coverage.json: ../custom_package/main.c
	$(MAKE) -f ../common/common.mk TEST=first SRCS=../custom_package/main.c OUTPUT=output/first PACKAGES=$(PACKAGES) COVERAGE_FLAGS=--verbose EXPECTED= sim

closure.S: output/first/coverage.json $(wildcard generators/*.py)
	avl-riscv-coverage-generate $< --output $@ --generators generators --scope $(SCOPE) --verbose

output/closure/coverage.json: closure.S
	$(MAKE) -f ../common/common.mk TEST=closure SRCS=closure.S OUTPUT=output/closure PACKAGES=$(PACKAGES) COVERAGE_FLAGS=--verbose EXPECTED= sim

clean:
	rm -rf first.elf first.log closure.elf closure.log closure.S output
