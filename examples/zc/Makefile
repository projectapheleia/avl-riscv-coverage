# Code size reduction coverage
#
# A directed test of Zcb, Zcmp and Zcmt : the short loads, stores and extensions, a push and pop
# of every list of registers with every amount of extra stack, the two-register moves, and jumps
# and calls through a table, with the faults each can raise.
#
# Zcmp and Zcmt take the encodings of the compressed double precision loads and stores, so the
# program has no D. c.zext.h and the sign extensions need Zbb, c.zext.w needs Zba and c.mul M.

MARCH := rv64imac_zicsr_zba_zbb_zcb_zcmp_zcmt
MABI  := lp64

include ../common/common.mk
