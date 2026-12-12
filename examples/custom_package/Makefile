# Adding coverage
#
# Every python file in a --packages directory is loaded after the elf has been parsed, in
# addition to the coverage provided with the tool. The two packages here use what a trace
# element knows beyond its own instruction:
#
#   packages/_branch.py       Was each conditional branch taken and not taken, forwards and backwards
#                             (the next instruction executed)
#   packages/_dependency.py   Did an instruction use the register written by the instruction
#                             before it (the previous instruction executed)

PACKAGES := packages

include ../common/common.mk
