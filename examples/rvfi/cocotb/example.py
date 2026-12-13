# Copyright 2026 Apheleia
#
# Description:
# The coverage of a core in a testbench, from its RVFI. PicoRV32 runs the elf given by +elf= (loaded
# into its memory from +hex=) until it writes tohost. Its monitor gives each instruction which
# retires to the coverage, which avl writes to coverage.json as the simulation ends. With +nret=2 the
# monitor reads the RVFI repacked on two retire channels (rtl/rvfi_pair.sv).

import avl
import avl_riscv_coverage as rc
import cocotb
from elftools.elf.elffile import ELFFile


def symbol(elf: str, name: str) -> int:
    """Address of a symbol of the elf file"""
    with open(elf, "rb") as f:
        return ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name(name)[0]["st_value"]


class example_env(avl.Env):
    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl", None)
        self.tohost = avl.Factory.get_variable(f"{self.get_full_name()}.tohost", None)

        self.monitor = rc.RvfiMonitor("monitor", self)
        self.coverage = rc.RvfiCoverage("coverage", self)
        self.retired = avl.List()
        self.monitor.item_export.connect(self.coverage.items)
        self.monitor.item_export.connect(self.retired)

    async def run_phase(self):
        self.raise_objection()
        cocotb.start_soon(self.clock(self.hdl.clk, 100))
        cocotb.start_soon(self.timeout(1, "ms"))
        await self.sync_reset(self.hdl.clk, self.hdl.resetn, 10, active_high=False)

        # The test writes its exit code to tohost, then jumps to itself (start.S : 1: j 1b)
        code = None
        while True:
            item = await self.retired.blocking_get()
            if item.mem_wmask and item.accesses()[0][0] == self.tohost:
                code = item.accesses()[0][1] >> 1
            if code is not None and item.pc_wdata == item.pc_rdata:
                break
        assert code == 0, f"the test failed : exit code {code}"
        self.drop_objection()

    async def report_phase(self):
        # Every instruction which retired is of the elf, and completed
        assert self.coverage.stats["traced"] > 0
        assert self.coverage.stats["ignored"] == 0, self.coverage.stats
        assert self.coverage.stats["trapped"] == 0


@cocotb.test
async def test(dut):
    """PicoRV32 runs a program; its coverage is collected from its RVFI"""
    elf = cocotb.plusargs["elf"]
    rc.setup(elf)

    avl.Factory.set_variable("env.hdl", dut)
    avl.Factory.set_variable("env.tohost", symbol(elf, "tohost"))
    avl.Factory.set_variable("env.monitor.hdl", dut.pack if cocotb.plusargs.get("nret") == "2" else dut.cpu)
    avl.Factory.set_variable("env.monitor.clk", dut.clk)

    e = example_env("env", None)
    await e.start()
