# Extensions beyond RV64GC
#
# The extensions are those the elf was compiled for, so naming them in MARCH is all that is
# needed : ISA gains Zba, Zbb, Zbs and Zicond levels, each with the instructions
# executed and an operands group for each instruction.
#
# Remove an extension from MARCH and its instructions no longer assemble; they are also no
# longer part of the coverage.

MARCH := rv64gc_zba_zbb_zbs_zicond

include ../common/common.mk
