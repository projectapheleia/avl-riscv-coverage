# Toggles
#
# A directed test of the toggle coverage : every bit of every register operand of every type of
# instruction made both 0 and 1, by two values whose bits alternate, 0x5555... and 0xaaaa...
# Each bit is the opposite of its neighbours in both, so two bits shorted together are also seen.
# See the toggle coverage plan in the documentation.
#
# The base of a load or store holds an address, so is given all its bits through address
# translation : machine mode with mstatus.MPRV set translates its loads and stores as supervisor
# mode, through a page at the bottom and a page at the top of the address space. Spike has
# supervisor mode in rv64gc; the coverage does not need it.

include ../common/common.mk
