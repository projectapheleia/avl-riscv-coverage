# Zfa coverage
#
# A directed test of the additional floating point instructions, in half, single and double
# precision : every constant, the minimum and maximum of a NaN, rounding to an integer in each
# direction, the modular conversion to a word, and the quiet comparisons.
#
# The program is RV32, where a double is wider than an integer register : Zfa then has the
# instructions which move one in two halves (fmvh.x.d, fmvp.d.x).

MARCH := rv32gc_zfh_zfa
MABI  := ilp32d

include ../common/common.mk
