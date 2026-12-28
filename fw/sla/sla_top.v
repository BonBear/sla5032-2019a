// SLA5032 2019A: own capture bitstream that speaks the register protocol of sigrok's sysclk-sla5032 driver,
// together with the untouched original FX2 firmware. Written from the open source driver and our own measurements.
//
// Version 5: 500 or 400 MS/s and whole fractions of that (every rate sigrok offers), 32 channels, stored in both DDR2
// chips (256 MB). The capture clock changes by itself between 500 and 400 MHz when a capture starts. Four samples (a group) are handled per clock.
// A third of the base rate is not possible: it gives an empty capture, rather than one with a wrong time base.
//
// Memory format: 128-bit words. A group in which some channel changes is stored as it is; quiet groups are only counted, and
// become one word (count, value) when the next change comes. So the memory never has to take more than one word per group.
// 63 words and a trailer (which words are counts, and how many groups came before the block) form a block of 1024 bytes:
// the even words in chip 0, the odd words in chip 1, at the same address. The blocks are used as a ring.
//
// Registers beyond sigrok's:  R20 test pattern (0 = channels, 1 = counter, 2 = counter / 32),
//                             R21 design ID (read), R22 blocks in memory (read),
//                             R23 samples from the trigger to the end (read), R24 base rate in MHz (read)
//                             R25 memory: b0/b1 calibrated, b2/b3 queue overflow, b15:8 controller faults
//                             R20 = 3: counter at the base rate, ahead of the rate divider
`default_nettype none
module sla_top #(parameter BW = 18, CW = 20) (       // BW: blocks in the ring, CW: longest count; smaller in simulation
    input  wire        clk100,
    input  wire        scl,
    inout  wire        sda,
    output wire        ifclk,
    output wire        ep6sel,          // SLOE (active low, stays high) and FIFOADR1: selects EP6
    output wire        slrd_n,
    output reg         slwr_n,
    output reg  [15:0] fd,
    input  wire        flagb,           // EP6 full, active low
    input  wire [31:0] ch,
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
    // must be high from the very first moment: the FX2 has its own FIFO clock running while the FPGA starts
    initial begin slwr_n = 1'b1; fd = 16'hFFFF; end
    localparam ID = 32'h534C4105;       // "SLA", version 5

    // ---------------------------------------------------------------- clocks: 500 or 400 (input pins), a quarter of it (logic),
    // both from one PLL that is fed with 100 or 80 MHz. 25 MHz (USB, I2C) comes from the memory's PLL and never stops.
    wire clkin;                                     // the crystal feeds the memory's PLL, the 80 MHz DCM and the clock switch
    IBUFG ib (.I(clk100), .O(clkin));
    wire fb, cio_u, cg_u, c80_u, clkp, clkio, clkg, clk25, rst0, locked, iolock, iostrobe;
    reg  sel400 = 0, prst = 0, clk_off = 0, clk_on = 0;
    DCM_CLKGEN #(.CLKFX_MULTIPLY(4), .CLKFX_DIVIDE(5), .CLKIN_PERIOD(10.0))
        dcm (.CLKIN(clkin), .CLKFX(c80_u), .CLKFX180(), .CLKFXDV(), .LOCKED(), .PROGDONE(), .STATUS(), .FREEZEDCM(1'b0),
             .PROGCLK(1'b0), .PROGDATA(1'b0), .PROGEN(1'b0), .RST(1'b0));
    BUFGMUX b8 (.I0(clkin), .I1(c80_u), .S(sel400), .O(clkp));      // changed only while the PLL is held in reset
    PLL_BASE #(.CLKIN_PERIOD(10.0), .CLKFBOUT_MULT(10), .DIVCLK_DIVIDE(1), .CLKOUT0_DIVIDE(2), .CLKOUT1_DIVIDE(8), .COMPENSATION("INTERNAL"))
        pll (.CLKIN(clkp), .CLKFBIN(fb), .CLKFBOUT(fb), .CLKOUT0(cio_u), .CLKOUT1(cg_u), .CLKOUT2(),
             .CLKOUT3(), .CLKOUT4(), .CLKOUT5(), .LOCKED(locked), .RST(prst));
    // the logic clock is stopped cleanly before the PLL is touched, and started again when the PLL has locked
    (* ASYNC_REG = "TRUE" *) reg off0 = 0;
    reg  run_g = 1;
    BUFGCE b0 (.I(cg_u), .O(clkg), .CE(run_g));
    always @(posedge clkg) off0 <= clk_off;
    always @(posedge clkg or posedge clk_on) if (clk_on) run_g <= 1; else if (off0) run_g <= 0;
    BUFPLL #(.DIVIDE(4)) bio (.PLLIN(cio_u), .GCLK(clkg), .LOCKED(locked), .IOCLK(clkio), .LOCK(iolock), .SERDESSTROBE(iostrobe));
    // IFCLK is the inverse of clk25, so the FX2 samples in the middle of our data
    ODDR2 ifo (.Q(ifclk), .C0(clk25), .C1(~clk25), .CE(1'b1), .D0(1'b0), .D1(1'b1), .R(1'b0), .S(1'b0));
    assign ep6sel = 1'b1;
    assign slrd_n = 1'b1;
    reg [3:0] rst_sr = 4'hF;
    always @(posedge clk25) rst_sr <= {rst_sr[2:0], rst0};
    wire rst = rst_sr[3];

    // ---------------------------------------------------------------- registers (clk25)
    wire        wr;
    wire [5:0]  wa, ra;
    wire [31:0] wd;
    reg  [31:0] rd;
    wire        sda_low;
    assign sda = sda_low ? 1'b0 : 1'bz;
    i2c_regs i2c (.clk(clk25), .rst(rst), .scl(scl), .sda(sda), .sda_low(sda_low), .wr(wr), .wa(wa), .wd(wd), .ra(ra), .rd(rd));

    reg [31:0] trg_val = 0, trg_edge = 0, trg_mask = 0;
    reg [23:0] r3 = 0;
    reg [16:0] div = 0;
    reg [31:0] r5 = 0, r5_d = 0;
    reg [17:0] post_q = 0, pre_q = 0;               // unit 256 samples, value - 1
    reg [1:0]  tmode = 0;
    always @(posedge clk25) begin
        r5_d <= r5;
        if (wr) case (wa)
            6'd0:  trg_val  <= wd;
            6'd1:  trg_edge <= wd;
            6'd2:  trg_mask <= wd;
            6'd3:  r3       <= wd[23:0];
            6'd4:  div      <= wd[16:0];
            6'd5:  r5       <= wd;
            6'd6:  post_q   <= wd[17:0];
            6'd7:  pre_q    <= wd[17:0];
            6'd20: tmode    <= wd[1:0];
            default: ;
        endcase
    end
    wire start  = r5[2] & ~r5_d[2];
    wire rewind = r5[5] & ~r5_d[5];
    wire chunk  = r5[4] & ~r5_d[4];

    // capture settings, frozen at start. Without a trigger everything counts as "after the trigger".
    reg         start_t = 0, refuse = 0, has_trg = 0;
    reg  [18:0] pre_n = 0, post_n = 0;              // unit 256 samples
    // sigrok's rate is 200 MHz (x 2 if R5 bit 0) (x 1.25 if not R5 bit 7) / (R4 + 1); here it is the base rate / rdiv
    reg  [18:0] rdiv = 1;
    reg         bad_rate = 0;
    wire [17:0] n1 = div + 18'd1;
    reg         use400 = 0;                         // 400 MHz only for the rates that 500 cannot make
    always @(posedge clk25) begin
        use400   <= r5[7] & (r5[0] | n1[0]);
        rdiv     <= r5[7] & ~r5[0] & ~n1[0] ? n1[17:1] * 3'd5 : r5[0] ? {1'b0, n1} : {n1, 1'b0};
        bad_rate <= rdiv == 3;
    end
    // clock change: stop the logic, reset the PLL, change its input, wait for lock, go on. Then the capture starts
    reg         arm = 0;
    reg  [9:0]  sw = 0;
    (* ASYNC_REG = "TRUE" *) reg [2:0] lk_s = 0, io_s = 0;
    wire        ready_go = arm & sw == 0 & use400 == sel400;
    always @(posedge clk25) begin
        lk_s <= {lk_s[1:0], locked}; io_s <= {io_s[1:0], iolock};
        if (start) arm <= 1; else if (ready_go) arm <= 0;
        if (sw == 0) begin if (arm & use400 != sel400) sw <= 10'd1; end
        else if (!(sw == 900 & ~lk_s[2]) & !(sw == 1000 & ~io_s[2])) sw <= sw + 1'b1;
        clk_off <= sw != 0 & sw < 900;
        clk_on  <= sw >= 904 & sw < 912;
        prst    <= sw >= 16 & sw < 64;
        if (sw == 32) sel400 <= use400;
    end
    reg         d1 = 0, d2 = 0;
    reg  [18:0] step = 0;
    always @(posedge clk25) begin d1 <= rdiv == 1; d2 <= rdiv == 2; step <= rdiv - 19'd4; end
    always @(posedge clk25) begin
        has_trg <= |trg_mask;
        pre_n   <= has_trg ? pre_q + 19'd1 : 19'd0;
        post_n  <= has_trg ? post_q + 19'd1 : post_q + pre_q + 19'd2;
        if (ready_go) begin start_t <= ~start_t; refuse <= bad_rate; end
    end

    // ---------------------------------------------------------------- sampling: x[0] is the oldest of four samples
    wire [127:0] xi;
    reg  [127:0] x = 0;
    genvar k;
`ifdef SIMPLE_INPUT                                     // simulation only: the ISERDES2 models are very slow
    reg [31:0] ch_r = 0;
    always @(posedge clkg) ch_r <= ch;
    assign xi = {4{ch_r}};
`else
    generate for (k = 0; k < 32; k = k + 1) begin : in
        ISERDES2 #(.DATA_RATE("SDR"), .DATA_WIDTH(4), .BITSLIP_ENABLE("FALSE"), .INTERFACE_TYPE("RETIMED"), .SERDES_MODE("NONE"))
            sd (.D(ch[k]), .CLK0(clkio), .CLK1(1'b0), .CLKDIV(clkg), .IOCE(iostrobe), .CE0(1'b1), .BITSLIP(1'b0), .RST(1'b0),
                .SHIFTIN(1'b0), .Q1(xi[k]), .Q2(xi[32+k]), .Q3(xi[64+k]), .Q4(xi[96+k]),
                .CFB0(), .CFB1(), .DFB(), .FABRICOUT(), .INCDEC(), .SHIFTOUT(), .VALID());
    end endgenerate
`endif

    (* ASYNC_REG = "TRUE" *) reg [2:0] st_s = 0;
    reg  [4:0]  clr = 0;                            // start: hold everything until the pipeline is empty
    wire        go = clr != 0;
    reg         pend = 0;                           // a start is waiting for the memory to become free
    wire        free;
    reg  [29:0] raw_n = 0, grp_n = 0;
    always @(posedge clkg) begin
        st_s <= {st_s[1:0], start_t};
        if (st_s[2] ^ st_s[1]) pend <= 1; else if (pend & free & ~go) begin pend <= 0; clr <= 5'd31; end
        if (go) clr <= clr - 1'b1;
        raw_n <= raw_n + 1'b1;                    // never stops, like a real input
        x <= tmode == 2'd3 ? {raw_n, 2'd3, raw_n, 2'd2, raw_n, 2'd1, raw_n, 2'd0} : xi;
    end

    // rate divider: always hands on complete groups of four samples
    reg  [18:0] pos = 0;                            // distance to the next wanted sample
    reg  [1:0]  have_n = 0;
    reg  [95:0] part_g = 0;
    reg  [127:0] g = 0;
    reg         gv = 0;
    wire        due = pos[18:2] == 0;
    wire [31:0] pick = x[32 * pos[1:0] +: 32];
    reg  [31:0] pk = 0;
    reg         pkv = 0;
    reg  [63:0] half = 0;
    reg         hv = 0;
    always @(posedge clkg) begin
        gv <= 0; pkv <= 0;
        if (go) begin pos <= 0; have_n <= 0; hv <= 0; end
        else if (d1) begin gv <= 1; g <= x; end
        else if (d2) begin
            hv <= ~hv; half <= {x[64 +: 32], x[0 +: 32]};
            if (hv) begin gv <= 1; g <= {x[64 +: 32], x[0 +: 32], half}; end
        end else begin
            pos <= due ? pos + step : pos - 19'd4;
            pk <= pick; pkv <= due;
            if (pkv) begin
                have_n <= have_n + 1'b1;
                part_g <= {pk, part_g[95:32]};
                if (have_n == 3) begin gv <= 1; g <= {pk, part_g}; end
            end
        end
    end

    // stage a: comparisons.  Lane 0 is compared with the last sample of the previous group
    reg          av = 0, bv = 0, ga1 = 1, gb1 = 0;
    reg  [127:0] a = 0, b = 0;
    reg  [31:0]  gl = 0;
    reg  [43:0]  ne = 0;
    reg  [127:0] bad = 0;
    reg  [3:0]   mr = 0, ok = 0;
    wire [127:0] gt = tmode == 2'd1 ? {grp_n, 2'd3, grp_n, 2'd2, grp_n, 2'd1, grp_n, 2'd0} :
                      tmode == 2'd2 ? {4{5'd0, grp_n[29:3]}} : g;
    reg          hv2 = 0;
    reg  [127:0] h = 0;
    wire [127:0] hp = {h[95:0], gl};                // the sample before each lane
    wire [127:0] hd = h ^ hp;
    integer i, l;
    reg          edge_any = 0;
    always @(posedge clk25) edge_any <= |(trg_edge & trg_mask);
    always @(posedge clkg) begin
        hv2 <= gv & ~go; h <= gt;
        if (go) grp_n <= 0; else if (gv) grp_n <= grp_n + 1'b1;
        av <= hv2 & ~go; a <= h;
        if (hv2) gl <= h[127:96];
        if (go) ga1 <= 1; else if (av) ga1 <= 0;
        for (l = 0; l < 4; l = l + 1) begin
            for (i = 0; i < 10; i = i + 1) ne[11*l + i] <= |hd[32*l + 3*i +: 3];
            ne[11*l + 10] <= |hd[32*l + 30 +: 2];
            for (i = 0; i < 32; i = i + 1)
                bad[32*l + i] <= trg_mask[i] & ((h[32*l + i] ^ trg_val[i]) | (trg_edge[i] & ~hd[32*l + i]));
        end
        // stage b
        bv <= av & ~go; b <= a;
        for (l = 0; l < 4; l = l + 1) begin mr[l] <= |ne[11*l +: 11]; ok[l] <= ~|bad[32*l +: 32]; end
        if (ga1 & edge_any) ok[0] <= 0;
    end

    // ---------------------------------------------------------------- stage c: capture control
    localparam IDLE = 3'd0, PRE = 3'd1, WAITT = 3'd2, POST = 3'd3, FLUSH = 3'd4, DRAIN = 3'd5, DONE = 3'd6;
    localparam [BW:0] BLOCKS = 1 << BW, KEEP = 3 << (BW-2);
    reg  [2:0]  st = IDLE;
    reg         prez = 0, postz = 0, full = 0, trigd = 0, none = 0;
    reg  [24:0] prel = 0, postl = 0;                // groups
    reg  [24:0] postg = 0;
    reg  [1:0]  lane = 0;
    reg  [26:0] postc = 0;
    reg  [8:0]  fcnt = 0;                           // steps of the flush
    reg  [BW:0] nblk = 0, resv = 0, room = 0;       // blocks: written since the start (saturates), kept for the time before the trigger, left
    reg  [BW+3:0] want = 0;
    wire        blk_end;                            // a block is complete
    wire        run = (st == PRE || st == WAITT || st == POST);
    wire        hit = |ok | ~has_trg;
    wire        at0;                                // nothing in the unfinished block
    wire [1:0]  mp_idle;
    (* ASYNC_REG = "TRUE" *) reg [1:0] cal0 = 0, cal1 = 0;
    wire [1:0]  cal;
    always @(posedge clkg) begin
        cal0 <= cal; cal1 <= cal0;
        want  <= pre_n + pre_n[18:6] + 3'd4;        // 64 groups per unit, at least 63 groups per block
        resv  <= want > KEEP ? KEEP : want[BW:0];
        full  <= room < 3;
        postc <= {postg, 2'd0} - lane;
        case (st)
            PRE: if (bv) begin
                    prel <= prel - 1'b1; prez <= prel == 25'd2;
                    if (prez) st <= WAITT;
                 end
            WAITT: begin
                    room <= BLOCKS - (nblk < resv ? nblk : resv) - 2'd2;
                    if (bv & hit) begin
                        st <= POST; trigd <= 1; postg <= 25'd1; postl <= postl - 1'b1;
                        lane <= (ok[0] | ~has_trg) ? 2'd0 : ok[1] ? 2'd1 : ok[2] ? 2'd2 : 2'd3;
                    end
                 end
            POST: begin
                    if (blk_end) room <= room - 1'b1;
                    if (bv) begin
                        postg <= postg + 1'b1; postl <= postl - 1'b1; postz <= postl == 25'd2;
                        if (postz | full) st <= FLUSH;
                    end
                 end
            // the encoder empties itself, then fills the last block
            FLUSH: begin fcnt <= fcnt + 1'b1; if (fcnt[8:4] != 0 && fcnt[2:0] == 7 && at0) begin st <= DRAIN; fcnt <= 0; end end
            DRAIN: begin fcnt <= fcnt[4] ? fcnt : fcnt + 1'b1; if (fcnt[4] & (&mp_idle)) st <= DONE; end
            default: ;
        endcase
        if (pend & run) st <= FLUSH;                // a new start while capturing: finish the block first
        if (run | st == DONE) fcnt <= 0;
        if (go) begin
            st <= clr != 5'd1 ? IDLE : refuse ? DONE : pre_n == 0 ? WAITT : PRE;
            trigd <= 0; postg <= 0; lane <= 0; prez <= 0; postz <= 0; full <= 0; fcnt <= 0; none <= refuse;
            prel <= {pre_n, 6'd0}; postl <= {post_n, 6'd0} + has_trg;       // one group more covers a trigger inside a group
        end
        if (go) nblk <= 0; else if (blk_end & ~nblk[BW]) nblk <= nblk + 1'b1;
    end

    // ---------------------------------------------------------------- stage d: encoder, at most one word per clock on average
    reg          dv = 0, dq = 0, have = 0;
    reg  [127:0] dd = 0;
    reg  [31:0]  cval = 0;                          // value during the quiet time
    reg  [CW:0]  qc = 0;                            // quiet groups not yet stored
    reg          qmax = 0, fend = 0, pad = 0;
    wire         eraw = dv & ~dq;
    wire         erun = qc != 0 & (eraw | fend | (dv & qmax));
    reg          sv = 0, ov = 0, ot = 0;            // word waiting (always a group), word out, ot = 1: a count
    reg  [127:0] sd = 0, od = 0;
    reg  [CW:0]  og = 0;                            // groups in the word
    wire [127:0] wrun = {{(96-CW-1){1'b0}}, qc, cval};
    always @(posedge clkg) begin
        dv <= run & bv; dq <= have & ~|mr; dd <= b;
        if (go) have <= 0; else if (run & bv) have <= 1;
        if (go) qc <= 0;
        else if (dv & dq) begin qc <= erun ? 1'b1 : qc + 1'b1; cval <= dd[31:0]; end
        else if (erun) qc <= 0;
        qmax <= qc[CW] & ~erun;
        fend <= st == FLUSH && fcnt == 8;
        pad  <= st == FLUSH && fcnt[8:4] != 0 && fcnt[2:0] == 0 && !at0;
        // order: waiting word, count, group
        ov <= sv | erun | eraw | pad;
        ot <= ~sv & (erun | pad);
        od <= sv ? sd : erun ? wrun : pad ? 128'd0 : dd;
        og <= sv ? 1'b1 : erun ? qc : pad ? {(CW+1){1'b0}} : 1'b1;
        if (sv) begin sv <= erun | eraw; sd <= dd; end
        else    begin sv <= erun & eraw; sd <= dd; end
        if (go) begin sv <= 0; ov <= 0; end
    end

    // stage e: words into blocks. Even words go to chip 0, odd words and the trailer to chip 1
    reg  [5:0]   idx = 0;
    reg  [62:0]  tags = 0;
    reg  [29:0]  gsum = 0, gst = 0;                 // groups stored so far, and before this block (modulo 2^30)
    reg          p0 = 0, p1 = 0, tr = 0, be = 0;
    reg  [127:0] pd = 0;
    reg  [127:0] trail = 0;
    assign blk_end = be;
    assign at0 = idx == 0;
    always @(posedge clkg) begin
        p0 <= 0; p1 <= 0; tr <= 0; be <= 0; pd <= od;
        if (ov) begin
            gsum <= gsum + og;
            if (idx == 0) gst <= gsum;
            tags[idx] <= ot;
            p0 <= ~idx[0]; p1 <= idx[0];
            idx <= idx == 62 ? 6'd0 : idx + 1'b1;
            if (idx == 62) begin tr <= 1; be <= 1; end
        end
        if (go) begin idx <= 0; gsum <= 0; end
    end
    reg          q0 = 0, q1 = 0;                    // the trailer leaves together with word 62
    reg  [127:0] qd0 = 0, qd1 = 0;
    always @(posedge clkg) begin
        q0 <= p0; q1 <= p1 | tr; qd0 <= pd; qd1 <= tr ? {35'd0, gst, tags} : pd;
    end

    // ---------------------------------------------------------------- memory
    wire         pop0, pop1, v0, v1, rok0, rok1, none0, none1;
    wire [127:0] m0, m1;
    reg  [BW-1:0] rblk = 0;
    reg          rq0 = 0, rq1 = 0, rqt = 0;
    wire [1:0]   ovf, cmd_en, cmd_full, wr_en, rd_en, rempty;
    wire [7:0]   fe;
    wire [2:0] instr0; wire [5:0] bl0; wire [29:0] adr0; wire [127:0] wdat0, rdat0; wire [6:0] wcnt0;
    mem_port #(.BW(BW)) mp0 (.clk(clkg), .restart(go), .push(q0), .din(qd0), .idle(mp_idle[0]), .overflow(ovf[0]),
        .rq(rq0), .rq_blk(rblk), .rq_word(5'd0), .rq_bl(6'd31), .rq_ok(rok0), .rd_v(v0), .rd_d(m0), .rd_pop(pop0), .rd_none(none0),
        .cmd_en(cmd_en[0]), .cmd_instr(instr0), .cmd_bl(bl0), .cmd_addr(adr0), .cmd_full(cmd_full[0]), .wr_en(wr_en[0]), .wr_data(wdat0),
        .wr_count(wcnt0), .rd_en(rd_en[0]), .rd_data(rdat0), .rd_empty(rempty[0]));
    wire [2:0] instr1; wire [5:0] bl1; wire [29:0] adr1; wire [127:0] wdat1, rdat1; wire [6:0] wcnt1;
    mem_port #(.BW(BW)) mp1 (.clk(clkg), .restart(go), .push(q1), .din(qd1), .idle(mp_idle[1]), .overflow(ovf[1]),
        .rq(rq1), .rq_blk(rblk), .rq_word(rqt ? 5'd31 : 5'd0), .rq_bl(rqt ? 6'd0 : 6'd31), .rq_ok(rok1), .rd_v(v1), .rd_d(m1), .rd_pop(pop1), .rd_none(none1),
        .cmd_en(cmd_en[1]), .cmd_instr(instr1), .cmd_bl(bl1), .cmd_addr(adr1), .cmd_full(cmd_full[1]), .wr_en(wr_en[1]), .wr_data(wdat1),
        .wr_count(wcnt1), .rd_en(rd_en[1]), .rd_data(rdat1), .rd_empty(rempty[1]));
    ddr_pair #(.C1_MEMCLK_PERIOD(3200), .C3_MEMCLK_PERIOD(3200)) mem (
        .c1_sys_clk(clkin), .c1_sys_rst_i(1'b0), .c1_clk0(), .c1_rst0(rst0), .clk25(clk25), .c1_calib_done(cal[1]),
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
        .c3_p0_cmd_clk(clkg), .c3_p0_cmd_en(cmd_en[0]), .c3_p0_cmd_instr(instr0), .c3_p0_cmd_bl(bl0), .c3_p0_cmd_byte_addr(adr0),
        .c3_p0_cmd_empty(), .c3_p0_cmd_full(cmd_full[0]),
        .c3_p0_wr_clk(clkg), .c3_p0_wr_en(wr_en[0]), .c3_p0_wr_mask(16'd0), .c3_p0_wr_data(wdat0), .c3_p0_wr_full(),
        .c3_p0_wr_empty(), .c3_p0_wr_count(wcnt0), .c3_p0_wr_underrun(fe[0]), .c3_p0_wr_error(fe[1]),
        .c3_p0_rd_clk(clkg), .c3_p0_rd_en(rd_en[0]), .c3_p0_rd_data(rdat0), .c3_p0_rd_full(), .c3_p0_rd_empty(rempty[0]),
        .c3_p0_rd_count(), .c3_p0_rd_overflow(fe[2]), .c3_p0_rd_error(fe[3]),
        .c1_p0_cmd_clk(clkg), .c1_p0_cmd_en(cmd_en[1]), .c1_p0_cmd_instr(instr1), .c1_p0_cmd_bl(bl1), .c1_p0_cmd_byte_addr(adr1),
        .c1_p0_cmd_empty(), .c1_p0_cmd_full(cmd_full[1]),
        .c1_p0_wr_clk(clkg), .c1_p0_wr_en(wr_en[1]), .c1_p0_wr_mask(16'd0), .c1_p0_wr_data(wdat1), .c1_p0_wr_full(),
        .c1_p0_wr_empty(), .c1_p0_wr_count(wcnt1), .c1_p0_wr_underrun(fe[4]), .c1_p0_wr_error(fe[5]),
        .c1_p0_rd_clk(clkg), .c1_p0_rd_en(rd_en[1]), .c1_p0_rd_data(rdat1), .c1_p0_rd_full(), .c1_p0_rd_empty(rempty[1]),
        .c1_p0_rd_count(), .c1_p0_rd_overflow(fe[6]), .c1_p0_rd_error(fe[7])
    );

    // ---------------------------------------------------------------- reader (clkg): finds the first block, then turns blocks back into runs
    localparam R_OFF = 4'd0, W_REQ = 4'd1, W_WAIT = 4'd2, W_DIST = 4'd3, W_CMP = 4'd4, W_STEP = 4'd5, R_HOLD = 4'd6, R_REQ = 4'd7, R_HEAD = 4'd8,
               R_NEXT = 4'd9, R_FEED = 4'd10, R_SKIP = 4'd11, R_SKIP2 = 4'd12, R_ACT = 4'd13, R_OUT = 4'd14, R_PUSH = 4'd15;
    reg  [3:0]   rs = R_OFF;
    reg          found = 0, rack = 0, eof = 0, fin = 0;
    (* ASYNC_REG = "TRUE" *) reg [1:0] rw_s = 0;
    reg          rewind_q = 0;                      // clk25: a rewind is being carried out
    reg  [BW-1:0] lastb = 0, startb = 0;
    reg  [BW-1:0] wrap_last = 0, wblk = 0;
    reg  [BW:0]  leftb = 0;
    reg  [28:0]  total = 0;
    reg  [29:0]  dist = 0;
    reg  [32:0]  over = 0;
    reg  [28:0]  skip0 = 0, skip = 0;
    reg  [62:0]  rt = 0;
    reg  [5:0]   ri = 0;
    reg  [127:0] rw = 0;
    reg          rrun = 0, skz = 0, eq = 0, rhave = 0, big = 0;
    reg  [1:0]   rl = 0;
    reg  [31:0]  fv = 0, rv = 0;
    reg  [28:0]  fn = 0, rn = 0;
    reg  [29:0]  sdif = 0;
    wire         wfull;
    wire         rword_v = ri[0] ? v1 : v0;
    wire [127:0] rword = ri[0] ? m1 : m0;
    wire         stop = pend | rw_s[1];             // drop what is being read
    wire         quiet = none0 & none1 & ~rq0 & ~rq1;
    wire         flushing = stop & rs != R_OFF & rs != R_HOLD;
    assign free = (st == IDLE | st == DONE) & rs == R_OFF & quiet & (&mp_idle) & (&cal1);
    // the trailer comes first on chip 1 and once more as its last word
    assign pop0 = flushing | (rs == R_NEXT & ri != 63 & ~ri[0]);
    assign pop1 = flushing | rs == W_WAIT | rs == R_HEAD | (rs == R_NEXT & ri[0]);
    reg          hq = 0;
    reg          fpush = 0;
    reg  [47:0]  fdat = 0;
    always @(posedge clkg) begin
        rw_s <= {rw_s[0], rewind_q};
        rq0 <= 0; rq1 <= 0; fpush <= 0;
        total <= {2'd0, pre_n, 8'd0} + postc;
        case (rs)
            R_OFF: if (st == DONE & ~pend & ~go & quiet) begin
                        found <= none; leftb <= nblk; lastb <= wrap_last; rblk <= wrap_last;
                        rs <= none ? R_HOLD : W_REQ; skip0 <= 0; startb <= 0;
                   end
            // walk back over the trailers until the wanted number of samples is covered
            W_REQ: if (rok1) begin rq1 <= 1; rqt <= 1; rs <= W_WAIT; leftb <= leftb - 1'b1; end
            W_WAIT: if (v1) begin dist <= gsum - m1[92:63]; rs <= W_DIST; end
            W_DIST: begin over <= {1'b0, dist, 2'd0} - total; rs <= W_CMP; end
            W_CMP: begin
                        skip0 <= over[32] ? 29'd0 : over[28:0]; startb <= rblk;
                        if (~over[32] | leftb == 0) begin found <= 1; rs <= R_HOLD; end else rs <= W_STEP;
                   end
            W_STEP: begin rblk <= rblk - 1'b1; rs <= W_REQ; end
            R_HOLD: begin
                        // waits here between read-outs
                        eof <= 0; fin <= 0; rhave <= 0; rn <= 0; skip <= skip0; skz <= skip0 != 0; rblk <= startb; hq <= 0;
                        if (pend) begin found <= 0; rs <= R_OFF; end
                        else if (rack & ~rw_s[1]) begin
                            if (none) begin eof <= 1; rs <= R_PUSH; fin <= 1; end else rs <= R_REQ;
                        end
                    end
            R_REQ: if (~hq) begin if (rok1) begin rq1 <= 1; rqt <= 1; hq <= 1; end end
                   else if (rok0 & rok1 & ~rq1) begin rq0 <= 1; rq1 <= 1; rqt <= 0; hq <= 0; rs <= R_HEAD; end
            R_HEAD: if (v1) begin rt <= m1[62:0]; ri <= 0; rs <= R_NEXT; end
            R_NEXT: begin
                        rl <= 0; rw <= rword; rrun <= rt[0];
                        if (rword_v) begin
                            rt <= rt >> 1; ri <= ri + 1'b1;
                            if (ri == 63) begin
                                rblk <= rblk + 1'b1;
                                if (rblk == lastb) begin fin <= 1; rs <= R_OUT; end else rs <= R_REQ;
                            end else rs <= R_FEED;
                        end
                    end
            R_FEED: begin
                        fv <= rw[31:0]; eq <= rw[31:0] == rv; fn <= rrun ? {rw[32 +: CW+1], 2'd0} : 29'd1;
                        rs <= rrun & rw[32 +: CW+1] == 0 ? R_NEXT : skz ? R_SKIP : R_ACT;
                    end
            R_SKIP: begin sdif <= fn - skip; rs <= R_SKIP2; end
            R_SKIP2: if (sdif[29]) begin skip <= -sdif[28:0]; rs <= rrun | rl == 3 ? R_NEXT : R_FEED; rl <= rl + 1'b1; rw <= rw >> 32; end
                     else begin
                        skz <= 0;
                        if (sdif == 0) begin rs <= rrun | rl == 3 ? R_NEXT : R_FEED; rl <= rl + 1'b1; rw <= rw >> 32; end
                        else begin fn <= sdif[28:0]; rs <= R_ACT; end
                     end
            R_ACT: if (rhave & ~eq) rs <= R_OUT;
                   else begin
                        rhave <= 1; rv <= fv; rn <= rn + fn;
                        rl <= rl + 1'b1; rw <= rw >> 32; rs <= rrun | rl == 3 ? R_NEXT : R_FEED;
                   end
            R_OUT: begin big <= rn > 29'd65535; rs <= R_PUSH; end
            R_PUSH: if (eof) ;                      // all delivered
                    else if (~wfull) begin
                        fpush <= rhave; fdat <= {big ? 16'hFFFE : rn[15:0] - 16'd1, rv};
                        if (big) begin rn <= rn - 29'd65535; rs <= R_OUT; end
                        else if (fin) eof <= 1;
                        else begin
                            rv <= fv; rn <= fn;
                            rl <= rl + 1'b1; rw <= rw >> 32; rs <= rrun | rl == 3 ? R_NEXT : R_FEED;
                        end
                    end
        endcase
        if (flushing) begin
            fpush <= 0; rq0 <= 0; rq1 <= 0; eof <= 0;
            rs <= rs;
            if (quiet) rs <= found ? R_HOLD : R_OFF;
        end
        // the rewind handshake: acknowledged when nothing of the old read-out can appear any more
        rack <= rw_s[1] & (rs == R_HOLD) | rack & rw_s[1];
    end
    always @(posedge clkg) begin if (go) wblk <= 0; else if (blk_end) wblk <= wblk + 1'b1; wrap_last <= wblk - 1'b1; end

    // entries on their way to clk25
    (* RAM_STYLE = "BLOCK" *) reg [47:0] fmem [0:511];
    reg  [9:0]  fw = 0, fwg = 0, fr = 0, frg = 0;
    (* ASYNC_REG = "TRUE" *) reg [9:0] fw0 = 0, fw1 = 0, fr0 = 0, fr1 = 0;
    reg  [9:0]  frb = 0, fwb = 0, flev = 0;
    assign wfull = flev > 10'd500;
    function [9:0] g2b(input [9:0] x); integer j; begin g2b[9] = x[9]; for (j = 8; j >= 0; j = j - 1) g2b[j] = g2b[j+1] ^ x[j]; end endfunction
    always @(posedge clkg) begin
        if (fpush) begin fmem[fw[8:0]] <= fdat; fw <= fw + 1'b1; end
        fwg <= fw ^ (fw >> 1);
        fr0 <= frg; fr1 <= fr0; frb <= g2b(fr1); flev <= fw - frb;
    end

    // ---------------------------------------------------------------- read-out (clk25)
    (* ASYNC_REG = "TRUE" *) reg [2:0] done_s = 0, trig_s = 0, eof_s = 0, ack_s = 0;
    reg  [4:0]  blank = 0;                          // ignores the old status just after a start
    reg         busy = 0, ready = 0, trig25 = 0;
    reg         sending = 0;
    reg  [23:0] words = 0;
    reg  [47:0] cur = 0, nxt = 0, fq = 0;
    reg         cur_ok = 0, nv = 0, fqv = 0;
    reg  [1:0]  part = 0;
    reg  [2:0]  pause = 0;
    reg         full_n = 0;                         // FLAGB, registered
    reg         ended = 0;
    wire        more = fr != fwb;
    wire        ftake = more & (rewind_q | (~nv & ~fqv));
    always @(posedge clk25) if (ftake) fq <= fmem[fr[8:0]];
    always @(posedge clk25) begin
        done_s <= {done_s[1:0], st == DONE & found & ~pend};
        trig_s <= {trig_s[1:0], trigd & ~pend};
        eof_s  <= {eof_s[1:0], eof}; ack_s <= {ack_s[1:0], rack};
        full_n <= flagb;
        if (arm) blank <= 5'd31; else if (blank != 0) blank <= blank - 1'b1;
        else begin
            trig25 <= busy & trig_s[2] | trig25;
            if (busy & done_s[2]) ready <= 1;
        end
        // entries from the reader
        fw0 <= fwg; fw1 <= fw0; fwb <= g2b(fw1);
        if (ftake) fr <= fr + 1'b1;
        frg <= fr ^ (fr >> 1);
        fqv <= ftake & ~rewind_q;
        if (fqv) begin nxt <= fq; nv <= 1; end
        if (~cur_ok & nv & part == 0) begin cur <= nxt; cur_ok <= 1; nv <= 0; end
        ended <= eof_s[2] & ~more & ~fqv & ~ftake & ~nv & ~cur_ok & ~rewind_q & ack_s == 0;
        // sender: 3 words per entry, then FFFF (sigrok's end marker) up to the requested length
        slwr_n <= 1;
        if (chunk & ready) begin sending <= 1; words <= {r3[23:8], 8'd0}; pause <= 3'd7; end
        else if (sending) begin
            if (words == 0) sending <= 0;
            else if (pause != 0) pause <= pause - 1'b1;
            else if (full_n & flagb & (cur_ok | ended)) begin
                slwr_n <= 0;
                fd <= !cur_ok ? 16'hFFFF : part == 0 ? cur[15:0] : part == 1 ? cur[31:16] : cur[47:32];
                words <= words - 1'b1;
                if (words[7:0] == 8'd1) pause <= 3'd5;          // let the full flag settle after each USB packet
                part <= part == 2 ? 2'd0 : part + 1'b1;
                if (part == 2) begin cur <= nxt; cur_ok <= nv; nv <= fqv; end
            end
        end
        if (rewind & ready) begin rewind_q <= 1; sending <= 0; end
        else if (rewind_q & ack_s[2] & ~more) rewind_q <= 0;
        if (rewind_q) begin part <= 0; cur_ok <= 0; nv <= 0; fqv <= 0; ended <= 0; end
        if (start) begin busy <= 1; ready <= 0; trig25 <= 0; blank <= 5'd31; sending <= 0; end
        if (rst) begin sending <= 0; busy <= 0; ready <= 0; end
    end
    (* ASYNC_REG = "TRUE" *) reg [11:0] ms0 = 0;
    reg [11:0] ms1 = 0;
    always @(posedge clk25) begin ms0 <= {fe, ovf, cal}; ms1 <= ms0; end

    (* ASYNC_REG = "TRUE" *) reg [31:0] now0 = 0;
    reg [31:0] now1 = 0;
    always @(posedge clk25) begin
        now0 <= x[31:0]; now1 <= now0;
        case (ra)
            6'd0:  rd <= ready ? {13'd0, postc[26:8]} : 32'd0;
            6'd1:  rd <= now1;
            6'd2:  rd <= {28'hA5A5A5A, ready, 1'b0, trig25, 1'b1};
            6'd3:  rd <= r3;
            6'd4:  rd <= div;
            6'd5:  rd <= r5;
            6'd6:  rd <= post_q;
            6'd7:  rd <= pre_q;
            6'd20: rd <= tmode;
            6'd21: rd <= ID;
            6'd22: rd <= nblk;
            6'd25: rd <= {ms1[11:4], 4'd0, ms1[3:0]};
            6'd23: rd <= postc;
            6'd24: rd <= sel400 ? 400 : 500;
            default: rd <= 32'd0;
        endcase
    end
endmodule

// I2C slave at 0x70: write = register address (index * 4), 4 bytes MSB first;  read = pointer write, then 4 bytes
module i2c_regs (
    input  wire clk, rst, scl, sda,
    output reg  sda_low,
    output reg  wr,
    output reg  [5:0] wa,
    output reg  [31:0] wd,
    output wire [5:0] ra,
    input  wire [31:0] rd
);
    // synchroniser and spike filter: a level must hold for 4 samples (160 ns)
    reg [5:0] c = 6'h3F, d = 6'h3F;
    reg cf = 1, df = 1, cp = 1, dp = 1;
    always @(posedge clk) begin
        c <= {c[4:0], scl}; d <= {d[4:0], sda};
        if (&c[5:2]) cf <= 1; else if (~|c[5:2]) cf <= 0;
        if (&d[5:2]) df <= 1; else if (~|d[5:2]) df <= 0;
        cp <= cf; dp <= df;
    end
    wire rise = cf & ~cp, fall = ~cf & cp;
    wire sta = cf & cp & dp & ~df, sto = cf & cp & ~dp & df;
    localparam OFF = 3'd0, ADDR = 3'd1, PTR = 3'd2, DATA = 3'd3, SEND = 3'd4;
    reg [2:0] st = OFF;
    reg [3:0] n = 0;                    // bits seen in this byte, 8 = acknowledge bit
    reg [7:0] sh = 0;
    reg [1:0] bn = 0;
    reg [7:0] ptr = 0;
    reg [31:0] acc = 0, out = 0;
    reg rw = 0, nack = 0;
    assign ra = ptr[7:2];
    always @(posedge clk) begin
        wr <= 0;
        if (rst | sto) begin st <= OFF; sda_low <= 0; end
        else if (sta) begin st <= ADDR; n <= 0; sda_low <= 0; end
        else if (st != OFF) begin
            if (rise) begin
                if (n < 8) sh <= {sh[6:0], df};
                else nack <= df;
                n <= n + 1'b1;
            end
            if (fall) case (st)
                ADDR: if (n == 8) begin
                          if (sh[7:1] == 7'h70) begin sda_low <= 1; rw <= sh[0]; end
                          else begin st <= OFF; sda_low <= 0; end
                      end else if (n == 9) begin
                          n <= 0; bn <= 0;
                          if (rw) begin st <= SEND; sda_low <= ~rd[31]; out <= {rd[30:0], 1'b1}; end
                          else begin st <= PTR; sda_low <= 0; end
                      end
                PTR:  if (n == 8) begin sda_low <= 1; ptr <= sh; end
                      else if (n == 9) begin sda_low <= 0; n <= 0; st <= DATA; end
                DATA: if (n == 8) begin
                          sda_low <= 1; acc <= {acc[23:0], sh}; bn <= bn + 1'b1;
                          if (bn == 3) begin wr <= 1; wa <= ptr[7:2]; wd <= {acc[23:0], sh}; end
                      end else if (n == 9) begin sda_low <= 0; n <= 0; end
                SEND: if (n == 8) sda_low <= 0;
                      else if (n == 9) begin
                          n <= 0;
                          if (nack) st <= OFF;
                          else begin sda_low <= ~out[31]; out <= {out[30:0], 1'b1}; end
                      end else begin sda_low <= ~out[31]; out <= {out[30:0], 1'b1}; end
                default: ;
            endcase
        end
    end
endmodule
`default_nettype wire
