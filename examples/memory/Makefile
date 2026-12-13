# Memory protection and translation
#
# A directed test of the memory coverage : every PMP entry is made to match, in each of its ways,
# and to permit and refuse; the same page is reached through each scheme of translation, at each
# size, with each permission, and each reason for a page fault is raised. See the memory coverage
# plan in the documentation.
#
# Supervisor mode is not recorded in an elf file, nor is Svadu (the accessed and dirty bits set by
# the processor), so they are given with --extensions. Spike is given Svadu in its ISA string.

EXTENSIONS := S SVADU
ISA        := rv64gc_svadu

include ../common/common.mk
