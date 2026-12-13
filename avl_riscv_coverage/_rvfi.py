# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library RISC-V Coverage : the trace of a core in a testbench, from its RVFI

"""
The trace of a core in a testbench, from its RISC-V Formal Interface (RVFI)

A testbench which has the RTL of a core needs no simulator log : the core reports each instruction
on its RVFI as it retires. :any:`RvfiMonitor` reads the RVFI of one hart and writes an :any:`RvfiItem`
for each instruction, on each of its retire channels. :any:`RvfiCoverage` gives each to a
:any:`Tracer`, as the parser of a log does, and samples the coverage packages when the test ends.
avl writes the coverage to coverage.json when the simulation ends, with any other coverage of the
testbench.

:doc:`../overview/testbench` explains how to add these to a testbench.

What the RVFI of a core does not report is not covered :

- the cause of a trap. An instruction which trapped is traced as not having completed, without its
  exception. An interrupt is not traced
- the floating point and vector registers : RVFI has only the integer registers. Their values, the
  rounding mode and the flags raised are left unknown, not taken to be zero
- CSR writes, except to the CSRs the monitor is given (``csrs``), which the core must have on its
  RVFI (``rvfi_csr_<name>_*``). The bits of a CSR a write neither writes nor reads keep the value the
  trace last had (0 before the CSR is first written)

The RVFI may retire several instructions a cycle (NRET in the specification). Its ``rvfi_order`` counts
from 0 after reset, as the specification has it.
"""

from __future__ import annotations

import avl
from cocotb.triggers import FallingEdge

from ._elf import INSTRUCTIONS
from ._setup import sample
from ._trace import TRACE
from ._tracer import Tracer, accessed

_FIELDS_ = ("valid", "order", "insn", "trap", "halt", "intr", "mode", "rs1_addr", "rs1_rdata", "rs2_addr", "rs2_rdata",
            "rd_addr", "rd_wdata", "pc_rdata", "pc_wdata", "mem_addr", "mem_rmask", "mem_wmask", "mem_rdata", "mem_wdata")


def _channel_(bits : str, channel : int, nret : int) -> str:
    """The bits of one retire channel of an RVFI signal, given most significant first : channel 0 is the least significant"""
    width = len(bits) // nret
    return bits[len(bits) - width * (channel + 1):len(bits) - width * channel]


def _int_(bits : str) -> int | None:
    """The value of bits, None if any is not 0 or 1"""
    return int(bits, 2) if bits and set(bits) <= {"0", "1"} else None


def _lanes_(bits : str, mask : int) -> int | None:
    """The bytes of bits a mask selects, the others zero. None if a selected bit is not 0 or 1"""
    value = 0
    for lane in range(len(bits) // 8):
        if mask >> lane & 1:
            byte = bits[len(bits) - 8 * (lane + 1):len(bits) - 8 * lane]
            if not set(byte) <= {"0", "1"}:
                return None
            value |= int(byte, 2) << (8 * lane)
    return value


def _first_(mask : int) -> int:
    """The lowest byte a mask selects"""
    return (mask & -mask).bit_length() - 1


class RvfiItem:
    """
    An instruction which retired, as the RVFI of its core reports it

    Each field holds the value of the RVFI signal ``rvfi_<field>`` (``insn``, ``pc_rdata``, ``mem_wmask`` ...),
    None if a bit of it was not 0 or 1. ``mem_wdata`` holds only the bytes ``mem_wmask`` selects. ``mode``
    is 3 (machine) where the core has no ``rvfi_mode``.
    """

    def __init__(self, core : int, values : dict[str, int | None], csrs : dict[str, tuple[int, int]]) -> None:
        """
        :param core: Core number
        :param values: Value of each RVFI signal the core has, by field
        :param csrs: Each CSR written, by name : (value after the write, mask of the bits of it which are known)
        """
        self.core = core
        """Core number"""
        self.csrs = csrs
        """Each CSR written, by name : (value after the write, mask of the bits of it which are known)"""
        for field in _FIELDS_:
            setattr(self, field, values.get(field))
        if "mode" not in values:
            self.mode = 3

    def accesses(self) -> list[tuple[int, int | None, int | None]]:
        """
        The accesses to memory, as the :any:`Tracer` is given them : (address, data, size in bytes), data and
        size None for a load. An atomic instruction has both, the load first

        A core may give the address aligned, with a mask of the bytes accessed and the data in their
        lanes, or the address of the first byte with the mask from bit 0 : both give the same access.
        A store whose data is not known is left out.
        """
        result = []
        if self.mem_addr is None:
            return result
        if self.mem_rmask:
            result.append((self.mem_addr + _first_(self.mem_rmask), None, None))
        if self.mem_wmask and self.mem_wdata is not None:
            shift, size = _first_(self.mem_wmask), bin(self.mem_wmask).count("1")
            result.append((self.mem_addr + shift, (self.mem_wdata >> (8 * shift)) & ((1 << (8 * size)) - 1), size))
        return result


class RvfiMonitor(avl.Monitor):
    """
    Writes an :any:`RvfiItem` to ``item_export`` for each instruction which retires on the RVFI of a hart

    Factory variables :

    - ``hdl`` : the handle which has the ``rvfi_*`` signals, usually the instance of the core. The number of
      retire channels (NRET) is the width of ``rvfi_valid``, and each signal holds one field for each
    - ``clk`` : the clock of the core. The RVFI is read on its falling edge, half a cycle after the core drove it
    - ``core`` : core number of the hart (default 0). Each hart of a testbench has its own
    - ``csrs`` : names of the CSRs whose writes are traced, each of which the core has on its RVFI as
      ``rvfi_csr_<name>_rmask``, ``_rdata``, ``_wmask`` and ``_wdata`` (default none)
    """

    def __init__(self, name : str, parent : avl.Component) -> None:
        super().__init__(name, parent)
        path = self.get_full_name()
        self.hdl = avl.Factory.get_variable(f"{path}.hdl", None)
        self.clk = avl.Factory.get_variable(f"{path}.clk", None)
        self.core = avl.Factory.get_variable(f"{path}.core", 0)
        self.csrs = avl.Factory.get_variable(f"{path}.csrs", [])

    @staticmethod
    def _csr_(rmask : int | None, rdata : int | None, wmask : int | None, wdata : int | None) -> tuple[int, int] | None:
        """
        A CSR after a write : (value, mask of the bits known), the bits written and those read. None if it
        was not written, or what was written is not known
        """
        if not wmask or wdata is None:
            return None
        if rmask is None or rdata is None:
            rmask, rdata = 0, 0
        return (wdata & wmask) | (rdata & rmask & ~wmask), wmask | rmask

    def _item_(self, bits : dict[str, str], csrs : dict[str, list[str]], channel : int, nret : int) -> RvfiItem:
        """The instruction retired on one channel, from the bits of every signal"""
        values = {f: _int_(_channel_(b, channel, nret)) for f, b in bits.items() if f != "mem_wdata"}
        if "mem_wdata" in bits:
            values["mem_wdata"] = _lanes_(_channel_(bits["mem_wdata"], channel, nret), values.get("mem_wmask") or 0)
        written = {}
        for c, parts in csrs.items():
            csr = self._csr_(*(_int_(_channel_(p, channel, nret)) for p in parts))
            if csr is not None:
                written[c] = csr
        return RvfiItem(self.core, values, written)

    async def run_phase(self) -> None:
        signals = {f: getattr(self.hdl, f"rvfi_{f}") for f in _FIELDS_ if hasattr(self.hdl, f"rvfi_{f}")}
        csrs = {c: [getattr(self.hdl, f"rvfi_csr_{c}_{s}") for s in ("rmask", "rdata", "wmask", "wdata")] for c in self.csrs}

        while True:
            await FallingEdge(self.clk)
            valid = str(signals["valid"].value)
            if "1" not in valid:
                continue
            nret = len(valid)
            bits = {f: str(s.value) for f, s in signals.items()}
            parts = {c: [str(s.value) for s in ss] for c, ss in csrs.items()}
            # Channel 0 first : an instruction is given before those which retire on a higher channel in the same cycle
            for channel in range(nret):
                if _channel_(valid, channel, nret) == "1":
                    self.item_export.write(self._item_(bits, parts, channel, nret))


class RvfiCoverage(avl.Component):
    """
    Builds the trace from the :any:`RvfiItem` written to ``items``, and samples the coverage packages in the report phase

    Build it after :any:`_setup.setup` : building it starts a new trace (:any:`Tracer`) of the elf file setup read,
    and drops any trace before it. A testbench has one, whatever the number of harts.

    Instructions are traced in the order of ``rvfi_order``, from 0, whatever the order they arrive in. A load
    is traced at the address its base register and offset give, as a core may give the mask of the
    whole word for a narrower load (PicoRV32 does).
    """

    def __init__(self, name : str, parent : avl.Component) -> None:
        super().__init__(name, parent)
        self.items = avl.List()
        """The instructions which retired : connect the ``item_export`` of each :any:`RvfiMonitor` here"""
        self.tracer = Tracer()
        self.stats = {}
        """Number of instructions which were traced, ignored (outside the elf file), modified (differ from the elf file), committed and trapped"""
        self.sampled = 0
        """Number of instructions sampled"""
        self._held_ = {}        # core -> {order : item}, until the instructions before have arrived
        self._next_ = {}        # core -> order of the next instruction to trace
        self._written_ = {}     # core -> names of the CSRs seen written
        self._fp_ = {}          # trace element -> (frm known, fflags known) before it, where either is not
        self._warned_ = set()

    def _warn_(self, kind : str, msg : str) -> None:
        """Warn once of each kind"""
        if kind not in self._warned_:
            self._warned_.add(kind)
            self.warning(msg)

    def _receive_(self, item : RvfiItem) -> None:
        """Hold an instruction until those before it in rvfi_order have arrived, then trace them in order"""
        if item.order is None:
            self.retire(item)
            return
        order = self._next_.get(item.core, 0)
        if item.order < order:
            self._warn_("order", f"core {item.core} : an instruction whose rvfi_order was already traced is not traced (order {item.order})")
            return
        held = self._held_.setdefault(item.core, {})
        held[item.order] = item
        while order in held:
            self.retire(held.pop(order))
            order += 1
        self._next_[item.core] = order

    def retire(self, item : RvfiItem) -> None:
        """Give an instruction which retired to the tracer"""
        if item.insn is None or item.pc_rdata is None:
            self._warn_("unknown", f"core {item.core} : an instruction whose rvfi_insn or rvfi_pc_rdata is not known is not traced")
            return
        size = 4 if item.insn & 3 == 3 else 2
        encoding = item.insn & ((1 << (8 * size)) - 1)

        # The source registers, as the core read them
        self.tracer.registers(item.core, {f"x{a}": v for a, v in ((item.rs1_addr, item.rs1_rdata), (item.rs2_addr, item.rs2_rdata))
                                          if a and v is not None})

        # Whether the rounding mode and the flags are known before the instruction : a write of them has been seen
        written = self._written_.setdefault(item.core, set())
        known = (bool({"frm", "fcsr"} & written), bool({"fflags", "fcsr"} & written))
        last = self.tracer.last(item.core)

        if item.trap:
            self.tracer.fetch(item.core, item.pc_rdata, encoding)
            self.tracer.trap(item.core, item.mode, item.pc_rdata)
        else:
            self._commit_(item, size, encoding)
        written |= item.csrs.keys()

        trace = self.tracer.last(item.core)
        if trace is not last and not all(known):
            self._fp_[trace] = known

    def _commit_(self, item : RvfiItem, size : int, encoding : int) -> None:
        """Give an instruction which completed to the tracer"""
        if item.mem_wmask and item.mem_wdata is None:
            self._warn_("store", f"core {item.core} : a store whose rvfi_mem_wdata is not known is not traced as a store")
        mem = item.accesses()
        instr = INSTRUCTIONS.get(item.pc_rdata)
        if item.mem_rmask and item.rs1_addr is not None and item.rs1_rdata is not None and instr is not None and instr.encoding_bytes == encoding:
            load = accessed(instr, {f"x{item.rs1_addr}": item.rs1_rdata, "x0": 0}, {})
            if load and load[0][1] is None:
                # In place of the load of the masks, or as the only load where the address was not known
                mem[:1 if mem and mem[0][1] is None else 0] = load[:1]

        # Each CSR written : the bits the RVFI gives, the others as the trace last had them
        csrs = {name: (value & known) | (self.tracer.csr(item.core, name) & ~known) for name, (value, known) in item.csrs.items()}

        writes = {f"x{item.rd_addr}": item.rd_wdata} if item.rd_addr and item.rd_wdata is not None else {}
        self.tracer.commit(item.core, item.mode, item.pc_rdata, encoding, size, writes, csrs, mem)

    def _unknown_(self) -> None:
        """
        Leave unknown what the RVFI does not report : the floating point registers, and the rounding mode and
        the flags of an instruction before which no write of them was seen on its hart
        """
        for core in TRACE:
            trace = TRACE[core]
            while trace is not None:
                operands = trace.instr.encoding.operands
                trace.src = {n: v for n, v in trace.src.items() if n not in operands or operands[n].kind != "f"}
                frm, fflags = self._fp_.get(trace, (True, True))
                trace.frm = trace.frm if frm else None
                trace.fflags = trace.fflags if fflags else None
                trace = trace.next

    async def run_phase(self) -> None:
        while True:
            self._receive_(await self.items.blocking_get())

    async def report_phase(self) -> None:
        while len(self.items):
            self._receive_(self.items.pop(0))
        lost = sum(len(held) for held in self._held_.values())
        if lost:
            self.warning(f"{lost} instructions are not traced : an instruction before them in rvfi_order never arrived")
        self.stats = self.tracer.end()
        self._unknown_()
        self.sampled = sample()
        self.info(f"{self.stats['traced']} instructions traced ({self.stats['ignored']} outside the elf ignored, "
                  f"{self.stats['trapped']} trapped), {self.sampled} sampled")
        if self.stats["traced"] == 0:
            self.fatal("no instruction of the elf file was traced : is it the program the core executes?")


__all__ = [
    "RvfiCoverage",
    "RvfiItem",
    "RvfiMonitor",
    ]
