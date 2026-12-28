`timescale 1ps/1ps
module tb;
    reg clk100 = 0; always #5000 clk100 = ~clk100;
    tri1 sda;
    wire [15:0] mcb1_dram_dq;
    wire [12:0] mcb1_dram_a;
    wire [2:0] mcb1_dram_ba;
    wire  mcb1_dram_ras_n;
    wire  mcb1_dram_cas_n;
    wire  mcb1_dram_we_n;
    wire  mcb1_dram_odt;
    wire  mcb1_dram_cke;
    wire  mcb1_dram_dm;
    wire  mcb1_dram_udqs;
    wire  mcb1_dram_udqs_n;
    wire  mcb1_rzq;
    wire  mcb1_dram_udm;
    wire  mcb1_dram_dqs;
    wire  mcb1_dram_dqs_n;
    wire  mcb1_dram_ck;
    wire  mcb1_dram_ck_n;
    wire [15:0] mcb3_dram_dq;
    wire [12:0] mcb3_dram_a;
    wire [2:0] mcb3_dram_ba;
    wire  mcb3_dram_ras_n;
    wire  mcb3_dram_cas_n;
    wire  mcb3_dram_we_n;
    wire  mcb3_dram_odt;
    wire  mcb3_dram_cke;
    wire  mcb3_dram_dm;
    wire  mcb3_dram_udqs;
    wire  mcb3_dram_udqs_n;
    wire  mcb3_rzq;
    wire  mcb3_dram_udm;
    wire  mcb3_dram_dqs;
    wire  mcb3_dram_dqs_n;
    wire  mcb3_dram_ck;
    wire  mcb3_dram_ck_n;

    ddr_top #(.SIM("TRUE")) top (.clk100(clk100), .scl(1'b1), .sda(sda), .ifclk(), .ep6sel(), .slrd_n(), .slwr_n(),
        .mcb1_dram_dq(mcb1_dram_dq),
        .mcb1_dram_a(mcb1_dram_a),
        .mcb1_dram_ba(mcb1_dram_ba),
        .mcb1_dram_ras_n(mcb1_dram_ras_n),
        .mcb1_dram_cas_n(mcb1_dram_cas_n),
        .mcb1_dram_we_n(mcb1_dram_we_n),
        .mcb1_dram_odt(mcb1_dram_odt),
        .mcb1_dram_cke(mcb1_dram_cke),
        .mcb1_dram_dm(mcb1_dram_dm),
        .mcb1_dram_udqs(mcb1_dram_udqs),
        .mcb1_dram_udqs_n(mcb1_dram_udqs_n),
        .mcb1_rzq(mcb1_rzq),
        .mcb1_dram_udm(mcb1_dram_udm),
        .mcb1_dram_dqs(mcb1_dram_dqs),
        .mcb1_dram_dqs_n(mcb1_dram_dqs_n),
        .mcb1_dram_ck(mcb1_dram_ck),
        .mcb1_dram_ck_n(mcb1_dram_ck_n),
        .mcb3_dram_dq(mcb3_dram_dq),
        .mcb3_dram_a(mcb3_dram_a),
        .mcb3_dram_ba(mcb3_dram_ba),
        .mcb3_dram_ras_n(mcb3_dram_ras_n),
        .mcb3_dram_cas_n(mcb3_dram_cas_n),
        .mcb3_dram_we_n(mcb3_dram_we_n),
        .mcb3_dram_odt(mcb3_dram_odt),
        .mcb3_dram_cke(mcb3_dram_cke),
        .mcb3_dram_dm(mcb3_dram_dm),
        .mcb3_dram_udqs(mcb3_dram_udqs),
        .mcb3_dram_udqs_n(mcb3_dram_udqs_n),
        .mcb3_rzq(mcb3_rzq),
        .mcb3_dram_udm(mcb3_dram_udm),
        .mcb3_dram_dqs(mcb3_dram_dqs),
        .mcb3_dram_dqs_n(mcb3_dram_dqs_n),
        .mcb3_dram_ck(mcb3_dram_ck),
        .mcb3_dram_ck_n(mcb3_dram_ck_n));
    ddr2_model_c1 m1 (.ck(mcb1_dram_ck), .ck_n(mcb1_dram_ck_n), .cke(mcb1_dram_cke), .cs_n(1'b0), .ras_n(mcb1_dram_ras_n), .cas_n(mcb1_dram_cas_n),
        .we_n(mcb1_dram_we_n), .dm_rdqs({mcb1_dram_udm, mcb1_dram_dm}), .ba(mcb1_dram_ba), .addr(mcb1_dram_a), .dq(mcb1_dram_dq),
        .dqs({mcb1_dram_udqs, mcb1_dram_dqs}), .dqs_n({mcb1_dram_udqs_n, mcb1_dram_dqs_n}), .rdqs_n(), .odt(mcb1_dram_odt));
    ddr2_model_c3 m3 (.ck(mcb3_dram_ck), .ck_n(mcb3_dram_ck_n), .cke(mcb3_dram_cke), .cs_n(1'b0), .ras_n(mcb3_dram_ras_n), .cas_n(mcb3_dram_cas_n),
        .we_n(mcb3_dram_we_n), .dm_rdqs({mcb3_dram_udm, mcb3_dram_dm}), .ba(mcb3_dram_ba), .addr(mcb3_dram_a), .dq(mcb3_dram_dq),
        .dqs({mcb3_dram_udqs, mcb3_dram_dqs}), .dqs_n({mcb3_dram_udqs_n, mcb3_dram_dqs_n}), .rdqs_n(), .odt(mcb3_dram_odt));

    integer fails = 0;
    task w(input [5:0] a, input [31:0] d); begin
        @(negedge top.clk25); force top.wa = a; force top.wd = d; force top.wr = 1'b1; @(negedge top.clk25); force top.wr = 1'b0;
    end endtask
    // both chips; expects the given number of wrong words
    task run(input [7:0] mode, input [17:0] f, input [18:0] n, input [31:0] bad); begin
        w(31, f); w(32, n); w(30, mode); w(30, mode | 3); #400000;
        while (top.busy !== 0) #100000;
        $display("TB mode %h first %h n %0d: wrong %0d %0d, compared %0d %0d, at %h %h, pins %h %h, beats %h %h, clocks w %0d r %0d, faults %h", mode, f, n,
            top.err0, top.err1, top.words0, top.words1, top.ea0, top.ea1, top.dq0, top.dq1, top.bt0, top.bt1, top.tw0, top.tr0, top.fes);
        if (top.err0 !== bad || top.err1 !== bad || top.words0 !== (mode[3] ? n * 32 : 0) || top.words1 !== top.words0 || top.fes !== 0) begin
            fails = fails + 1; $display("FAIL run %h", mode); end
    end endtask
    initial begin
        w(33, 32'hC3A5_0F1E);
        while (top.cal !== 2'b11) begin #1000000; if ($time > 64'd900_000_000) begin $display("FAIL no calibration %b", top.cal); $finish; end end
        $display("TB calibrated at %0d ns", $time / 1000);
        #1000000;
        run(8'h0C, 18'h00000, 16, 0);       // hash
        run(8'h1C, 18'h3FFF8, 8, 0);        // inverse, the last addresses of the chip
        run(8'h2C, 18'h15554, 8, 0);        // all pins toggling
        run(8'h3C, 18'h2AAA8, 8, 0);        // address
        run(8'h8C, 18'h00100, 2, 1);        // one wrong bit: must be found, and in the right place
        if (top.ea0 !== 23'h2005 || top.ea1 !== 23'h2005 || top.dq0 !== 16'h2000 || top.bt0 !== 8'h10) begin fails = fails + 1; $display("FAIL place"); end
        run(8'h08, 18'h00000, 16, 0);       // the first area is untouched
        run(8'h18, 18'h00000, 2, 64);       // wrong pattern: every word must be wrong
        if (top.dq0 !== 16'hFFFF || top.bt1 !== 8'hFF) begin fails = fails + 1; $display("FAIL all pins"); end
        if (fails == 0) $display("TB OK"); else $display("TB FAILED %0d", fails);
        $finish;
    end
endmodule
