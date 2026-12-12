# An RV32 program
#
# The base is read from the elf, so the coverage is that of RV32 : there are no addiw / c.addiw
# bins, c.jal is an instruction, and the shift amount operand (shamtw) has 32 bins not 64.
#
# test.S closes the operand coverage of slli, srli and srai by executing every shift amount.

MARCH := rv32imc_zicsr
MABI  := ilp32

include ../common/common.mk
