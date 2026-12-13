# Coverage closure : from a coverage report to the test which completes it
#
# A test never covers everything. avl-riscv-coverage-generate reads the coverage of the tests which
# have been run, and writes a test with a snippet of assembly for each bin they missed :
#
#   output/first      The coverage of a compiled C program (that of the basic example). It executes
#                     a fifth of the instructions, and few of their operands
#   closure.S         The test generated from it : one snippet for each bin which was not hit
#   missing.txt       The bins with no snippet, and why : no operands give the result (slt is never
#                     -1), or there is no generator for the covergroup (the CSR and memory coverage)
#   output/closure    The coverage of closure.S
#   html/index.html   The coverage of the two merged
#
# expected.txt checks the merged coverage : every instruction has been executed in every mode, and
# every operand of every instruction has taken every value.
#
# Supervisor and user mode are given with --extensions, as an elf file does not record them. The
# generator needs neither the elf file nor the trace : the ISA and the modes are read from the report.

EXTENSIONS := S

.PHONY: sim clean
.DEFAULT_GOAL := sim

sim: html/index.html

# One run of the common flow for each test, without its own html report
output/first/coverage.json: ../basic/main.c
	$(MAKE) -f ../common/common.mk TEST=first SRCS=../basic/main.c OUTPUT=output/first EXTENSIONS="$(EXTENSIONS)" COVERAGE_FLAGS=--verbose EXPECTED= sim

closure.S: output/first/coverage.json
	avl-riscv-coverage-generate $< --output $@ --missing missing.txt

output/closure/coverage.json: closure.S
	$(MAKE) -f ../common/common.mk TEST=closure SRCS=closure.S OUTPUT=output/closure EXTENSIONS="$(EXTENSIONS)" COVERAGE_FLAGS=--verbose EXPECTED= sim

html/index.html: output/first/coverage.json output/closure/coverage.json
	mkdir -p coverage
	cp output/first/coverage.json coverage/first.json
	cp output/first/coverage.descriptions coverage/first.descriptions
	cp output/closure/coverage.json coverage/closure.json
	cp output/closure/coverage.descriptions coverage/closure.descriptions
	avl-riscv-coverage-report coverage --output html --title "Coverage closure"
	python3 ../common/check.py expected.txt $^

clean:
	rm -rf first.elf first.log closure.elf closure.log closure.S missing.txt output coverage html
