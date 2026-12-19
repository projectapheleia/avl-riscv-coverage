# Two-stage translation
#
# A directed test of the translation of the addresses of a guest (Memory/Translation/two_stage and
# Memory/Translation/cross/two_stage) : the first stage, of the guest (vsatp), and the second, of the
# hypervisor (hgatp), with every scheme of each; a leaf at each level of each, against fetches, loads,
# stores and hlvx from VS and VU; the permissions, U bit, MXR, and accessed and dirty bits of each stage,
# with and without Svadu, and the store which sets A and D refused, by the second stage and by PMP; hlvx
# against PMP, which must permit both reading and executing; every reason for a page fault and a guest
# page fault, at each level; a guest page fault of an entry of the first stage; and a guest physical
# address beyond a virtual one. See the memory coverage plan in the documentation.
#
# Supervisor mode, the hypervisor extension and Svadu are not recorded in an elf file, so they are
# given with --extensions. Spike is given Svadu in its ISA string.

EXTENSIONS := S H SVADU
MARCH      := rv64gch
ISA        := rv64gch_svadu

# QEMU does not take a test into a guest : it loops, as with the hypervisor example
ifeq ($(SIM)$(filter-out clean,$(or $(MAKECMDGOALS),sim)),qemusim)
$(error The two_stage example is not run on QEMU : the test does not end, and its log fills the disk)
endif

include ../common/common.mk
