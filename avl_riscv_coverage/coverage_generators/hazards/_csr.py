"""
Generators of the CSR hazard coverage : ``Hazards/csr/read_after_write``

A snippet writes a CSR with a value it does not hold, and the instruction after it uses the CSR :
a CSR instruction reads it, a floating point instruction rounds with it or a trap return restores
from it. For the flags, a floating point instruction raises one which is not set and the
instruction after it reads them.
"""

from avl_riscv_coverage import ISA, NoSnippet, Snippet, generator

# Floating point instruction of each type, with the dynamic rounding mode. ft9 and ft10 hold 1.0
ROUNDING = {
    "float_computational": "fadd.s  ft8, ft9, ft10, dyn",
    "float_divide": "fdiv.s  ft8, ft9, ft10, dyn",
    "float_convert": "fcvt.w.s t3, ft9, dyn",
}

# Floating point instruction of each type which raises a flag, and the bits of ft9 and ft10 for it to
FLAGS = {
    "float_computational": ("fadd.s  ft8, ft9, ft10", 0x3f800000, 0x31800000),  # 1.0 + 2^-28 : inexact
    "float_divide": ("fdiv.s  ft8, ft9, ft10", 0x3f800000, 0x40400000),         # 1.0 / 3.0 : inexact
    "float_compare": ("flt.s   t3, ft9, ft10", 0x7fc00000, 0x3f800000),         # NaN < 1.0 : invalid
    "float_convert": ("fcvt.w.s t3, ft9, rtz", 0x3fc00000, 0x3f800000),         # 1.5 : inexact
}


def floats(a : int, b : int) -> list[str]:
    """Load the bits of two single precision values to ft9 and ft10"""
    return [f"    li      t4, {a:#x}", "    fmv.w.x ft9, t4", f"    li      t4, {b:#x}", "    fmv.w.x ft10, t4"]


@generator(r"Hazards/csr/read_after_write")
def read_after_write(g, target):
    point, name = target.point, target.bin

    # A CSR instruction reads the CSR the one before it wrote
    if (point, name) == ("csr", "same"):
        point, name = "csr_instruction", "csrrs"
    if point == "csr_instruction":
        if name not in ISA:
            return None
        return Snippet([
            "    csrw    mtval, zero",
            "    li      t4, 0x55",
            "    li      t5, 0xaa",
            "    csrrw   zero, mtval, t4",
            f"    {name:<7} t3, mtval, {'5' if name.endswith('i') else 't5'}",
        ])

    # It reads another view of it : the rounding mode of fcsr, or the supervisor view of mstatus
    if (point, name) == ("csr", "view"):
        if g.flen is not None:
            return Snippet(["    csrw    fcsr, zero", "    li      t4, 0x20", "    csrrw   zero, fcsr, t4", "    csrrs   t3, frm, zero", "    csrw    fcsr, zero"])
        if "S" in g.modes:
            return Snippet(["    li      t4, 1 << 18", "    csrc    mstatus, t4", "    csrrs   zero, mstatus, t4", "    csrrs   t3, sstatus, zero", "    csrc    mstatus, t4"])
        raise NoSnippet("the processor has no CSR which is a view of another")

    # A floating point instruction rounds with the mode the instruction before it wrote
    if point == "rounding_mode" and name in ROUNDING:
        return Snippet([*floats(0x3f800000, 0x3f800000), "    csrw    frm, zero", "    li      t4, 1", "    csrrw   zero, frm, t4", f"    {ROUNDING[name]}", "    csrw    frm, zero"])

    # The flag a floating point instruction raised is read by the instruction after it
    if point == "flags" and name in FLAGS:
        line, a, b = FLAGS[name]
        return Snippet([*floats(a, b), "    csrw    fflags, zero", f"    {line}", "    csrrs   t3, fflags, zero"])

    # A trap return, after the CSR it returns to or takes the mode from is written
    if point == "trap_return":
        if name == "mret_mepc":
            return Snippet(["    csrw    mepc, zero", "    li      t4, 3 << 11", "    csrs    mstatus, t4", "    la      t4, 9f", "    csrrw   zero, mepc, t4", "    mret", "9:"])
        if name == "mret_mstatus":
            return Snippet(["    la      t4, 9f", "    csrw    mepc, t4", "    li      t4, 3 << 11", "    csrc    mstatus, t4", "    csrrs   zero, mstatus, t4", "    mret", "9:"])
        # sret returns to supervisor mode : machine mode is entered again after it
        if name == "sret_sepc":
            return Snippet(["    csrw    sepc, zero", "    li      t4, 1 << 8", "    csrs    sstatus, t4", "    la      t4, 9f", "    csrrw   zero, sepc, t4", "    sret", "9:", *g.enter("M")])
        if name == "sret_sstatus":
            return Snippet(["    la      t4, 9f", "    csrw    sepc, t4", "    li      t4, 1 << 8", "    csrc    sstatus, t4", "    csrrs   zero, sstatus, t4", "    sret", "9:", *g.enter("M")])

    return None
