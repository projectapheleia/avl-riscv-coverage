# Hazards : a directed test of the hazard coverage plan
#
# Each sequence is two instructions, the second using what the first used - or three, with a
# branch, jump or trap between them, or with an instruction which the branch, jump or trap stops
# being executed. They are built from macros, one for each type of instruction :
#
#   p_<type>     produce : clear a5, then write it. The value is the address of scratch wherever
#                the type allows, so that the instruction after can use it as an address
#   w_<type>     write a5 with some other value
#   r_<type>     read a5 as rs1
#   r2_<type>    read a5 as rs2
#   fp_<type>, fw_<type>, f1_<type>, f2_<type>    the same for fa5, read as fs1 and fs2
#
# A hazard is only counted if the write changes the register, so a register is never written
# with the value it holds : p_ clears first, and w_ writes a value no p_ does.
#
# The only traps are the environment calls of the test, which have their own handlers. Any other
# reaches the trap handler of the startup code, and fails the test.

# The types which write an integer register : all of them, and those which can write an address
#define VALUES    computational, multiply, divide, load, jump, atomic, csr, float_compare, float_convert
#define ADDRESSES computational, multiply, divide, load, atomic, csr, float_convert

# The types which read an integer register as rs1 : any value, and an address
#define READ_VALUE   computational, multiply, divide, branch, csr, float_convert
#define READ_ADDRESS load, store, atomic, float_load, float_store
#define READ_RS2     computational, multiply, divide, branch, store, atomic

# The types which write a floating point register, and which read one as fs1
#define FLOATS    float_load, float_computational, float_divide, float_convert
#define READ_FS1  float_computational, float_divide, float_compare, float_convert
#define READ_FS2  float_store, float_computational, float_divide, float_compare

    .data
    .balign 8
scratch:
    .dword  0, 0
pointer:
    .dword  scratch                             # s2 : the address of scratch
    .dword  0x123456789                         #      and something else
doubles:
    .double 1.5, 2.5, 3.0                       # s5
    .dword  0x7ff8000000000000                  # Quiet NaN

    .text
    .option norvc

    #-----------------------------------------------------------------------------------------
    # Write a5 : clear it, then the address of scratch
    #-----------------------------------------------------------------------------------------
    .macro  p_computational
    li      a5, 0
    addi    a5, s0, 0
    .endm
    .macro  p_multiply
    li      a5, 0
    mul     a5, s0, s1
    .endm
    .macro  p_divide
    li      a5, 0
    div     a5, s0, s1
    .endm
    .macro  p_load
    li      a5, 0
    ld      a5, 0(s2)
    .endm
    .macro  p_jump                              # Its own address + 4 : not the address of scratch
    li      a5, 0
    jal     a5, .+4
    .endm
    .macro  p_atomic
    li      a5, 0
    lr.d    a5, (s2)
    .endm
    .macro  p_csr
    li      a5, 0
    csrr    a5, mscratch
    .endm
    .macro  p_float_compare                     # 1 : not the address of scratch
    li      a5, 0
    feq.d   a5, fs0, fs0
    .endm
    .macro  p_float_convert
    li      a5, 0
    fmv.x.d a5, fs0
    .endm

    #-----------------------------------------------------------------------------------------
    # Write a5 with a value none of the above writes
    #-----------------------------------------------------------------------------------------
    .macro  w_computational
    addi    a5, s0, 8
    .endm
    .macro  w_multiply
    mul     a5, s0, s4
    .endm
    .macro  w_divide
    div     a5, s0, s4
    .endm
    .macro  w_load
    ld      a5, 8(s2)
    .endm
    .macro  w_jump
    jal     a5, .+4
    .endm
    .macro  w_atomic
    lr.d    a5, (s3)
    .endm
    .macro  w_csr
    csrr    a5, mtvec
    .endm
    .macro  w_float_compare                     # 0
    flt.d   a5, fs0, fs0
    .endm
    .macro  w_float_convert                     # 3
    fmv.x.d a5, fs1
    .endm

    #-----------------------------------------------------------------------------------------
    # Read a5 as rs1
    #-----------------------------------------------------------------------------------------
    .macro  r_computational
    add     a4, a5, s1
    .endm
    .macro  r_multiply
    mul     a4, a5, s1
    .endm
    .macro  r_divide
    div     a4, a5, s1
    .endm
    .macro  r_branch
    beq     a5, s1, .+4
    .endm
    .macro  r_csr
    csrw    mtval, a5
    .endm
    .macro  r_float_convert
    fmv.d.x fa3, a5
    .endm
    # As an address
    .macro  r_load
    ld      a4, 0(a5)
    .endm
    .macro  r_store
    sd      s1, 0(a5)
    .endm
    .macro  r_atomic
    amoadd.d a4, s1, (a5)
    .endm
    .macro  r_float_load
    fld     fa3, 0(a5)
    .endm
    .macro  r_float_store
    fsd     fa4, 0(a5)
    .endm
    .macro  r_jump                              # Needs the address of code : makes its own
    auipc   a5, 0
    jalr    zero, 8(a5)
    .endm

    #-----------------------------------------------------------------------------------------
    # Read a5 as rs2
    #-----------------------------------------------------------------------------------------
    .macro  r2_computational
    add     a4, s1, a5
    .endm
    .macro  r2_multiply
    mul     a4, s1, a5
    .endm
    .macro  r2_divide
    div     a4, s1, a5
    .endm
    .macro  r2_branch
    beq     s1, a5, .+4
    .endm
    .macro  r2_store
    sd      a5, 0(s0)
    .endm
    .macro  r2_atomic
    amoswap.d a4, a5, (s0)
    .endm

    #-----------------------------------------------------------------------------------------
    # Write fa5 : clear it, then a value. Write it with another. Read it as fs1 and fs2
    #-----------------------------------------------------------------------------------------
    .macro  fp_float_load                       # 1.5
    fmv.d.x fa5, zero
    fld     fa5, 0(s5)
    .endm
    .macro  fp_float_computational              # 6.0
    fmv.d.x fa5, zero
    fadd.d  fa5, fa4, fa4
    .endm
    .macro  fp_float_divide                     # The square root of 3
    fmv.d.x fa5, zero
    fsqrt.d fa5, fa4
    .endm
    .macro  fp_float_convert                    # The bits of 1
    fmv.d.x fa5, zero
    fmv.d.x fa5, s1
    .endm

    .macro  fw_float_load                       # 2.5
    fld     fa5, 8(s5)
    .endm
    .macro  fw_float_computational              # 9.0
    fmul.d  fa5, fa4, fa4
    .endm
    .macro  fw_float_divide                     # Infinity
    fdiv.d  fa5, fa4, fs1
    .endm
    .macro  fw_float_convert                    # The bits of the address of scratch
    fmv.d.x fa5, s0
    .endm

    .macro  f1_float_computational
    fadd.d  fa3, fa5, fa4
    .endm
    .macro  f1_float_divide
    fdiv.d  fa3, fa5, fa4
    .endm
    .macro  f1_float_compare
    feq.d   a4, fa5, fa4
    .endm
    .macro  f1_float_convert
    fmv.x.d a4, fa5
    .endm

    .macro  f2_float_store
    fsd     fa5, 0(s0)
    .endm
    .macro  f2_float_computational
    fadd.d  fa3, fa4, fa5
    .endm
    .macro  f2_float_divide
    fdiv.d  fa3, fa4, fa5
    .endm
    .macro  f2_float_compare
    feq.d   a4, fa4, fa5
    .endm

    #-----------------------------------------------------------------------------------------
    # The instruction between : a taken branch, which skips an instruction
    #-----------------------------------------------------------------------------------------
    .macro  taken
    beq     zero, zero, .+8
    nop
    .endm

    # Take the next trap in a handler
    .macro  handler name
    la      t0, \name
    csrw    mtvec, t0
    .endm

    # The end of a handler : return to the instruction after the environment call. The last
    # instruction before the mret is that of the handler which uses this
    .macro  resume
    csrr    t0, mepc
    addi    t0, t0, 4
    csrw    mepc, t0
    .endm

    .globl  main
main:
    mv      s11, ra

    la      s0, scratch                         # s0 : address of scratch
    li      s1, 1                               # s1 : 1
    la      s2, pointer                         # s2 : address of the address of scratch
    addi    s3, s2, 8                           # s3 : address of something else
    li      s4, 2                               # s4 : 2
    la      s5, doubles
    li      a6, 0x1111111111111111              # a6, a7 : data for stores, no byte the same
    li      a7, 0x2222222222222222
    csrw    mscratch, s0                        # mscratch and fs0 : the address of scratch
    fmv.d.x fs0, s0
    li      t0, 3
    fmv.d.x fs1, t0                             # fs1 : the bits of 3
    fld     fs2, 24(s5)                         # fs2 : NaN
    fld     fa0, 0(s5)                          # fa0 : 1.5
    fld     fa4, 16(s5)                         # fa4 : 3.0

    #-----------------------------------------------------------------------------------------
    # Integer registers : every register. The second addi reads and writes the register the
    # first read and wrote - a read after write, a write after write and a write after read.
    # Then the same with a jump between
    #-----------------------------------------------------------------------------------------
    .irp    r, ra, sp, gp, tp, t0, t1, t2, s0, s1, a0, a1, a2, a3, a4, a5, a6, a7, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, t3, t4, t5, t6
    addi    \r, \r, 1
    addi    \r, \r, -1
    addi    \r, \r, 1
    j       .+4
    addi    \r, \r, -1
    .endr

    # A write of the value a register already holds is not a hazard : neither the second li, nor
    # the add which reads after it, is counted
    li      t5, 5
    li      t5, 5
    add     a4, t5, t5

    #-----------------------------------------------------------------------------------------
    # Integer read after write : every type which writes, then every type which reads
    #-----------------------------------------------------------------------------------------
    # rs1, as a value
    .irp    r, READ_VALUE
    .irp    p, VALUES
    p_\p
    r_\r
    .endr
    .endr

    # rs1, as an address. A jump and a comparison do not write the address of data
    .irp    r, READ_ADDRESS
    .irp    p, ADDRESSES
    p_\p
    r_\r
    .endr
    .endr

    # A load can read code, so can follow a jump
    p_jump
    ld      a4, 0(a5)

    # rs1 of a jump : after a jump, a computational instruction and a load
    jal     a5, .+4
    jalr    zero, 4(a5)
    auipc   a5, 0
    jalr    zero, 8(a5)
    la      t0, jump_after_load
    sd      t0, 0(s0)
    ld      a5, 0(s0)
    jr      a5
jump_after_load:

    # rs2
    .irp    r, READ_RS2
    .irp    p, VALUES
    p_\p
    r2_\r
    .endr
    .endr

    # rs1 and rs2 at once
    p_computational
    add     a4, a5, a5
    p_computational
    mul     a4, a5, a5
    p_computational
    div     a4, a5, a5
    p_computational
    beq     a5, a5, .+4
    p_computational
    sd      a5, 0(a5)
    p_computational
    amoswap.d a4, a5, (a5)

    #-----------------------------------------------------------------------------------------
    # Integer write after write : every type which writes, then every type which writes
    #-----------------------------------------------------------------------------------------
    .irp    q, VALUES
    .irp    p, VALUES
    p_\p
    w_\q
    .endr
    .endr

    #-----------------------------------------------------------------------------------------
    # Integer write after read : every type which reads, then every type which writes
    #-----------------------------------------------------------------------------------------
    .irp    r, READ_VALUE, READ_ADDRESS, jump
    .irp    p, VALUES
    p_computational
    r_\r
    w_\p
    .endr
    .endr

    #-----------------------------------------------------------------------------------------
    # Integer read after write, across a jump : every type which writes, a jump, then every
    # type which reads
    #-----------------------------------------------------------------------------------------
    .irp    r, READ_VALUE
    .irp    p, VALUES
    p_\p
    j       .+4
    r_\r
    .endr
    .endr

    .irp    r, READ_ADDRESS
    .irp    p, ADDRESSES
    p_\p
    j       .+4
    r_\r
    .endr
    .endr

    .irp    r, READ_RS2
    .irp    p, VALUES
    p_\p
    j       .+4
    r2_\r
    .endr
    .endr

    # A jump to an address written before a jump
    auipc   a5, 0
    j       .+4
    jalr    zero, 12(a5)

    # Across a taken branch, for each type which reads
    .irp    r, READ_VALUE, READ_ADDRESS
    p_computational
    taken
    r_\r
    .endr
    auipc   a5, 0
    taken
    jalr    zero, 16(a5)

    # Across a trap, and across the return from it. The handler of each type reads a5 in its first
    # instruction, and writes it in its last : the instruction returned to reads it again
    .irp    r, READ_VALUE, READ_ADDRESS
    handler h_\r
    p_computational
    ecall
    r_\r
    .endr

    handler h_jump
    la      a5, h_jump_target                   # The handler jumps to it
    ecall
    jr      a5                                  # The handler wrote the address after this
h_jump_return:

    #-----------------------------------------------------------------------------------------
    # Integer read after a write which is not executed : a jump, every type which writes - jumped
    # over - then every type which reads. Nothing of the instruction jumped over may be seen
    #-----------------------------------------------------------------------------------------
    .irp    r, ra, sp, gp, tp, t0, t1, t2, s0, s1, a0, a1, a2, a3, a4, a5, a6, a7, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, t3, t4, t5, t6
    j       1f
    li      \r, 0
1:  add     a4, \r, zero
    .endr

    .irp    r, READ_VALUE, READ_ADDRESS
    .irp    p, VALUES
    p_computational
    j       1f
    w_\p
1:  r_\r
    .endr
    .endr

    .irp    r, READ_RS2
    .irp    p, VALUES
    p_computational
    j       1f
    w_\p
1:  r2_\r
    .endr
    .endr

    # A jump, after an instruction which would have written its address
    .irp    p, VALUES
    auipc   a5, 0
    j       1f
    w_\p
1:  jalr    zero, 16(a5)
    .endr

    # After a taken branch, a trap and the return from it. The instruction after the environment call
    # is not executed before the handler, nor the one after the mret of the handler at all
    .irp    r, READ_VALUE, READ_ADDRESS
    p_computational
    beq     zero, zero, 1f
    w_computational
1:  r_\r
    handler h_\r
    p_computational
    ecall
    w_computational
    .endr

    auipc   a5, 0
    beq     zero, zero, 1f
    w_computational
1:  jalr    zero, 16(a5)
    handler h_jump_only
    la      a5, h_jump_only_target
    ecall
    w_computational

    #-----------------------------------------------------------------------------------------
    # Floating point registers : every register, then every type after every type
    #-----------------------------------------------------------------------------------------
    .irp    r, ft0, ft1, ft2, ft3, ft4, ft5, ft6, ft7, fs0, fs1, fa0, fa1, fa2, fa3, fa4, fa5, fa6, fa7, fs2, fs3, fs4, fs5, fs6, fs7, fs8, fs9, fs10, fs11, ft8, ft9, ft10, ft11
    fsgnjn.d \r, \r, \r
    fsgnjn.d \r, \r, \r
    fsgnjn.d \r, \r, \r
    j       .+4
    fsgnjn.d \r, \r, \r
    .endr

    # Read after write : fs1, fs2, fs3, then two operands at once
    .irp    p, FLOATS
    .irp    r, READ_FS1
    fp_\p
    f1_\r
    .endr
    .irp    r, READ_FS2
    fp_\p
    f2_\r
    .endr
    fp_\p
    fmadd.d fa3, fa4, fa4, fa5
    .endr

    fp_float_computational
    fadd.d  fa3, fa5, fa5
    fp_float_computational
    fdiv.d  fa3, fa5, fa5
    fp_float_computational
    feq.d   a4, fa5, fa5

    # Write after write
    .irp    q, FLOATS
    .irp    p, FLOATS
    fp_\p
    fw_\q
    .endr
    .endr

    # Write after read
    .irp    p, FLOATS
    .irp    r, READ_FS1
    fp_float_load
    f1_\r
    fw_\p
    .endr
    fp_float_load
    f2_float_store
    fw_\p
    .endr

    # Read after write, across a jump
    .irp    p, FLOATS
    .irp    r, READ_FS1
    fp_\p
    j       .+4
    f1_\r
    .endr
    .irp    r, READ_FS2
    fp_\p
    j       .+4
    f2_\r
    .endr
    fp_\p
    j       .+4
    fmadd.d fa3, fa4, fa4, fa5
    .endr

    # Across a taken branch, a trap and the return from it
    .irp    r, READ_FS1
    fp_float_load
    taken
    f1_\r
    handler hf_\r
    fp_float_load
    ecall
    f1_\r
    .endr
    fp_float_load
    taken
    f2_float_store
    handler hf_float_store
    fp_float_load
    ecall
    f2_float_store

    # Read after a write which is not executed
    .irp    r, ft0, ft1, ft2, ft3, ft4, ft5, ft6, ft7, fs0, fs1, fa0, fa1, fa2, fa3, fa4, fa5, fa6, fa7, fs2, fs3, fs4, fs5, fs6, fs7, fs8, fs9, fs10, fs11, ft8, ft9, ft10, ft11
    j       1f
    fmv.d.x \r, zero
1:  fsgnj.d fa3, \r, \r
    .endr

    .irp    p, FLOATS
    .irp    r, READ_FS1
    j       1f
    fw_\p
1:  f1_\r
    .endr
    .irp    r, READ_FS2
    j       1f
    fw_\p
1:  f2_\r
    .endr
    j       1f
    fw_\p
1:  fmadd.d fa3, fa4, fa4, fa5
    .endr

    .irp    r, READ_FS1
    beq     zero, zero, 1f
    fw_float_load
1:  f1_\r
    handler hf_\r
    ecall
    fw_float_load
    .endr
    beq     zero, zero, 1f
    fw_float_load
1:  f2_float_store
    handler hf_float_store
    ecall
    fw_float_load

    #-----------------------------------------------------------------------------------------
    # Compressed : the stack pointer and the link register are not in the encoding
    #-----------------------------------------------------------------------------------------
    .option rvc
    addi    sp, sp, -16                         # c.addi16sp writes sp
    sd      s11, 8(sp)                          # c.sdsp reads it
    ld      s11, 8(sp)                          # c.ldsp : also a load of what was just stored
    addi    sp, sp, 16                          # c.addi16sp writes sp, which c.ldsp read
    la      t0, leaf
    jalr    t0                                  # c.jalr writes ra, and leaf returns through it
    .option norvc

    #-----------------------------------------------------------------------------------------
    # Memory : each way two accesses can overlap, then each type of instruction. A store is of
    # a7, after memory is filled with a6, so that it changes every byte it writes
    #-----------------------------------------------------------------------------------------
    .macro  fill
    sd      a6, 0(s0)
    sd      a6, 8(s0)
    .endm

    # Load after store
    fill
    sd      a7, 0(s0)                           # same
    ld      a5, 0(s0)
    fill
    sd      a7, 0(s0)                           # inside : the upper word of the doubleword
    lw      a5, 4(s0)
    fill
    sw      a7, 4(s0)                           # covers
    ld      a5, 0(s0)
    fill
    sd      a7, 0(s0)                           # partial : misaligned, half of each
    ld      a5, 4(s0)
    fill
    fsd     fa4, 0(s0)                          # floating point
    fld     fa5, 0(s0)
    fill
    amoswap.d a4, a7, (s0)                      # atomic, twice : each loads what the one before stored
    amoadd.d a4, a7, (s0)

    # Store after store
    fill
    sd      a7, 0(s0)                           # same
    sd      a6, 0(s0)
    sd      a7, 0(s0)                           # inside
    sb      a6, 3(s0)
    fill
    sh      a7, 2(s0)                           # covers
    sd      a7, 0(s0)
    fill
    sd      a7, 0(s0)                           # partial
    sd      a6, 4(s0)
    fill
    fsd     fa4, 0(s0)                          # floating point
    fsd     fa0, 0(s0)

    # Store after load
    fill
    ld      a5, 0(s0)                           # same
    sd      a7, 0(s0)
    fill
    ld      a5, 0(s0)                           # inside
    sb      a7, 7(s0)
    fill
    lw      a5, 0(s0)                           # covers
    sd      a7, 0(s0)
    fill
    ld      a5, 0(s0)                           # partial
    sd      a7, 4(s0)
    fill
    fld     fa5, 0(s0)                          # floating point
    fsd     fa4, 0(s0)
    fill
    lr.d    a5, (s0)                            # atomic : a store-conditional which succeeds
    sc.d    a4, a7, (s0)

    # Load after store, across a jump
    fill
    sd      a7, 0(s0)                           # same
    j       .+4
    ld      a5, 0(s0)
    fill
    sd      a7, 0(s0)                           # inside
    j       .+4
    lw      a5, 4(s0)
    fill
    sw      a7, 4(s0)                           # covers
    j       .+4
    ld      a5, 0(s0)
    fill
    sd      a7, 0(s0)                           # partial
    j       .+4
    ld      a5, 4(s0)
    fill
    fsd     fa4, 0(s0)                          # floating point
    j       .+4
    fld     fa5, 0(s0)
    fill
    amoswap.d a4, a7, (s0)                      # atomic
    j       .+4
    lr.d    a5, (s0)

    # Across a taken branch, a trap and the return from it
    fill
    sd      a7, 0(s0)
    taken
    ld      a5, 0(s0)
    handler h_memory
    fill
    sd      a7, 0(s0)
    ecall
    ld      a5, 0(s0)

    # Any other trap is a failure
    handler trap_handler

    #-----------------------------------------------------------------------------------------
    # CSRs. Each write is of a new value
    #-----------------------------------------------------------------------------------------
    # Each CSR instruction reads what the one before wrote
    csrw    mtval, s1                           # 1
    csrrw   a4, mtval, s0                       # The address of scratch
    csrrs   a4, mtval, s1                       # Bit 0 set
    csrrc   a4, mtval, s1                       # and cleared
    csrrwi  a4, mtval, 2
    csrrsi  a4, mtval, 1
    csrrci  a4, mtval, 1

    # frm is a field of fcsr
    csrwi   fcsr, 0
    csrwi   fcsr, 31
    csrr    a4, frm

    # The dynamic rounding mode, immediately after it is written
    csrwi   frm, 1
    fadd.d  fa3, fa4, fa4
    csrwi   frm, 2
    fsqrt.d fa3, fa4
    csrwi   fcsr, 0
    fcvt.d.l fa3, s1

    # The flags, immediately after an instruction which raises one
    fadd.d  fa3, fa4, fs1                       # Inexact : 3.0 and a subnormal
    csrr    a4, fflags
    csrwi   fflags, 0
    fsqrt.d fa3, fa4                            # Inexact
    csrr    a4, fcsr
    csrwi   fflags, 0
    flt.d   a4, fs2, fa4                        # Invalid : an ordered comparison with NaN
    csrr    a4, fflags
    csrwi   fflags, 0
    fcvt.l.d a4, fa0                            # Inexact : 1.5 to an integer
    csrr    a4, fflags

    # mret, immediately after mepc and after mstatus are written. Stays in machine mode
    li      t0, 0x1800
    csrs    mstatus, t0
    la      t1, 1f
    csrw    mepc, t1
    mret
1:  la      t1, 2f
    csrw    mepc, t1
    csrs    mstatus, t0
    mret
2:
    mv      ra, s11
    li      a0, 0
    ret

leaf:
    .option rvc
    ret                                         # c.jr reads ra, which c.jalr wrote
    .option norvc

    #-----------------------------------------------------------------------------------------
    # Trap handlers : the first instruction reads what the instruction before the environment
    # call wrote, and the last before the mret writes what the instruction returned to reads
    #-----------------------------------------------------------------------------------------
    .irp    r, READ_VALUE, READ_ADDRESS
    .balign 4
h_\r:
    r_\r
    resume
    p_computational
    mret
    w_computational                             # Never executed
    .endr

    .balign 4
h_jump:
    jr      a5
h_jump_target:
    resume
    la      a5, h_jump_return
    mret
    w_computational                             # Never executed

    .balign 4
h_jump_only:
    jr      a5
h_jump_only_target:
    resume
    mret

    .irp    r, READ_FS1
    .balign 4
hf_\r:
    f1_\r
    resume
    fp_float_load
    mret
    fw_float_load                               # Never executed
    .endr

    .balign 4
hf_float_store:
    f2_float_store
    resume
    fp_float_load
    mret
    fw_float_load                               # Never executed

    .balign 4
h_memory:
    ld      a5, 0(s0)
    resume
    sd      a6, 0(s0)
    mret
