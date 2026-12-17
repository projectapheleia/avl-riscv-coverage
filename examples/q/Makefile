# Quad precision
#
# A directed test of Q : every instruction, with pairs of quad precision values of each class, each
# rounding mode, the conversions to and from the other formats and integers, and the loads and
# stores. See the coverage plan in the documentation.
#
# gcc has no Q : the instructions are written as .insn, and Q is given to spike and to the coverage
# apart from MARCH. QEMU has no Q : the test is run on spike.

MARCH      := rv64gc
ISA        := rv64gqc
EXTENSIONS := Q

include ../common/common.mk
