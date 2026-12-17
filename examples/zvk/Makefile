# Vector cryptography
#
# A directed test of Zvkg, Zvkned, Zvknhb, Zvksed and Zvksh : each instruction with a register group
# which holds one element group exactly and several, with vl and vstart of whole groups and not, a
# register group too small and a SEW not allowed - all but the first illegal - and each class of
# round number. See the ISA coverage plan in the documentation.
#
# The vector registers are not read from the log of QEMU : the test is run on spike, with its VLEN of
# 128 bits.

MARCH := rv64gcv_zvkg_zvkned_zvknhb_zvksed_zvksh

include ../common/common.mk
