# Floating point in integer registers
#
# A directed test of Zfinx, Zdinx and Zhinx : every instruction, on the integer registers, with
# pairs of values of each class in single, double and half precision, each rounding mode, and the
# conversions. See the coverage plan in the documentation.
#
# The processor has no F : QEMU is told so, as its cpu has F, D and Zfa otherwise.

MARCH    := rv64imac_zicsr_zfinx_zdinx_zhinx
MABI     := lp64
QEMU_CPU := rv64,h=false,f=false,d=false,zfa=false,zfinx=true,zdinx=true,zhinx=true

include ../common/common.mk
