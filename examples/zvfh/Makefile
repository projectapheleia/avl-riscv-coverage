# Half precision vectors
#
# The directed test of the vector example, run on a processor which also has Zvfh : the floating
# point instructions it runs with elements of 16 bits, illegal there, are legal here, and are
# covered at half precision. Compiled with Zvfh the test uses half precision values and scalars
# at that width, and ends with a half precision sum whose result it checks : spike exits with
# an error if it is wrong. See the vector coverage plan in the documentation.
#
# Zvfh is recorded in the elf file, so it needs no --extensions.

MARCH := rv64gcv_zfh_zvfh
SRCS  := ../vector/test.S

include ../common/common.mk
