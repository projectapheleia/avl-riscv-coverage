# Cache block coverage
#
# A directed test of Zicbom and Zicboz : each cache block instruction on the first, a middle and
# the last byte of a block, where there is no memory, and from supervisor and user mode with each
# setting of the enables in menvcfg and senvcfg - which make an instruction illegal, or make
# cbo.inval a flush.
#
# Supervisor and user mode are added with --extensions S, as an elf file does not record the
# privilege modes.

MARCH := rv64gc_zicbom_zicboz
EXTENSIONS := S

include ../common/common.mk
