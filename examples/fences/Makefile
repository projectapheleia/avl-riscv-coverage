# Fences
#
# A directed test of Svinval and Zifencei : sinval.vma, sfence.w.inval and sfence.inval.ir from each
# mode, with each scope, inside and outside the sequence they are used in, and where they are
# illegal; and fence.i from each mode, before and after a store changes an instruction which is
# then executed. See the ISA coverage plan in the documentation.
#
# Supervisor mode is not recorded in an elf file, so is given with --extensions.

MARCH      := rv64gc_svinval
EXTENSIONS := S

include ../common/common.mk
