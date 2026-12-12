# Run every example
#
#   make -j 8 sim
#   make -j 8 clean

EXAMPLES := $(patsubst %/Makefile,%,$(wildcard */Makefile))

.PHONY: sim clean

sim: $(EXAMPLES:%=sim-%)

clean: $(EXAMPLES:%=clean-%)

sim-%:
	$(MAKE) -C $* sim

clean-%:
	$(MAKE) -C $* clean
