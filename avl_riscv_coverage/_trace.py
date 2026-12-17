from __future__ import annotations

from ._instr import Instruction

TRACE = {}
"""
Dict of double-linked-lists of Trace elements. Indexed by CPUID
"""

class Trace:
    def __init__(self, instr : Instruction) -> None:
        """
        Constructor

        The instruction, and its place in the order of execution, are always known. Everything else
        is only known if the trace format reports it (spike --log-commits, qemu -d cpu), and is otherwise None
        or empty:

        - mode : privilege mode the instruction was executed in ('M', 'S' or 'U')
        - virtual : True if it was executed with virtualisation on (the hypervisor extension : mode S is
          then VS and U is VU), False if not. It is followed from the traps and trap returns, and is only as good
          as mode is : where mode is None it means nothing
        - committed : True if the instruction completed, False if it trapped
        - trap : exception the instruction raised (e.g. 'illegal_instruction', 'load_page_fault')
        - tval : trap value of an instruction which trapped - the address of a memory access, the
          encoding of an illegal instruction
        - traps : the traps taken since the instruction traced before this one, each as (interrupt,
          code, mode) - (False, 2, 'M') an illegal instruction taken to machine mode, (True, 7, 'M') a
          machine timer interrupt. Usually one, on the first instruction of a handler; two where the
          first instruction of a handler itself trapped
        - state : the CSRs as they were last written, before the instruction, by name. Only those the
          trace has seen written : the value a CSR has from reset is not known
        - src : value of each source register operand before the instruction, indexed by operand name.
          A vector operand is the value of its register group at its largest, eight registers : the
          register named is the least significant. Element i of width w is (value >> (i * w)) & mask.
          A vector instruction also has v0, the mask register. amocas also has rd, the value it
          compares memory with, and for a register pair rd#<register> and rs2#<register>
        - dst : value written to each destination register operand, indexed by operand name. A
          vector operand is its register group after the instruction, as for src
        - vlen : width of a vector register in bits, None if the trace has no vector register
        - writes : every register written, indexed by register ('x5', 'f10')
        - accesses : how each access to memory was translated and protected (:any:`Access`) : the fetch of the
          instruction, then its loads and stores, including one which raised a page or access fault.
          The fetch of an instruction which raised one has no instruction, so comes first in the
          accesses of the next instruction traced - the first of its handler
        - mem : memory accesses, as (address, data, size in bytes). Data and size are None for a load
        - csr : CSRs written, indexed by name ('mstatus', 'fflags')
        - frm : rounding mode held in the frm CSR before the instruction
        - fflags : accrued exception flags which the instruction newly set
        - changes : registers whose value the instruction changed ('x5', 'f10'). A register written
          with the value it already held is not one
        - csr_changes : CSRs whose value the instruction changed, by name
        - stored : True if the instruction changed the contents of memory

        :param instr: Executed Instruction
        :type instr: Instruction
        """

        self.instr = instr
        self.prev = None
        self.next = None

        self.mode = None
        self.virtual = None
        self.committed = None
        self.trap = None
        self.tval = None
        self.traps = []
        self.state = {}
        self.src = {}
        self.dst = {}
        self.vlen = None
        self.writes = {}
        self.mem = []
        self.accesses = []
        self.csr = {}
        self.frm = None
        self.fflags = None
        self.changes = None
        self.csr_changes = None
        self.stored = None

    def __str__(self) -> str:
        """
        Return a string representation of the Instruction.

        :return: String representation of the Instruction.
        :rtype: str
        """

        s  = f"{self.prev.instr}" if self.prev is not None else "None"
        s += " -> "
        s += f"\033[31m{self.instr}\033[0m" if self.instr is not None else "None"
        s += " -> "
        s += f"{self.next.instr}" if self.next is not None else "None"

        return s

    def link(self, next : Trace | None) -> None:
        """
        Create 2 way link to next instruction (if you can)

        Next / Prev refers to location in trace (i.e. executed instruction +/- one instruction)
        not location in program

        :param next: Next executed instruction
        :type next: Trace
        """
        if next is not None:
            self.next = next
            self.next.prev = self

__all__ = [
    "TRACE",
    "Trace",
]
