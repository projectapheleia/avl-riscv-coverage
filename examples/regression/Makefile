# A regression : coverage merged over several tests
#
# Each test is run on its own, giving output/<test>/coverage.json. avl-coverage-analysis then
# reports every coverage.json in a directory together:
#
#   --merge   The coverage of all the tests combined
#   --rank    The order of tests which reaches that coverage soonest, and the tests which add nothing
#
# Open html/index.html. No test covers much of the I extension on its own; the merged coverage is that of all three.

TESTS := arith logic memory

.PHONY: sim clean
.DEFAULT_GOAL := sim

sim: html/index.html

# One run of the common flow for each test, without its own html report
coverage/%.json: %.S
	$(MAKE) -f ../common/common.mk TEST=$* SRCS=$*.S OUTPUT=output/$* COVERAGE_FLAGS=--verbose sim
	mkdir -p coverage
	cp output/$*/coverage.json $@

html/index.html: $(TESTS:%=coverage/%.json)
	avl-coverage-analysis --path coverage --output html --merge --rank

clean:
	rm -rf $(TESTS:%=%.elf) $(TESTS:%=%.log) output coverage html
