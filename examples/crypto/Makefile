# Scalar cryptography coverage, RV64
#
# A directed test of the scalar cryptography extensions on RV64 : the bit manipulation of Zbkb
# and Zbkx, AES (Zkne, Zknd), SHA-2 (Zknh), SM4 (Zksed) and SM3 (Zksh), and the entropy source
# of Zkr. It ends with AES-128 of the example of FIPS-197, so the instructions are also used as
# a cipher uses them. See the coverage plan in the documentation.

MARCH := rv64gc_zk_zks

# User mode is not recorded in the elf file : it is given, for the permission of the entropy source
EXTENSIONS := U

include ../common/common.mk
