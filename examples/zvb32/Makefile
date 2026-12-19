# Vector bit manipulation, RV32
#
# The directed test of the zvb example, on RV32 : a register is 32 bits, narrower than an element of
# 64 bits, so the scalar of the carry-less multiply (vclmul.vx, vclmulh.vx) is sign extended to SEW.
# Its extremes are covered at the width of the register, as those of the V instructions are. See the
# ISA coverage plan in the documentation.

MARCH := rv32gcv_zvbb_zvbc
MABI  := ilp32d
SRCS  := ../zvb/test.S

include ../common/common.mk
