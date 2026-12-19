"""
Unprivileged CSRs
=================

The CSRs any mode can access : the floating point control and status register and its two
fields, the vector CSRs, and the counters and timers. How each was accessed, and the values of
its fields.

Specification
-------------

- Unprivileged ISA, *"F" Extension for Single-Precision Floating-Point* : *Floating-Point Control
  and Status Register*
- Unprivileged ISA, *"V" Standard Extension for Vector Operations* : *Vector Extension Programmer's
  Model*
- Unprivileged ISA, *"Zicntr" and "Zihpm" Extensions for Counters*
- Unprivileged ISA, *Cryptography Extensions: Scalar & Entropy Source Instructions* : *Entropy
  Source*
- Unprivileged ISA, *"Zc\*" Extension for Code Size Reduction* : *Zcmt*, *jvt overview*
- Privileged ISA, *Control and Status Registers (CSRs)* : *CSR Listing* (the addresses)

Requires
--------

- Zicsr. The floating point CSRs need F, the vector CSRs V, seed Zkr and jvt Zcmt; the counters
  Zicntr and Zihpm, which an elf file does not record and are given with ``--extensions``
- The commit log (spike -l --log-commits)

Coverage
--------

A covergroup for each CSR. The coverpoints which every CSR has (access, mode, write,
value_written, denied) are described in the plan of the CSR coverage; the rest are its fields. A
CSR is sampled when a CSR instruction accesses it, and when another instruction changes it :
fflags by a floating point instruction which raises a flag that was clear, vl and vtype by vsetvli.

Any mode has the privilege for these, but an access is still illegal when the state is off
(mstatus.FS, mstatus.VS) or a counter is not enabled (mcounteren, scounteren) : the denied
coverpoint.

The upper halves of the counters (cycleh ...) are CSRs of RV32 alone.

The sections below are generated from the definitions of the CSRs in this file.
"""

from avl_riscv_coverage import TOP, Csr, add_csr_coverage, bit, csr_plan, enum, number

FLAGS = [
    bit("NX", 0, "Inexact : a result was rounded."),
    bit("UF", 1, "Underflow."),
    bit("OF", 2, "Overflow."),
    bit("DZ", 3, "Divide by zero."),
    bit("NV", 4, "Invalid operation."),
]

MODES = {0: "rne", 1: "rtz", 2: "rdn", 3: "rup", 4: "rmm"}
MODE = "The dynamic rounding mode : to nearest ties to even, towards zero, down, up, to nearest ties to max magnitude. invalid : a value which is " \
       "reserved, with which an instruction using the dynamic rounding mode is illegal."

F = '*Floating-Point Control and Status Register*'
COUNTERS = '*"Zicntr" and "Zihpm" Extensions for Counters*'

FS_OFF = ("fs_off", "The floating point state is off : mstatus.FS is zero.")
COUNTER_OFF = ("not_enabled", "Below machine mode with its bit of mcounteren clear, or in user mode with its bit of scounteren clear.")
VS_OFF = ("vs_off", "The vector state is off : mstatus.VS is zero.")
HIGH = "The upper 32 bits of {}, in RV32."
V = '*"V" Standard Extension for Vector Operations* : *Vector Extension Programmer\'s Model*'

SEED = "*Cryptography Extensions: Scalar & Entropy Source Instructions* : *Entropy Source*"
OPST = {0: "BIST", 1: "WAIT", 2: "ES16", 3: "DEAD"}
SEED_DENIED = ("not_permitted", "An instruction which would not write seed - it must be read and written together - or an access below machine mode which "
                                "mseccfg.SSEED or mseccfg.USEED does not allow.")
ZCMT = '*"Zc\\*" Extension for Code Size Reduction* : *jvt overview*'

VXRM = {0: "rnu", 1: "rne", 2: "rdn", 3: "rod"}
ROUND = "The fixed point rounding mode : to nearest up, to nearest even, down (truncate), to odd."

CSRS = [
    Csr("fflags", 0x001, "The accrued exception flags of floating point : a field of fcsr. Set by the floating point instructions, and cleared only "
                         "by a write.", F, FLAGS, requires="F", denied=FS_OFF),
    Csr("frm", 0x002, "The dynamic rounding mode of floating point : a field of fcsr.", F, [enum("frm", 2, 0, MODES, MODE, other="invalid")], requires="F",
        denied=FS_OFF),
    Csr("fcsr", 0x003, "The floating point control and status register : the rounding mode and the accrued exception flags.", F,
        FLAGS + [enum("frm", 7, 5, MODES, MODE, other="invalid")], requires="F", denied=FS_OFF),

    Csr("seed", 0x015, "The entropy source : each read gives its status and, when it is ES16, sixteen bits of entropy. A read must also write, so that "
                       "the entropy is given only once.", SEED,
        [enum("OPST", 31, 30, OPST, "The status of the entropy source : self testing, waiting for entropy, sixteen bits of entropy given, or failed.")],
        requires="ZKR", denied=SEED_DENIED),
    Csr("jvt", 0x017, "The base of the table of the table jump instructions.", ZCMT, [
        enum("MODE", 5, 0, {0: "jump_table"}, "How the table is used. Only zero is defined : with any other a table jump is reserved.", other="reserved"),
        number("base", TOP, 6, "The address of the table, which is a multiple of 64."),
    ], requires="ZCMT"),

    Csr("vstart", 0x008, "The element a vector instruction starts at : that at which one which trapped resumes. Zero after any which completes.", V,
        [number("element", TOP, 0, "The element.")], requires="V", denied=VS_OFF),
    Csr("vxsat", 0x009, "A fixed point vector instruction saturated : a field of vcsr.", V, [bit("vxsat", 0, "A result saturated.")],
        requires="V", denied=VS_OFF),
    Csr("vxrm", 0x00A, "The fixed point rounding mode of the vector instructions : a field of vcsr.", V, [enum("vxrm", 1, 0, VXRM, ROUND)],
        requires="V", denied=VS_OFF),
    Csr("vcsr", 0x00F, "The vector control and status register : the fixed point rounding mode and saturation flag.", V,
        [bit("vxsat", 0, "A result saturated."), enum("vxrm", 2, 1, VXRM, ROUND)], requires="V", denied=VS_OFF),
    Csr("vl", 0xC20, "The number of elements a vector instruction works on. Written only by vsetvli, vsetivli and vsetvl.", V,
        [number("length", TOP, 0, "The length.")], requires="V", denied=VS_OFF),
    Csr("vtype", 0xC21, "The type of the vector elements. Written only by vsetvli, vsetivli and vsetvl.", V, [
        enum("vlmul", 2, 0, {0: "1", 1: "2", 2: "4", 3: "8", 5: "1/8", 6: "1/4", 7: "1/2"}, "The registers in a group, or the fraction of one used. "
             "A reserved value is never held : asking for one sets vill and clears the rest (ISA/V/configuration covers the asking)."),
        enum("vsew", 5, 3, {0: "8", 1: "16", 2: "32", 3: "64"}, "The width of an element. A reserved value is never held, as for vlmul."),
        bit("vta", 6, "Tail agnostic : the elements past the length may be overwritten with ones."),
        bit("vma", 7, "Mask agnostic : the elements masked off may be overwritten with ones."),
        bit("vill", TOP, "The type is not one the processor has : a vector instruction is illegal."),
    ], requires="V", denied=VS_OFF),
    Csr("vlenb", 0xC22, "The length of a vector register, in bytes.", V, requires="V", denied=VS_OFF),

    Csr("cycle", 0xC00, "The number of clock cycles executed : a read-only view of mcycle, when mcounteren and scounteren allow it.", COUNTERS, requires="ZICNTR",
        denied=COUNTER_OFF),
    Csr("time", 0xC01, "Wall clock time : a read-only view of the memory mapped mtime, when mcounteren and scounteren allow it.", COUNTERS, requires="ZICNTR",
        denied=COUNTER_OFF),
    Csr("instret", 0xC02, "The number of instructions retired : a read-only view of minstret, when mcounteren and scounteren allow it.", COUNTERS,
        requires="ZICNTR", denied=COUNTER_OFF),
    Csr("hpmcounter", {0xC00 + i: f"hpmcounter{i}" for i in range(3, 32)},
        "The hardware performance monitoring counters : read-only views of mhpmcounter3 to mhpmcounter31.", COUNTERS, requires="ZIHPM", denied=COUNTER_OFF),

    Csr("cycleh", 0xC80, HIGH.format("cycle"), COUNTERS, requires="RV32+ZICNTR", denied=COUNTER_OFF),
    Csr("timeh", 0xC81, HIGH.format("time"), COUNTERS, requires="RV32+ZICNTR", denied=COUNTER_OFF),
    Csr("instreth", 0xC82, HIGH.format("instret"), COUNTERS, requires="RV32+ZICNTR", denied=COUNTER_OFF),
    Csr("hpmcounterh", {0xC80 + i: f"hpmcounter{i}h" for i in range(3, 32)}, HIGH.format("each hardware performance monitoring counter"), COUNTERS,
        requires="RV32+ZIHPM", denied=COUNTER_OFF),
]

__doc__ += csr_plan("Unprivileged", CSRS)

add_csr_coverage("Unprivileged", CSRS)
