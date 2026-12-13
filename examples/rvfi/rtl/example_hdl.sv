// Copyright 2026 Apheleia
//
// Description:
// PicoRV32 (RV32IMC) and 64K of memory from 0x8000_0000, loaded from the hex file given by +hex=.
// The core is built with RISCV_FORMAL, so has its RVFI : the testbench reads it from cpu.rvfi_*, or
// repacked on two retire channels from pack.rvfi_* (rvfi_pair.sv).

module example_hdl (
    input  logic clk,
    input  logic resetn
);

    localparam int unsigned BYTES = 65536;

    logic        mem_valid;
    logic        mem_instr;
    logic        mem_ready;
    logic [31:0] mem_addr;
    logic [31:0] mem_wdata;
    logic [ 3:0] mem_wstrb;
    logic [31:0] mem_rdata;

    rvfi_pair_pkg::rvfi_t retired;

    // Only the memory interface and the RVFI are used : the look-ahead, co-processor, interrupt, trace and
    // RVFI CSR outputs are left unconnected
    /* verilator lint_off PINMISSING */
    picorv32 #(
        .COMPRESSED_ISA (1),
        .ENABLE_MUL     (1),
        .ENABLE_DIV     (1),
        .REGS_INIT_ZERO (1),
        .PROGADDR_RESET (32'h8000_0000)
    ) cpu (
        .clk            (clk),
        .resetn         (resetn),
        .mem_valid      (mem_valid),
        .mem_instr      (mem_instr),
        .mem_ready      (mem_ready),
        .mem_addr       (mem_addr),
        .mem_wdata      (mem_wdata),
        .mem_wstrb      (mem_wstrb),
        .mem_rdata      (mem_rdata),
        .pcpi_wr        (1'b0),
        .pcpi_rd        (32'b0),
        .pcpi_wait      (1'b0),
        .pcpi_ready     (1'b0),
        .irq            (32'b0),
        .rvfi_valid     (retired.valid),
        .rvfi_order     (retired.order),
        .rvfi_insn      (retired.insn),
        .rvfi_trap      (retired.trap),
        .rvfi_halt      (retired.halt),
        .rvfi_intr      (retired.intr),
        .rvfi_mode      (retired.mode),
        .rvfi_ixl       (retired.ixl),
        .rvfi_rs1_addr  (retired.rs1_addr),
        .rvfi_rs2_addr  (retired.rs2_addr),
        .rvfi_rs1_rdata (retired.rs1_rdata),
        .rvfi_rs2_rdata (retired.rs2_rdata),
        .rvfi_rd_addr   (retired.rd_addr),
        .rvfi_rd_wdata  (retired.rd_wdata),
        .rvfi_pc_rdata  (retired.pc_rdata),
        .rvfi_pc_wdata  (retired.pc_wdata),
        .rvfi_mem_addr  (retired.mem_addr),
        .rvfi_mem_rmask (retired.mem_rmask),
        .rvfi_mem_wmask (retired.mem_wmask),
        .rvfi_mem_rdata (retired.mem_rdata),
        .rvfi_mem_wdata (retired.mem_wdata)
    );
    /* verilator lint_on PINMISSING */

    // Its outputs are read by the testbench, so are left unconnected
    /* verilator lint_off PINMISSING */
    rvfi_pair pack (
        .clk     (clk),
        .resetn  (resetn),
        .retired (retired)
    );
    /* verilator lint_on PINMISSING */

    // Memory, by byte from 0x8000_0000. The hex file is that of objcopy -O verilog, from address 0
    logic [7:0] ram [BYTES];
    string      hex;

    initial begin
        foreach (ram[i]) ram[i] = 8'h00;
        if ($value$plusargs("hex=%s", hex)) $readmemh(hex, ram);
        else $fatal(1, "no program : +hex=<file>");
    end

    // Each access is answered on the next cycle
    logic [15:0] base;
    assign base = {mem_addr[15:2], 2'b00};

    always_ff @(posedge clk) begin
        mem_ready <= 1'b0;
        if (resetn && mem_valid && !mem_ready) begin
            mem_ready <= 1'b1;
            mem_rdata <= {ram[base + 3], ram[base + 2], ram[base + 1], ram[base]};
            for (int b = 0; b < 4; b++)
                if (mem_wstrb[b]) ram[base + 16'(b)] <= mem_wdata[8 * b +: 8];
        end
    end

endmodule
