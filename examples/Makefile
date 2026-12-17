# Run every example
#
#   make -j 8 sim
#   make -j 8 clean
#
# Each example prints one line, "<example>: PASSED", or if it fails "<example>: FAILED" and all its
# output (common/held.mk). Run in parallel, the lines of examples running together are not mixed.

include common/held.mk

EXAMPLES := $(patsubst %/Makefile,%,$(wildcard */Makefile))

.PHONY: sim clean

sim: $(EXAMPLES:%=sim-%)

clean: $(EXAMPLES:%=clean-%)

sim-%:
	$(call result,$*,PASSED,$(MAKE) -C $* sim)

clean-%:
	$(call result,$*,cleaned,$(MAKE) -C $* clean)
