# CSRs
#
# A directed test of the CSR coverage : every CSR is read, written, set and cleared, from each
# mode which can access it, and refused from each which cannot; each exception and interrupt is
# taken, to machine mode and delegated, direct and vectored. See the CSR coverage plan in the
# documentation.
#
# Supervisor mode and the counters are not recorded in an elf file, so are given with --extensions
# (S implies user mode). Spike is given the counters in its ISA string.

EXTENSIONS := S ZICNTR ZIHPM
ISA        := rv64gc_zicntr_zihpm

include ../common/common.mk
