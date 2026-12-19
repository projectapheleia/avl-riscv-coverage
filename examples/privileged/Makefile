# Privileged instructions
#
# An elf file records the extensions the compiler was given, not the privileged architecture
# of the processor. The machine mode instructions (mret, wfi) are always covered; supervisor
# mode is added with --extensions S. Without it sret and sfence.vma are not instructions of
# the ISA : they are reported as not decoded, and have no bins.
#
# mret is made once with an interrupt pending, taken as soon as it returns : the next instruction is
# then not in the mode returned to, and the transition is not counted.
#
# The modes come from the commit log : the machine_mode and supervisor_mode coverpoints of
# ISA/<extension>/instructions show what was executed in each mode, ISA/Machine/trap_return where mret and sret returned to, and ISA/Zicsr which
# privilege levels of CSR were accessed from which mode.

EXTENSIONS := S

include ../common/common.mk
