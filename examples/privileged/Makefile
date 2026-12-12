# Privileged instructions
#
# An elf file records the extensions the compiler was given, not the privileged architecture
# of the processor. The machine mode instructions (mret, wfi) are always covered; supervisor
# mode is added with --extensions S. Without it sret and sfence.vma are not instructions of
# the ISA : they are reported as not decoded, and have no bins.
#
# The csr coverpoint of operands.csrrw / csrrs / csrrc shows which privilege levels of CSR
# were accessed.

EXTENSIONS := S

include ../common/common.mk
