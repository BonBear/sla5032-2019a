// SLA5032 2019A: test of both DDR2 chips (128 MB each). Same registers over I2C as the capture bitstream; the FX2 firmware is untouched.
// The module header and the controller's connections were written by a script from the generated MIG files.
//
//  R21 ID   R30 control: b0/b1 start chip 0/1 (0->1), b2 write, b3 read, b5:4 pattern, b6 reset controllers, b7 inject a wrong bit
//  R31 first burst (512 bytes)   R32 number of bursts   R33 seed
//  R34 status: b0/b1 calibrated, b2/b3 busy, b4 PLL locks, b15:8 FIFO faults since reset (4 per chip)
//  R40.. chip 0, R48.. chip 1: +0 wrong words, +1 compared words, +2 first wrong word, +3 wrong pins | beats << 16, +4 write clocks, +5 read clocks
//  chip 0 is on the bank 3 side of the FPGA, chip 1 on the bank 1 side
`default_nettype none
module ddr_top #(parameter SIM = "FALSE", parameter PS = 4000) (
    input  wire        clk100,
    input  wire        scl,
    inout  wire        sda,
    output wire        ifclk, ep6sel, slrd_n, slwr_n,
    inout  wire [15:0] mcb1_dram_dq,
    output wire [12:0] mcb1_dram_a,
    output wire [2:0]  mcb1_dram_ba,
    output wire        mcb1_dram_ras_n,
    output wire        mcb1_dram_cas_n,
    output wire        mcb1_dram_we_n,
    output wire        mcb1_dram_odt,
    output wire        mcb1_dram_cke,
    output wire        mcb1_dram_dm,
    inout  wire        mcb1_dram_udqs,
    inout  wire        mcb1_dram_udqs_n,
    inout  wire        mcb1_rzq,
    output wire        mcb1_dram_udm,
    inout  wire        mcb1_dram_dqs,
    inout  wire        mcb1_dram_dqs_n,
    output wire        mcb1_dram_ck,
    output wire        mcb1_dram_ck_n,
    inout  wire [15:0] mcb3_dram_dq,
    output wire [12:0] mcb3_dram_a,
    output wire [2:0]  mcb3_dram_ba,
    output wire        mcb3_dram_ras_n,
    output wire        mcb3_dram_cas_n,
    output wire        mcb3_dram_we_n,
    output wire        mcb3_dram_odt,
    output wire        mcb3_dram_cke,
    output wire        mcb3_dram_dm,
    inout  wire        mcb3_dram_udqs,
    inout  wire        mcb3_dram_udqs_n,
    inout  wire        mcb3_rzq,
    output wire        mcb3_dram_udm,
    inout  wire        mcb3_dram_dqs,
    inout  wire        mcb3_dram_dqs_n,
    output wire        mcb3_dram_ck,
    output wire        mcb3_dram_ck_n
);
    wire clk, clk25, rst0;
    wire [1:0] cal, cmd_en, cmd_full, wr_en, wfull, wempty, rd_en, rfull, rempty, busy;
    wire [7:0] fe;
    ODDR2 ifo (.Q(ifclk), .C0(clk25), .C1(~clk25), .CE(1'b1), .D0(1'b0), .D1(1'b1), .R(1'b0), .S(1'b0));
    assign ep6sel = 1'b1, slrd_n = 1'b1, slwr_n = 1'b1;

    wire        wr;
    wire [5:0]  wa, ra;
    wire [31:0] wd;
    reg  [31:0] rd;
    wire        sda_low;
    assign sda = sda_low ? 1'b0 : 1'bz;
    i2c_regs i2c (.clk(clk25), .rst(1'b0), .scl(scl), .sda(sda), .sda_low(sda_low), .wr(wr), .wa(wa), .wd(wd), .ra(ra), .rd(rd));
    reg  [7:0]  ctl = 0;
    reg  [17:0] first = 0;
    reg  [18:0] count = 0;
    reg  [31:0] seed = 0;
    reg         rsti = 0;
    always @(posedge clk25) begin
        rsti <= ctl[6];
        if (wr) case (wa)
            6'd30: ctl <= wd[7:0];
            6'd31: first <= wd[17:0];
            6'd32: count <= wd[18:0];
            6'd33: seed <= wd;
            default: ;
        endcase
    end
    // starts: synchronised one step later than the settings they belong to
    (* ASYNC_REG = "TRUE" *) reg [1:0] g0 = 0, g1 = 0, c0 = 0, c1 = 0;
    reg  [1:0]  g2 = 0, g3 = 0, calb = 0, go = 0;
    always @(posedge clk) begin
        g0 <= ctl[1:0]; g1 <= g0; g2 <= g1; g3 <= g2;
        c0 <= cal; c1 <= c0; calb <= c1;
        go <= g2 & ~g3 & calb;
    end
    reg  [7:0]  fes = 0;
    always @(posedge clk) if (rst0) fes <= 0; else if (&calb) fes <= fes | fe;

    mem_engine e0 (.clk(clk), .rst(rst0), .start(go[0]), .do_wr(ctl[2]), .do_rd(ctl[3]), .pat(ctl[5:4]), .inject(ctl[7]), .seed(seed),
        .first(first), .count(count), .cmd_en(cmd_en[0]), .cmd_instr(instr0), .cmd_bl(bl0), .cmd_addr(adr0), .cmd_full(cmd_full[0]),
        .wr_en(wr_en[0]), .wr_data(wdat0), .wr_count(wcnt0), .wr_empty(wempty[0]), .rd_en(rd_en[0]), .rd_data(rdat0), .rd_empty(rempty[0]),
        .busy(busy[0]), .errors(err0), .words(words0), .err_addr(ea0), .err_dq(dq0), .err_beat(bt0), .t_wr(tw0), .t_rd(tr0));
    wire [2:0] instr0; wire [5:0] bl0; wire [29:0] adr0; wire [127:0] wdat0, rdat0; wire [6:0] wcnt0;
    wire [31:0] err0, words0, tw0, tr0; wire [22:0] ea0; wire [15:0] dq0; wire [7:0] bt0;
    mem_engine e1 (.clk(clk), .rst(rst0), .start(go[1]), .do_wr(ctl[2]), .do_rd(ctl[3]), .pat(ctl[5:4]), .inject(ctl[7]), .seed(seed),
        .first(first), .count(count), .cmd_en(cmd_en[1]), .cmd_instr(instr1), .cmd_bl(bl1), .cmd_addr(adr1), .cmd_full(cmd_full[1]),
        .wr_en(wr_en[1]), .wr_data(wdat1), .wr_count(wcnt1), .wr_empty(wempty[1]), .rd_en(rd_en[1]), .rd_data(rdat1), .rd_empty(rempty[1]),
        .busy(busy[1]), .errors(err1), .words(words1), .err_addr(ea1), .err_dq(dq1), .err_beat(bt1), .t_wr(tw1), .t_rd(tr1));
    wire [2:0] instr1; wire [5:0] bl1; wire [29:0] adr1; wire [127:0] wdat1, rdat1; wire [6:0] wcnt1;
    wire [31:0] err1, words1, tw1, tr1; wire [22:0] ea1; wire [15:0] dq1; wire [7:0] bt1;
    ddr_pair #(.C1_SIMULATION(SIM), .C3_SIMULATION(SIM), .C1_MEMCLK_PERIOD(PS), .C3_MEMCLK_PERIOD(PS)) mem (
        .c1_sys_clk(clk100), .c1_sys_rst_i(rsti), .c1_clk0(clk), .c1_rst0(rst0), .clk25(clk25), .c1_calib_done(cal[1]),
        .c3_sys_clk(1'b0), .c3_sys_rst_i(1'b0), .c3_clk0(), .c3_rst0(), .c3_calib_done(cal[0]),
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
        .mcb3_dram_ck_n(mcb3_dram_ck_n),
        .c3_p0_cmd_clk(clk), .c3_p0_cmd_en(cmd_en[0]), .c3_p0_cmd_instr(instr0), .c3_p0_cmd_bl(bl0), .c3_p0_cmd_byte_addr(adr0),
        .c3_p0_cmd_empty(), .c3_p0_cmd_full(cmd_full[0]),
        .c3_p0_wr_clk(clk), .c3_p0_wr_en(wr_en[0]), .c3_p0_wr_mask(16'd0), .c3_p0_wr_data(wdat0), .c3_p0_wr_full(wfull[0]),
        .c3_p0_wr_empty(wempty[0]), .c3_p0_wr_count(wcnt0), .c3_p0_wr_underrun(fe[0]), .c3_p0_wr_error(fe[1]),
        .c3_p0_rd_clk(clk), .c3_p0_rd_en(rd_en[0]), .c3_p0_rd_data(rdat0), .c3_p0_rd_full(rfull[0]), .c3_p0_rd_empty(rempty[0]),
        .c3_p0_rd_count(), .c3_p0_rd_overflow(fe[2]), .c3_p0_rd_error(fe[3]),
        .c1_p0_cmd_clk(clk), .c1_p0_cmd_en(cmd_en[1]), .c1_p0_cmd_instr(instr1), .c1_p0_cmd_bl(bl1), .c1_p0_cmd_byte_addr(adr1),
        .c1_p0_cmd_empty(), .c1_p0_cmd_full(cmd_full[1]),
        .c1_p0_wr_clk(clk), .c1_p0_wr_en(wr_en[1]), .c1_p0_wr_mask(16'd0), .c1_p0_wr_data(wdat1), .c1_p0_wr_full(wfull[1]),
        .c1_p0_wr_empty(wempty[1]), .c1_p0_wr_count(wcnt1), .c1_p0_wr_underrun(fe[4]), .c1_p0_wr_error(fe[5]),
        .c1_p0_rd_clk(clk), .c1_p0_rd_en(rd_en[1]), .c1_p0_rd_data(rdat1), .c1_p0_rd_full(rfull[1]), .c1_p0_rd_empty(rempty[1]),
        .c1_p0_rd_count(), .c1_p0_rd_overflow(fe[6]), .c1_p0_rd_error(fe[7])
    );

    (* ASYNC_REG = "TRUE" *) reg [12:0] s0 = 0;
    reg  [12:0] s1 = 0;
    reg  [31:0] q0 = 0, q1 = 0;
    always @(posedge clk25) begin
        s0 <= {fes, rst0, busy, cal}; s1 <= s0;
        case (ra[2:0])
            3'd0: begin q0 <= err0;   q1 <= err1;   end
            3'd1: begin q0 <= words0; q1 <= words1; end
            3'd2: begin q0 <= ea0;    q1 <= ea1;    end
            3'd3: begin q0 <= {8'd0, bt0, dq0}; q1 <= {8'd0, bt1, dq1}; end
            3'd4: begin q0 <= tw0;    q1 <= tw1;    end
            3'd5: begin q0 <= tr0;    q1 <= tr1;    end
            default: begin q0 <= 0; q1 <= 0; end
        endcase
        casez (ra)
            6'd21: rd <= 32'h44445231;              // "DDR1"
            6'd30: rd <= ctl;
            6'd31: rd <= first;
            6'd32: rd <= count;
            6'd33: rd <= seed;
            6'd34: rd <= {16'd0, s1[12:5], 3'd0, ~s1[4], s1[3:0]};
            6'b101???: rd <= q0;
            6'b110???: rd <= q1;
            default: rd <= 0;
        endcase
    end
endmodule
`default_nettype wire
