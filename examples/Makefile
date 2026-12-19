# Run every example
#
#   make -j 8 sim
#   make -j 8 clean
#
# Each example prints one line, "<example>: PASSED", or if it fails "<example>: FAILED" and all its
# output (common/held.mk). Run in parallel, the lines of examples running together are not mixed.
# Every example is run, whatever the others do, then the number run and passed, and those which
# failed. make sim fails if any did.

include common/held.mk

EXAMPLES := $(patsubst %/Makefile,%,$(wildcard */Makefile))

# The word each example printed, one file each, until the summary
RESULTS := .results

.PHONY: sim clean results

sim: $(EXAMPLES:%=sim-%)
	@run=$$(ls $(RESULTS) | wc -l | tr -d ' ') ; \
	failed=$$(grep -l FAILED $(RESULTS)/* 2>/dev/null | xargs -n 1 basename 2>/dev/null | sort | tr '\n' ' ' | sed 's/ $$//') ; \
	count=$$(echo $$failed | wc -w | tr -d ' ') ; \
	rm -rf $(RESULTS) ; \
	echo "" ; \
	if [ $$count = 0 ] ; then echo "$$run examples run : $$run passed" ; \
	else echo "$$run examples run : $$((run - count)) passed, $$count failed ($$failed)" ; exit 1 ; fi

# Emptied once, before the first example
results:
	@rm -rf $(RESULTS) ; mkdir -p $(RESULTS)

clean: $(EXAMPLES:%=clean-%)

sim-%: | results
	$(call recorded,$*,$(MAKE) -C $* sim,$(RESULTS)/$*)

clean-%:
	$(call result,$*,cleaned,$(MAKE) -C $* clean)
