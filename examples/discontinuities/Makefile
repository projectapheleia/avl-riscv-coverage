# Discontinuities
#
# A directed test of the discontinuity coverage : every kind of transfer of control is made, near
# and far, forwards and backwards; one transfer is made straight after another; the branches are
# taken and not taken in every pattern; and traps are taken between every pair of modes, after a
# store, a CSR instruction, a trap return and wfi, to a handler which cannot be fetched, and are
# returned from to the same instruction, the next and another. See the discontinuity coverage plan
# in the documentation.
#
# Supervisor mode is not recorded in an elf file, so is given with --extensions (S implies user
# mode).

EXTENSIONS := S

include ../common/common.mk
