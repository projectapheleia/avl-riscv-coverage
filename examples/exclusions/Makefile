# Exclusions : the bins a test cannot hit, left out of the coverage
#
# A misaligned load is trapped by spike and made by QEMU, so each leaves bins out of reach that the
# other hits. QEMU does not log the vector CSRs : a read of one still gives its fields, but the
# rounding mode of a fixed point instruction is not known. Nor is it on spike before vxrm is written,
# as its value from reset is not specified. The test is run with the exclusions provided for its simulator (spike, or qemu with
# make sim SIM=qemu), and those of the processor (exclusions.txt). Its coverage is whole on either,
# which it could be on neither without them.
#
#   output/coverage.json       The coverage, without the bins excluded
#   output/coverage.excluded   The bins excluded, each with its reason
#   output/html/index.html     The report : each covergroup lists the bins it excluded

EXCLUDE = $(SIMULATOR) exclusions.txt

# With V : a vector configuration read back, and the fixed point rounding mode, which QEMU does not log
MARCH := rv64gcv

# What both simulators hold, and what each does
EXPECTED = $(wildcard expected.txt expected_$(SIMULATOR).txt)

include ../common/common.mk
