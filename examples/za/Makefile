# Atomics beyond A
#
# A directed test of Zabha, Zacas, Zalasr and Zawrs : every operation of a byte and a halfword with
# each value, ordering and register, compare-and-swap of each width (a register pair for amocas.q)
# swapping and not, the loads with acquire and stores with release, and the wait on a reservation
# from machine and user mode. See the ISA coverage plan in the documentation.
#
# gcc has no Zalasr : its instructions are written as .insn, and it is given to spike, QEMU and the
# coverage apart from MARCH. User mode is given with --extensions.

MARCH      := rv64gc_zabha_zacas_zawrs
ISA        := rv64gc_zabha_zacas_zawrs_zalasr
QEMU_CPU   := rv64,h=false,zabha=true,zacas=true,zawrs=true,zalasr=true
EXTENSIONS := U ZALASR

include ../common/common.mk
