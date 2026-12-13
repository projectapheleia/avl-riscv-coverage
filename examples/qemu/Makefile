# The default flow, run on QEMU in place of spike
#
# SIM := qemu is all that changes : the program is that of the basic example, and so is what its
# coverage must be (expected.txt). The elf is run on the spike machine of QEMU, which has the memory
# map and the host interface (tohost) of spike, with the logging the coverage needs (common.mk) :
#
#   qemu-system-riscv64 -M spike -cpu rv64,h=false -smp 1 -nographic -bios qemu.elf \
#       -accel tcg,one-insn-per-tb=on,thread=single -d exec,cpu,fpu,int,nochain -D qemu.qemu.log
#
# The report is output_qemu/html/index.html.
#
# avl-riscv-coverage tells which simulator wrote a trace from the trace (or is told, with
# --simulator). Most of the other examples can be run this way (make sim SIM=qemu) : README.md says which

SIM  := qemu
SRCS := ../basic/main.c

include ../common/common.mk
