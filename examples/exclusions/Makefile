# Exclusions : the bins a test cannot hit, left out of the coverage
#
# A misaligned load is trapped by spike and made by QEMU, so each leaves bins out of reach that the
# other hits. The test is run with the exclusions provided for its simulator (spike, or qemu with
# make sim SIM=qemu), and those of the processor (exclusions.txt). Its coverage is whole on either,
# which it could be on neither without them.
#
#   output/coverage.json       The coverage, without the bins excluded
#   output/coverage.excluded   The bins excluded, each with its reason
#   output/html/index.html     The report : each covergroup lists the bins it excluded

EXCLUDE = $(SIMULATOR) exclusions.txt

include ../common/common.mk
