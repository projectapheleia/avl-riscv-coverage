# The hypervisor extension
#
# A directed test of the hypervisor coverage : the hypervisor loads, stores and fences in each
# of the five modes (M, HS, U, VS, VU); each exception of an access made as a guest, with both
# stages of address translation on; every trap return between the modes; the instructions a
# hypervisor traps from its guest; and an environment call handled in M, HS and VS. See the
# hypervisor coverage plan in the documentation.
#
# Supervisor mode and the hypervisor extension are not recorded in an elf file, so they are given
# with --extensions.

EXTENSIONS := S H
MARCH      := rv64gch
ISA        := rv64gch

include ../common/common.mk
