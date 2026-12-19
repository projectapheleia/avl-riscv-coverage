# The hypervisor extension
#
# A directed test of the hypervisor coverage : the hypervisor loads, stores and fences in each
# of the five modes (M, HS, U, VS, VU); each exception of an access made as a guest, with both
# stages of address translation on; every trap return between the modes; the instructions a
# hypervisor traps from its guest; an environment call handled in M, HS and VS, and one to VS whose
# handler traps to M before it runs; and the cache block operations of a guest : disabled by each of
# menvcfg, henvcfg and senvcfg, and with cbo.inval made a flush by henvcfg and by senvcfg. See the
# hypervisor coverage plan in the documentation.
#
# Supervisor mode and the hypervisor extension are not recorded in an elf file, so they are given
# with --extensions.

EXTENSIONS := S H
MARCH      := rv64gch_zicbom_zicboz
ISA        := rv64gch_zicbom_zicboz

# QEMU does not take the test into the guest : it loops, and the log of QEMU grows without end
ifeq ($(SIM)$(filter-out clean,$(or $(MAKECMDGOALS),sim)),qemusim)
$(error The hypervisor example is not run on QEMU : the test does not end, and its log fills the disk)
endif

include ../common/common.mk
