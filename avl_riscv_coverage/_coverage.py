from __future__ import annotations

from typing import TYPE_CHECKING

from ._isa import Operand
from ._trace import Trace

if TYPE_CHECKING:
    from avl import Coverpoint

COVERPACKAGES = []
"""
List of all registered CoverPackage classes
"""

class CoverPackage:

    def __init__(self, name : str) -> None:
        """
        Constructor

        :param name: Coverage Package name
        :type name: str
        """
        self.name = name

    def sample(self, trace : Trace) -> None:
        """
        Sample a given trace element

        :param trace: Trace element
        :type trace: Trace
        """
        raise ValueError(f"Unimplemented sample function: {self.name}")


_CSR_PRIVILEGE_ = ["user", "supervisor", "hypervisor", "machine"]

def add_operand_bins(cp : Coverpoint, operand : Operand, max_bins : int = 64) -> None:
    """
    Add the bins for the legal values of an operand to a coverpoint.

    - A register has a bin for each register the operand can select, named after the register.
    - An immediate with no more than max_bins legal values has a bin for each value.
    - Any other immediate has bins for its lowest (min) and highest (max) values and for the
      values between: negative, zero and positive if it is signed, otherwise mid.
    - A CSR address has a bin for each privilege level, read / write and read only (bits 9:8
      and 11:10 of the address).

    The coverpoint must sample the value of :any:`Operand.decode`.

    :param cp: Coverpoint to add the bins to
    :type cp: Coverpoint
    :param operand: Operand
    :type operand: Operand
    :param max_bins: Largest number of values to give a bin each
    :type max_bins: int
    """
    if operand.kind == "csr":
        for p, privilege in enumerate(_CSR_PRIVILEGE_):
            cp.add_bin(f"{privilege}_rw", *[range((a << 10) | (p << 8), ((a << 10) | (p << 8)) + 256) for a in range(3)])
            cp.add_bin(f"{privilege}_ro", range((3 << 10) | (p << 8), ((3 << 10) | (p << 8)) + 256))

    elif len(operand) <= max_bins:
        for v in operand.values():
            cp.add_bin(operand.value_name(v), v)

    else:
        lo, hi, step = operand.min, operand.max, operand.scale
        cp.add_bin("min", lo)
        if operand.signed:
            cp.add_bin("negative", range(lo + step, 0))
            if operand.is_legal(0):
                cp.add_bin("zero", 0)
            cp.add_bin("positive", range(step, hi))
        else:
            cp.add_bin("mid", range(lo + step, hi))
        cp.add_bin("max", hi)


__all__ = [
    "COVERPACKAGES",
    "CoverPackage",
    "add_operand_bins",
]
