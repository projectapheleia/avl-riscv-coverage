// Copyright 2026 Apheleia
//
// Description:
// The RVFI of PicoRV32 given on two retire channels (NRET = 2), to test the monitor of such an RVFI.
// Each instruction is held until the next retires, and both are given in the same cycle, channel 0 the
// earlier. One whose rvfi_order is 2 more than a multiple of 3, with none held, is given alone on
// channel 0, so that cycles with one channel valid are tested too : instructions 0 and 1 are given
// together, 2 alone, 3 and 4 together, 5 alone ... The testbench reads the RVFI from pack.rvfi_* (+nret=2).

package rvfi_pair_pkg;

    // One instruction retired on the RVFI of PicoRV32
    typedef struct packed {
        logic        valid;
        logic [63:0] order;
        logic [31:0] insn;
        logic        trap;
        logic        halt;
        logic        intr;
        logic [ 1:0] mode;
        logic [ 1:0] ixl;
        logic [ 4:0] rs1_addr;
        logic [ 4:0] rs2_addr;
        logic [31:0] rs1_rdata;
        logic [31:0] rs2_rdata;
        logic [ 4:0] rd_addr;
        logic [31:0] rd_wdata;
        logic [31:0] pc_rdata;
        logic [31:0] pc_wdata;
        logic [31:0] mem_addr;
        logic [ 3:0] mem_rmask;
        logic [ 3:0] mem_wmask;
        logic [31:0] mem_rdata;
        logic [31:0] mem_wdata;
    } rvfi_t;

endpackage

module rvfi_pair
    import rvfi_pair_pkg::*;
(
    input  logic         clk,
    input  logic         resetn,
    input  rvfi_t        retired,

    output logic [  1:0] rvfi_valid,
    output logic [127:0] rvfi_order,
    output logic [ 63:0] rvfi_insn,
    output logic [  1:0] rvfi_trap,
    output logic [  1:0] rvfi_halt,
    output logic [  1:0] rvfi_intr,
    output logic [  3:0] rvfi_mode,
    output logic [  3:0] rvfi_ixl,
    output logic [  9:0] rvfi_rs1_addr,
    output logic [  9:0] rvfi_rs2_addr,
    output logic [ 63:0] rvfi_rs1_rdata,
    output logic [ 63:0] rvfi_rs2_rdata,
    output logic [  9:0] rvfi_rd_addr,
    output logic [ 63:0] rvfi_rd_wdata,
    output logic [ 63:0] rvfi_pc_rdata,
    output logic [ 63:0] rvfi_pc_wdata,
    output logic [ 63:0] rvfi_mem_addr,
    output logic [  7:0] rvfi_mem_rmask,
    output logic [  7:0] rvfi_mem_wmask,
    output logic [ 63:0] rvfi_mem_rdata,
    output logic [ 63:0] rvfi_mem_wdata
);

    rvfi_t held;    // Waiting for the next instruction
    rvfi_t ch0;     // Given this cycle on channel 0
    rvfi_t ch1;     // ... and on channel 1

    always_ff @(posedge clk) begin
        ch0 <= '0;
        ch1 <= '0;
        if (!resetn) begin
            held <= '0;
        end else if (retired.valid) begin
            if (held.valid) begin
                ch0  <= held;
                ch1  <= retired;
                held <= '0;
            end else if (retired.order % 3 == 2) begin
                ch0  <= retired;
            end else begin
                held <= retired;
            end
        end
    end

    // Each signal holds the field of channel 1 above that of channel 0
    assign rvfi_valid     = {ch1.valid,     ch0.valid};
    assign rvfi_order     = {ch1.order,     ch0.order};
    assign rvfi_insn      = {ch1.insn,      ch0.insn};
    assign rvfi_trap      = {ch1.trap,      ch0.trap};
    assign rvfi_halt      = {ch1.halt,      ch0.halt};
    assign rvfi_intr      = {ch1.intr,      ch0.intr};
    assign rvfi_mode      = {ch1.mode,      ch0.mode};
    assign rvfi_ixl       = {ch1.ixl,       ch0.ixl};
    assign rvfi_rs1_addr  = {ch1.rs1_addr,  ch0.rs1_addr};
    assign rvfi_rs2_addr  = {ch1.rs2_addr,  ch0.rs2_addr};
    assign rvfi_rs1_rdata = {ch1.rs1_rdata, ch0.rs1_rdata};
    assign rvfi_rs2_rdata = {ch1.rs2_rdata, ch0.rs2_rdata};
    assign rvfi_rd_addr   = {ch1.rd_addr,   ch0.rd_addr};
    assign rvfi_rd_wdata  = {ch1.rd_wdata,  ch0.rd_wdata};
    assign rvfi_pc_rdata  = {ch1.pc_rdata,  ch0.pc_rdata};
    assign rvfi_pc_wdata  = {ch1.pc_wdata,  ch0.pc_wdata};
    assign rvfi_mem_addr  = {ch1.mem_addr,  ch0.mem_addr};
    assign rvfi_mem_rmask = {ch1.mem_rmask, ch0.mem_rmask};
    assign rvfi_mem_wmask = {ch1.mem_wmask, ch0.mem_wmask};
    assign rvfi_mem_rdata = {ch1.mem_rdata, ch0.mem_rdata};
    assign rvfi_mem_wdata = {ch1.mem_wdata, ch0.mem_wdata};

endmodule
