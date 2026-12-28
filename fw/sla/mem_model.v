// Simulation only: stands in for ddr_pair (MIG controllers and DDR2 chips), which is far too slow to simulate.
// FIFO sizes as in the MCB; the memory takes or gives 0.6 words per clock with refresh pauses and random stalls.
`timescale 1ns / 1ps
module mem_chip #(parameter BW = 6) (input clk, input cmd_en, input [2:0] instr, input [5:0] bl, input [29:0] addr, output cmd_full,
    input wr_en, input [127:0] wd, output [6:0] wr_count, input rd_en, output [127:0] rd, output rd_empty);
    reg [127:0] mem [0:(32<<BW)-1]; reg [127:0] wf [0:63], rf [0:63]; reg [38:0] cf [0:3];
    integer wn = 0, wi = 0, wo = 0, rn = 0, ri = 0, ro = 0, cn = 0, ci = 0, co = 0, k = 0, lat = 0, t = 0; reg act = 0; reg [38:0] c; reg fault = 0;
    assign wr_count = wn; assign rd_empty = rn == 0; assign rd = rn == 0 ? 128'hx : rf[ro]; assign cmd_full = cn == 4;
    task bad(input [8*24:1] w); begin if (!fault) $display("FAIL memory %0s at %0t", w, $time); fault = 1; end endtask
    always @(posedge clk) begin : go
        integer dw, dr, dc; dw = 0; dr = 0; dc = 0; t = t + 1;
        if (wr_en) begin if (wn == 64) bad("write overflow"); wf[wi] = wd; wi = (wi + 1) & 63; dw = dw + 1; end
        if (cmd_en) begin if (cn == 4) bad("command overflow"); cf[ci] = {instr, bl, addr}; ci = (ci + 1) & 3; dc = dc + 1;
            if (addr[3:0] != 0 || addr >= (512 << BW)) bad("address"); if (instr == 0 && wn + dw < bl + 1) bad("command before data"); end
        if (rd_en) begin if (rn == 0) bad("read while empty"); ro = (ro + 1) & 63; dr = dr - 1; end
        if (lat > 0) lat = lat - 1;
        else if (t % 975 < 40 || ($random & 1023) == 0) begin if (($random & 1023) == 0) lat = 60; end          // refresh, calibration
        else if (!act) begin if (cn > 0) begin c = cf[co]; co = (co + 1) & 3; dc = dc - 1; act = 1; k = 0; lat = c[38:36] ? 20 : 2; end end
        else if (t % 5 < 3) begin
            if (c[38:36] == 0) begin if (wn == 0) bad("underrun"); mem[c[29:4] + k] = wf[wo]; wo = (wo + 1) & 63; dw = dw - 1; k = k + 1; end
            else begin if (rn == 64) bad("read overflow"); rf[ri] = mem[c[29:4] + k]; ri = (ri + 1) & 63; dr = dr + 1; k = k + 1; end
            if (k > c[35:30]) act = 0;
        end
        wn <= wn + dw; rn <= rn + dr; cn <= cn + dc;
    end
endmodule
module ddr_pair #(parameter C1_MEMCLK_PERIOD = 0, C3_MEMCLK_PERIOD = 0, BW = 6) (
    input c1_sys_clk, c1_sys_rst_i, c3_sys_clk, c3_sys_rst_i, output c1_clk0, c1_rst0, c3_clk0, c3_rst0, clk25, output reg c1_calib_done, output reg c3_calib_done,
    inout [15:0] mcb1_dram_dq,
    inout [12:0] mcb1_dram_a,
    inout [2:0] mcb1_dram_ba,
    inout  mcb1_dram_ras_n,
    inout  mcb1_dram_cas_n,
    inout  mcb1_dram_we_n,
    inout  mcb1_dram_odt,
    inout  mcb1_dram_cke,
    inout  mcb1_dram_dm,
    inout  mcb1_dram_udqs,
    inout  mcb1_dram_udqs_n,
    inout  mcb1_rzq,
    inout  mcb1_dram_udm,
    inout  mcb1_dram_dqs,
    inout  mcb1_dram_dqs_n,
    inout  mcb1_dram_ck,
    inout  mcb1_dram_ck_n,
    inout [15:0] mcb3_dram_dq,
    inout [12:0] mcb3_dram_a,
    inout [2:0] mcb3_dram_ba,
    inout  mcb3_dram_ras_n,
    inout  mcb3_dram_cas_n,
    inout  mcb3_dram_we_n,
    inout  mcb3_dram_odt,
    inout  mcb3_dram_cke,
    inout  mcb3_dram_dm,
    inout  mcb3_dram_udqs,
    inout  mcb3_dram_udqs_n,
    inout  mcb3_rzq,
    inout  mcb3_dram_udm,
    inout  mcb3_dram_dqs,
    inout  mcb3_dram_dqs_n,
    inout  mcb3_dram_ck,
    inout  mcb3_dram_ck_n,
    input c1_p0_cmd_clk, c1_p0_cmd_en, input [2:0] c1_p0_cmd_instr, input [5:0] c1_p0_cmd_bl, input [29:0] c1_p0_cmd_byte_addr, output c1_p0_cmd_empty, c1_p0_cmd_full,
    input c1_p0_wr_clk, c1_p0_wr_en, input [15:0] c1_p0_wr_mask, input [127:0] c1_p0_wr_data, output c1_p0_wr_full, c1_p0_wr_empty, output [6:0] c1_p0_wr_count,
    output c1_p0_wr_underrun, c1_p0_wr_error, input c1_p0_rd_clk, c1_p0_rd_en, output [127:0] c1_p0_rd_data, output c1_p0_rd_full, c1_p0_rd_empty,
    output [6:0] c1_p0_rd_count, output c1_p0_rd_overflow, c1_p0_rd_error,
    input c3_p0_cmd_clk, c3_p0_cmd_en, input [2:0] c3_p0_cmd_instr, input [5:0] c3_p0_cmd_bl, input [29:0] c3_p0_cmd_byte_addr, output c3_p0_cmd_empty, c3_p0_cmd_full,
    input c3_p0_wr_clk, c3_p0_wr_en, input [15:0] c3_p0_wr_mask, input [127:0] c3_p0_wr_data, output c3_p0_wr_full, c3_p0_wr_empty, output [6:0] c3_p0_wr_count,
    output c3_p0_wr_underrun, c3_p0_wr_error, input c3_p0_rd_clk, c3_p0_rd_en, output [127:0] c3_p0_rd_data, output c3_p0_rd_full, c3_p0_rd_empty,
    output [6:0] c3_p0_rd_count, output c3_p0_rd_overflow, c3_p0_rd_error);
    reg c25 = 0; always #20 c25 = ~c25; assign clk25 = c25;
    reg r0 = 1; initial #300 r0 = 0; assign c1_rst0 = r0;
    initial begin c1_calib_done = 0; c3_calib_done = 0; #20000 c1_calib_done = 1; #3000 c3_calib_done = 1; end
    mem_chip #(.BW(BW)) m1 (c1_p0_cmd_clk, c1_p0_cmd_en, c1_p0_cmd_instr, c1_p0_cmd_bl, c1_p0_cmd_byte_addr, c1_p0_cmd_full, c1_p0_wr_en, c1_p0_wr_data,
        c1_p0_wr_count, c1_p0_rd_en, c1_p0_rd_data, c1_p0_rd_empty);
    mem_chip #(.BW(BW)) m3 (c3_p0_cmd_clk, c3_p0_cmd_en, c3_p0_cmd_instr, c3_p0_cmd_bl, c3_p0_cmd_byte_addr, c3_p0_cmd_full, c3_p0_wr_en, c3_p0_wr_data,
        c3_p0_wr_count, c3_p0_rd_en, c3_p0_rd_data, c3_p0_rd_empty);
endmodule
