# Scalar cryptography coverage, RV32
#
# A directed test of the scalar cryptography extensions on RV32, where they differ from RV64 :
# AES works on one byte at a time, a doubleword of SHA-512 is held in two registers, and Zbkb
# has zip and unzip. See the coverage plan in the documentation.

MARCH := rv32gc_zk_zks
MABI  := ilp32d

include ../common/common.mk
