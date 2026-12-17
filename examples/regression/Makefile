# A regression : coverage merged over several tests
#
# Each test is run on its own, giving output/<test>/coverage.json. Two reports are made of them
# together:
#
#   html/index.html   avl-riscv-coverage-report : the hierarchy of the coverage, of all the tests
#                     merged and of each test alone (chosen at the top of the page)
#   rank/index.html   avl-coverage-analysis --merge --rank : the order of tests which reaches the
#                     merged coverage soonest, and the tests which add nothing
#
# No test covers much of the I extension on its own; the merged coverage is that of all three,
# which expected.txt checks.

TESTS := arith logic memory

include ../common/held.mk

.PHONY: sim clean
.DEFAULT_GOAL := sim

sim: html/index.html

# One run of the common flow for each test, without its own html report
coverage/%.json: %.S
	$(call held,$(MAKE) -f ../common/common.mk TEST=$* SRCS=$*.S OUTPUT=output/$* COVERAGE_FLAGS=--verbose EXPECTED= sim)
	mkdir -p coverage
	cp output/$*/coverage.json $@
	cp output/$*/coverage.descriptions coverage/$*.descriptions

html/index.html: $(TESTS:%=coverage/%.json)
	avl-riscv-coverage-report coverage --output html --title "Regression coverage"
	avl-coverage-analysis --path coverage --output rank --merge --rank
	python3 ../common/check.py expected.txt $^

clean:
	rm -rf $(TESTS:%=%.elf) $(TESTS:%=%.log) output coverage html rank
