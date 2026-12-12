# Using the library from python
#
# report.py does not collect coverage. It uses the same parsed elf and trace to answer
# questions about the program : which of its code was never executed, which instructions
# it relies on, and how much of each extension the compiler used at all.
#
# The program is that of the basic example.

SRCS       := ../basic/main.c
SIM_TARGET := report

include ../common/common.mk

.PHONY: report
report: $(TEST).elf $(TEST).log
	python3 report.py --elf $(TEST).elf --trace $(TEST).log
