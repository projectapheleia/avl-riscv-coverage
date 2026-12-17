# Floating point class crosses : a directed test
#
# Each format has a table with a value of each class, and for half and single precision a value
# which is not NaN boxed. Every pair (i, j) of its entries is loaded as fs1 and fs2, with entry
# (i + j) mod n as fs3, and every crossed instruction is executed on them. As j runs through the
# table for each i, so does (i + j) mod n : fs1 and fs3, and fs2 and fs3, also meet every pair.
#
# None of the instructions traps : any trap reaches the trap handler of the startup code, and fails
# the test.

    .data
    .balign 8

# In the order of the classes of fclass, each as the 64 bits of a register : a narrower value is
# NaN boxed
doubles:
    .dword  0xfff0000000000000      # -inf
    .dword  0xbff0000000000000      # -1.0
    .dword  0x8000000000000001      # The negative subnormal nearest zero
    .dword  0x8000000000000000      # -0.0
    .dword  0x0000000000000000      # +0.0
    .dword  0x0000000000000001      # The positive subnormal nearest zero
    .dword  0x3ff0000000000000      # 1.0
    .dword  0x7ff0000000000000      # +inf
    .dword  0x7ff0000000000001      # Signaling NaN
    .dword  0x7ff8000000000000      # Quiet NaN
doubles_end:

singles:
    .dword  0xffffffffff800000
    .dword  0xffffffffbf800000
    .dword  0xffffffff80000001
    .dword  0xffffffff80000000
    .dword  0xffffffff00000000
    .dword  0xffffffff00000001
    .dword  0xffffffff3f800000
    .dword  0xffffffff7f800000
    .dword  0xffffffff7f800001
    .dword  0xffffffff7fc00000
    .dword  0x000000003f800000      # 1.0 not NaN boxed : the canonical NaN
singles_end:

halves:
    .dword  0xfffffffffffffc00
    .dword  0xffffffffffffbc00
    .dword  0xffffffffffff8001
    .dword  0xffffffffffff8000
    .dword  0xffffffffffff0000
    .dword  0xffffffffffff0001
    .dword  0xffffffffffff3c00
    .dword  0xffffffffffff7c00
    .dword  0xffffffffffff7c01
    .dword  0xffffffffffff7e00
    .dword  0x0000000000003c00      # 1.0 not NaN boxed : the canonical NaN
halves_end:

    .text

# Every pair of the entries of a table, through every crossed instruction of format f
.macro  crosses f, table, end
    la      s0, \table
    la      s3, \end
    sub     s3, s3, s0                  # Size of the table
    li      s1, 0                       # Offset of entry i
1:  li      s2, 0                       # Offset of entry j
2:  add     t0, s1, s2                  # Offset of entry (i + j) mod n
    blt     t0, s3, 3f
    sub     t0, t0, s3
3:  add     t1, s0, s1
    fld     fa0, 0(t1)
    add     t1, s0, s2
    fld     fa1, 0(t1)
    add     t1, s0, t0
    fld     fa2, 0(t1)

    fadd.\f     fa3, fa0, fa1
    fsub.\f     fa3, fa0, fa1
    fmul.\f     fa3, fa0, fa1
    fdiv.\f     fa3, fa0, fa1
    fmin.\f     fa3, fa0, fa1
    fmax.\f     fa3, fa0, fa1
    fmadd.\f    fa3, fa0, fa1, fa2
    fmsub.\f    fa3, fa0, fa1, fa2
    fnmadd.\f   fa3, fa0, fa1, fa2
    fnmsub.\f   fa3, fa0, fa1, fa2
    feq.\f      a0, fa0, fa1
    flt.\f      a0, fa0, fa1
    fle.\f      a0, fa0, fa1
    fminm.\f    fa3, fa0, fa1
    fmaxm.\f    fa3, fa0, fa1
    fleq.\f     a0, fa0, fa1
    fltq.\f     a0, fa0, fa1

    addi    s2, s2, 8
    blt     s2, s3, 2b
    addi    s1, s1, 8
    blt     s1, s3, 1b
.endm

    .globl  main
main:
    crosses d, doubles, doubles_end
    crosses s, singles, singles_end
    crosses h, halves, halves_end
    li      a0, 0
    ret
