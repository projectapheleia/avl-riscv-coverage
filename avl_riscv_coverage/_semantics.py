# Copyright 2025 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : what each instruction does, in a line

"""
What an instruction does, in one line : for the descriptions of a coverage report.

The lines are a reminder for the reader of a report, not a definition : the specification is the definition.
Instructions which differ only in width (addw, fadd.d, amoadd.w ...) share the line of their family.
"""

import re

_INTEGER_ = {
    # Computational
    "add": "Add rs1 and rs2", "sub": "Subtract rs2 from rs1", "addi": "Add the sign-extended immediate to rs1",
    "and": "Bitwise AND of rs1 and rs2", "or": "Bitwise OR of rs1 and rs2", "xor": "Bitwise XOR of rs1 and rs2",
    "andi": "Bitwise AND of rs1 and the sign-extended immediate", "ori": "Bitwise OR of rs1 and the sign-extended immediate",
    "xori": "Bitwise XOR of rs1 and the sign-extended immediate",
    "sll": "Shift rs1 left by the amount in rs2", "srl": "Shift rs1 right by the amount in rs2, filling with zeros",
    "sra": "Shift rs1 right by the amount in rs2, filling with the sign",
    "slli": "Shift rs1 left by the immediate", "srli": "Shift rs1 right by the immediate, filling with zeros",
    "srai": "Shift rs1 right by the immediate, filling with the sign",
    "slt": "Set rd to 1 if rs1 is less than rs2, signed", "sltu": "Set rd to 1 if rs1 is less than rs2, unsigned",
    "slti": "Set rd to 1 if rs1 is less than the immediate, signed", "sltiu": "Set rd to 1 if rs1 is less than the immediate, unsigned",
    "lui": "Load the immediate into the upper bits of rd", "auipc": "Add the upper immediate to the pc",
    # Control transfer
    "jal": "Jump to a pc-relative target and write the return address to rd", "jalr": "Jump to rs1 plus the immediate and write the return address to rd",
    "beq": "Branch if rs1 equals rs2", "bne": "Branch if rs1 does not equal rs2",
    "blt": "Branch if rs1 is less than rs2, signed", "bge": "Branch if rs1 is greater than or equal to rs2, signed",
    "bltu": "Branch if rs1 is less than rs2, unsigned", "bgeu": "Branch if rs1 is greater than or equal to rs2, unsigned",
    # Load and store
    "lb": "Load a byte, sign-extended", "lh": "Load a halfword, sign-extended", "lw": "Load a word, sign-extended", "ld": "Load a doubleword",
    "lbu": "Load a byte, zero-extended", "lhu": "Load a halfword, zero-extended", "lwu": "Load a word, zero-extended",
    "sb": "Store a byte", "sh": "Store a halfword", "sw": "Store a word", "sd": "Store a doubleword",
    # Memory ordering, environment
    "fence": "Order memory and I/O accesses as seen by other harts and devices", "fence.i": "Synchronise the instruction and data streams",
    "ecall": "Call the execution environment : an environment call exception", "ebreak": "Return control to a debugger : a breakpoint exception",
    # M
    "mul": "Multiply rs1 by rs2 : the lower half of the product", "mulh": "Multiply signed rs1 by signed rs2 : the upper half of the product",
    "mulhsu": "Multiply signed rs1 by unsigned rs2 : the upper half of the product", "mulhu": "Multiply unsigned rs1 by unsigned rs2 : the upper half of the product",
    "div": "Divide rs1 by rs2, signed, rounding towards zero", "divu": "Divide rs1 by rs2, unsigned",
    "rem": "Remainder of rs1 divided by rs2, signed", "remu": "Remainder of rs1 divided by rs2, unsigned",
    # Zicsr
    "csrrw": "Swap the CSR with rs1", "csrrs": "Read the CSR and set the bits which are set in rs1", "csrrc": "Read the CSR and clear the bits which are set in rs1",
    "csrrwi": "Swap the CSR with the 5-bit immediate", "csrrsi": "Read the CSR and set the bits which are set in the 5-bit immediate",
    "csrrci": "Read the CSR and clear the bits which are set in the 5-bit immediate",
    # Privileged
    "mret": "Return from a trap taken to machine mode", "sret": "Return from a trap taken to supervisor mode",
    "wfi": "Wait for an interrupt", "sfence.vma": "Synchronise address translation with the page tables",
    "sfence.w.inval": "Order the stores before it ahead of later invalidations", "sfence.inval.ir": "Order earlier invalidations ahead of the implicit references after it",
    "sinval.vma": "Invalidate address translation cache entries", "mnret": "Return from a resumable non-maskable interrupt handler",
    # Hypervisor
    "hlv.b": "Load a byte as the guest would, with virtualisation on, sign extended",
    "hlv.bu": "Load a byte as the guest would, with virtualisation on, zero extended",
    "hlv.h": "Load a halfword as the guest would, with virtualisation on, sign extended",
    "hlv.hu": "Load a halfword as the guest would, with virtualisation on, zero extended",
    "hlv.w": "Load a word as the guest would, with virtualisation on, sign extended",
    "hlv.wu": "Load a word as the guest would, with virtualisation on, zero extended",
    "hlv.d": "Load a doubleword as the guest would, with virtualisation on",
    "hlvx.hu": "Load a halfword as the guest would, from a page the guest may execute, zero extended",
    "hlvx.wu": "Load a word as the guest would, from a page the guest may execute, zero extended",
    "hsv.b": "Store a byte as the guest would, with virtualisation on",
    "hsv.h": "Store a halfword as the guest would, with virtualisation on",
    "hsv.w": "Store a word as the guest would, with virtualisation on",
    "hsv.d": "Store a doubleword as the guest would, with virtualisation on",
    "hfence.vvma": "Synchronise the first stage of address translation of the guest with its page tables",
    "hfence.gvma": "Synchronise the second stage of address translation, of the hypervisor, with its page tables",
    "hinval.vvma": "Invalidate cache entries of the first stage of address translation of the guest",
    "hinval.gvma": "Invalidate cache entries of the second stage of address translation",
    "dret": "Return from debug mode",
}

_BIT_MANIPULATION_ = {
    # Zba
    "sh1add": "Add rs1, shifted left by one bit, to rs2", "sh2add": "Add rs1, shifted left by two bits, to rs2", "sh3add": "Add rs1, shifted left by three bits, to rs2",
    "add.uw": "Add the unsigned lower word of rs1 to rs2", "sh1add.uw": "Add the unsigned lower word of rs1, shifted left by one bit, to rs2",
    "sh2add.uw": "Add the unsigned lower word of rs1, shifted left by two bits, to rs2", "sh3add.uw": "Add the unsigned lower word of rs1, shifted left by three bits, to rs2",
    "slli.uw": "Shift the unsigned lower word of rs1 left by the immediate",
    # Zbb
    "andn": "Bitwise AND of rs1 and the inverse of rs2", "orn": "Bitwise OR of rs1 and the inverse of rs2", "xnor": "Bitwise exclusive NOR of rs1 and rs2",
    "clz": "Count the zero bits above the highest set bit", "ctz": "Count the zero bits below the lowest set bit", "cpop": "Count the set bits",
    "min": "The lesser of rs1 and rs2, signed", "max": "The greater of rs1 and rs2, signed", "minu": "The lesser of rs1 and rs2, unsigned", "maxu": "The greater of rs1 and rs2, unsigned",
    "sext.b": "Sign extend the lowest byte", "sext.h": "Sign extend the lowest halfword", "zext.h": "Zero extend the lowest halfword",
    "rol": "Rotate rs1 left by the amount in rs2", "ror": "Rotate rs1 right by the amount in rs2", "rori": "Rotate rs1 right by the immediate",
    "orc.b": "Set every bit of each byte which has a bit set", "rev8": "Reverse the order of the bytes",
    # Zbc
    "clmul": "Carry-less multiply rs1 by rs2 : the lower half of the product", "clmulh": "Carry-less multiply rs1 by rs2 : the upper half of the product",
    "clmulr": "Carry-less multiply rs1 by rs2 : the product reversed",
    # Zbs
    "bclr": "Clear the bit of rs1 indexed by rs2", "bclri": "Clear the bit of rs1 indexed by the immediate", "bext": "Extract the bit of rs1 indexed by rs2",
    "bexti": "Extract the bit of rs1 indexed by the immediate", "binv": "Invert the bit of rs1 indexed by rs2", "binvi": "Invert the bit of rs1 indexed by the immediate",
    "bset": "Set the bit of rs1 indexed by rs2", "bseti": "Set the bit of rs1 indexed by the immediate",
}

_INTEGER_.update(_BIT_MANIPULATION_)

_INTEGER_.update({
    # Zicond
    "czero.eqz": "Zero if rs2 is zero, otherwise rs1", "czero.nez": "Zero if rs2 is not zero, otherwise rs1",
    # Zbkb, Zbkx
    "pack": "Pack the lower halves of rs1 and rs2 into rd", "packh": "Pack the lowest bytes of rs1 and rs2 into the lowest halfword of rd",
    "brev8": "Reverse the order of the bits of each byte", "zip": "Interleave the bits of the upper and lower halves of rs1",
    "unzip": "Separate the odd and even bits of rs1 into the upper and lower halves of rd",
    "xperm4": "Look up each nibble of rs2 in the nibbles of rs1", "xperm8": "Look up each byte of rs2 in the bytes of rs1",
    # Zkne, Zknd
    "aes64es": "The final round of AES encryption, on half the state", "aes64esm": "A middle round of AES encryption, on half the state",
    "aes64ds": "The final round of AES decryption, on half the state", "aes64dsm": "A middle round of AES decryption, on half the state",
    "aes64im": "The inverse MixColumns step of AES, for the decryption key schedule", "aes64ks1i": "The first part of a round of the AES key schedule",
    "aes64ks2": "The second part of a round of the AES key schedule",
    "aes32esi": "The final round of AES encryption, on one byte", "aes32esmi": "A middle round of AES encryption, on one byte",
    "aes32dsi": "The final round of AES decryption, on one byte", "aes32dsmi": "A middle round of AES decryption, on one byte",
    # Zknh
    "sha256sig0": "The sigma0 function of SHA-256", "sha256sig1": "The sigma1 function of SHA-256",
    "sha256sum0": "The Sum0 function of SHA-256", "sha256sum1": "The Sum1 function of SHA-256",
    "sha512sig0": "The sigma0 function of SHA-512", "sha512sig1": "The sigma1 function of SHA-512",
    "sha512sum0": "The Sum0 function of SHA-512", "sha512sum1": "The Sum1 function of SHA-512",
    "sha512sig0h": "The upper half of the sigma0 function of SHA-512", "sha512sig0l": "The lower half of the sigma0 function of SHA-512",
    "sha512sig1h": "The upper half of the sigma1 function of SHA-512", "sha512sig1l": "The lower half of the sigma1 function of SHA-512",
    "sha512sum0r": "Half of the Sum0 function of SHA-512", "sha512sum1r": "Half of the Sum1 function of SHA-512",
    # Zksed, Zksh
    "sm4ed": "A round of SM4 encryption or decryption, on one byte", "sm4ks": "A round of the SM4 key schedule, on one byte",
    "sm3p0": "The P0 permutation of SM3", "sm3p1": "The P1 permutation of SM3",
    # Zicbom, Zicboz
    "cbo.clean": "Write the cache block which holds the address in rs1 back to memory, if it has been changed",
    "cbo.flush": "Write the cache block which holds the address in rs1 back to memory, if it has been changed, and remove it from the cache",
    "cbo.inval": "Remove the cache block which holds the address in rs1 from the cache, without writing it back",
    "cbo.zero": "Fill the cache block which holds the address in rs1 with zeros",
})

_ATOMIC_ = {
    "lr": "Load, and reserve the address", "sc": "Store if the reservation is still held, and write success or failure to rd",
    "amoswap": "Atomically swap memory with rs2", "amoadd": "Atomically add rs2 to memory", "amoand": "Atomically AND rs2 into memory",
    "amoor": "Atomically OR rs2 into memory", "amoxor": "Atomically XOR rs2 into memory",
    "amomin": "Atomically write the lesser of memory and rs2, signed", "amomax": "Atomically write the greater of memory and rs2, signed",
    "amominu": "Atomically write the lesser of memory and rs2, unsigned", "amomaxu": "Atomically write the greater of memory and rs2, unsigned",
}

_FLOAT_ = {
    "fadd": "Add", "fsub": "Subtract", "fmul": "Multiply", "fdiv": "Divide", "fsqrt": "Square root",
    "fmadd": "Multiply and add : rs1 x rs2 + rs3", "fmsub": "Multiply and subtract : rs1 x rs2 - rs3",
    "fnmadd": "Negated multiply and add : -(rs1 x rs2) - rs3", "fnmsub": "Negated multiply and subtract : -(rs1 x rs2) + rs3",
    "fmin": "The lesser of rs1 and rs2", "fmax": "The greater of rs1 and rs2",
    "fsgnj": "rs1 with the sign of rs2", "fsgnjn": "rs1 with the opposite of the sign of rs2", "fsgnjx": "rs1 with its sign XORed with the sign of rs2",
    "feq": "Set rd to 1 if rs1 equals rs2 : a quiet comparison", "flt": "Set rd to 1 if rs1 is less than rs2 : a signalling comparison",
    "fle": "Set rd to 1 if rs1 is less than or equal to rs2 : a signalling comparison",
    "fclass": "Classify the value : a mask of ten classes in rd",
    # Zfa
    "fli": "Load a constant from a table of 32", "fminm": "The lesser of rs1 and rs2, or NaN if either is", "fmaxm": "The greater of rs1 and rs2, or NaN if either is",
    "fround": "Round to an integer, in the same format", "froundnx": "Round to an integer, in the same format, raising inexact if the value changes",
    "fleq": "Set rd to 1 if rs1 is less than or equal to rs2 : a quiet comparison", "fltq": "Set rd to 1 if rs1 is less than rs2 : a quiet comparison",
}

_FLOAT_OTHER_ = {
    "fcvtmod.w.d": "Convert double precision to a signed word, rounding towards zero : the low 32 bits of a value out of range",
    "fmvh.x.d": "Copy the upper half of a double precision register, unchanged, to an integer register",
    "fmvp.d.x": "Copy a pair of integer registers, unchanged, to a double precision register",
}

_FORMATS_ = {"s": "single precision", "d": "double precision", "q": "quad precision", "h": "half precision",
             "w": "a signed word", "wu": "an unsigned word", "l": "a signed doubleword", "lu": "an unsigned doubleword", "x": "an integer register"}

_FLOAT_MEMORY_ = {"flw": "Load a single precision value", "fld": "Load a double precision value", "fsw": "Store a single precision value", "fsd": "Store a double precision value",
                  "flh": "Load a half precision value", "fsh": "Store a half precision value"}

_COMPRESSED_ = {
    "c.nop": "No operation", "c.li": "Load the 6-bit immediate into rd", "c.mv": "Copy rs2 to rd",
    "c.j": "Jump to a pc-relative target", "c.jal": "Jump to a pc-relative target and write the return address to x1",
    "c.jr": "Jump to the address in rs1", "c.jalr": "Jump to the address in rs1 and write the return address to x1",
    "c.beqz": "Branch if rs1 is zero", "c.bnez": "Branch if rs1 is not zero",
    "c.addi16sp": "Add the immediate, a multiple of 16, to the stack pointer", "c.addi4spn": "Add the immediate, a multiple of 4, to the stack pointer, into rd",
    # Zcb
    "c.zext.b": "Zero extend the lowest byte (a 16-bit instruction)", "c.zext.w": "Zero extend the lowest word (a 16-bit instruction)",
    "c.not": "Invert every bit (a 16-bit instruction)",
    # Zcmp
    "cm.push": "Save the return address and saved registers on the stack, and move the stack pointer down",
    "cm.pop": "Restore the return address and saved registers from the stack, and move the stack pointer up",
    "cm.popret": "Restore the return address and saved registers from the stack, move the stack pointer up, and return",
    "cm.popretz": "Restore the return address and saved registers from the stack, move the stack pointer up, and return zero",
    "cm.mvsa01": "Copy a0 and a1 to two saved registers", "cm.mva01s": "Copy two saved registers to a0 and a1",
    # Zcmt
    "cm.jalt": "Jump to an address held in the jump table. An index of 32 or more also writes the return address to ra (cm.jalt); one below is cm.jt",
}


def what(mnemonic : str) -> str | None:
    """
    What an instruction does, in one line

    :param mnemonic: Mnemonic of the instruction, as riscv-opcodes names it (addi, fadd.d, c.lwsp ...)
    :type mnemonic: str
    :return: The line, without a full stop, or None if the instruction is not known
    :rtype: str | None
    """
    m = mnemonic.lower()

    if m in _INTEGER_:
        return _INTEGER_[m]
    if m in _FLOAT_MEMORY_:
        return _FLOAT_MEMORY_[m]
    if m in _FLOAT_OTHER_:
        return _FLOAT_OTHER_[m]

    # Compressed : its own line, or that of the instruction it expands to. The sp forms address from the stack pointer
    if m in _COMPRESSED_:
        return _COMPRESSED_[m]
    if m.startswith("c."):
        if m in _COMPRESSED_:
            return _COMPRESSED_[m]
        base = m[2:]
        stack = base.endswith("sp")
        expanded = what(base[:-2] if stack else base)
        if expanded is None:
            return None
        return f"{expanded}{', relative to the stack pointer' if stack else ''} (a 16-bit instruction)"

    # Atomic : <operation>.<w|d>
    found = re.fullmatch(r"(lr|sc|amo[a-z]+)\.([wd])", m)
    if found and found.group(1) in _ATOMIC_:
        return f"{_ATOMIC_[found.group(1)]}, a {'word' if found.group(2) == 'w' else 'doubleword'}"

    # Floating point : conversions and moves name both formats, the rest one
    found = re.fullmatch(r"fmv\.([a-z])\.([a-z])", m)
    if found:
        if found.group(1) == "x":
            return "Copy the bits of a floating point register, unchanged, to an integer register"
        return "Copy the bits of an integer register, unchanged, to a floating point register"
    found = re.fullmatch(r"fcvt\.([a-z]+)\.([a-z]+)", m)
    if found and found.group(1) in _FORMATS_ and found.group(2) in _FORMATS_:
        return f"Convert {_FORMATS_[found.group(2)]} to {_FORMATS_[found.group(1)]}"
    found = re.fullmatch(r"(f[a-z]+)\.([sdqh])", m)
    if found and found.group(1) in _FLOAT_:
        return f"{_FLOAT_[found.group(1)]}, in {_FORMATS_[found.group(2)]}"

    # The word forms of RV64 : addw, slliw, mulw, divuw ...
    if m.endswith("w") and m[:-1] in _INTEGER_:
        return f"{_INTEGER_[m[:-1]]}, on the lower 32 bits"

    return None
