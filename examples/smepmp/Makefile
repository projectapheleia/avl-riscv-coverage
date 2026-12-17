# Smepmp
#
# A directed test of the PMP coverage with Smepmp : each of the 16 settings of L, R, W and X of an
# entry while mseccfg.MML is set, read, written and executed from machine and supervisor mode, and
# memory which no entry matches with MML, MMWP and both set. MML and MMWP cannot be cleared once
# set, so hart 0 sets MML then MMWP, and hart 1 sets MMWP alone. See the memory coverage plan in the
# documentation.
#
# Supervisor mode is not recorded in an elf file, so is given with --extensions.

MARCH      := rv64gc_smepmp
HARTS      := 2
EXTENSIONS := S SMEPMP

include ../common/common.mk
