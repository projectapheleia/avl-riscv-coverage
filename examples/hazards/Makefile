# Hazards
#
# A directed test of the hazard coverage : an instruction using a register, memory or a CSR
# which the instruction executed before it used. Every type of instruction is put before every
# other, for each operand, then again with a jump, a taken branch, a trap and a trap return
# between the two, and with an instruction which those stop being executed. See the hazard
# coverage plan in the documentation.
#
# Accesses which overlap only in part must be misaligned. Spike makes a misaligned access, and
# does not trap on it, for a processor with Zicclsm.

ISA := rv64gc_zicclsm

include ../common/common.mk
