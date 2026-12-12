# More than one hart
#
# spike -p2 logs the instructions of both harts ("core   0:", "core   1:"). Each is traced
# in its own list (TRACE[0], TRACE[1]) so the previous and next instruction of a trace element
# are always those of the same hart, and the coverage is that of all harts.

HARTS := 2

include ../common/common.mk
