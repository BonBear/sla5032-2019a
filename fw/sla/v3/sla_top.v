// SLA5032 2019A: own capture bitstream that speaks the register protocol of sigrok's sysclk-sla5032 driver,
// together with the untouched original FX2 firmware. Written from the open source driver and our own measurements.
//
// Version 3: 500 MS/s (MULT = 10) or 400 MS/s (MULT = 8) and whole fractions of that, 32 channels, run-length coded
// into 8192 entries of internal RAM (no DDR2 yet). Four samples are handled per clock.
// A rate this variant cannot make gives an empty capture, rather than one with a wrong time base.
//
// Registers beyond sigrok's:  R20 test pattern (0 = channels, 1 = counter, 2 = counter / 32),
//                             R21 design ID (read), R22 stored entries (read),
//                             R23 samples from the trigger to the end (read), R24 base rate in MHz (read)
//                             R20 = 3: counter at the base rate, ahead of the rate divider
`default_nettype none
module sla_top #(parameter MULT = 10) (
    input  wire        clk100,
    input  wire        scl,
    inout  wire        sda,
    output wire        ifclk,
    output wire        ep6sel,          // SLOE (active low, stays high) and FIFOADR1: selects EP6
    output wire        slrd_n,
    output reg         slwr_n,
    output reg  [15:0] fd,
    input  wire        flagb,           // EP6 full, active low
    input  wire [31:0] ch
);
    // must be high from the very first moment: the FX2 has its own FIFO clock running while the FPGA starts
    initial begin slwr_n = 1'b1; fd = 16'hFFFF; end
    localparam ID = 32'h534C4103;       // "SLA", version 3
    localparam AW = 13;

    // ---------------------------------------------------------------- clocks: 500 or 400 (input pins), a quarter (logic), 25 (USB, I2C)
    wire fb, cio_u, cg_u, c25_u, clkio, clkg, clk25, locked, iolock, iostrobe;
    PLL_BASE #(.CLKIN_PERIOD(10.0), .CLKFBOUT_MULT(MULT), .DIVCLK_DIVIDE(1), .CLKOUT0_DIVIDE(2), .CLKOUT1_DIVIDE(8),
               .CLKOUT2_DIVIDE(4 * MULT), .COMPENSATION("INTERNAL"))
        pll (.CLKIN(clk100), .CLKFBIN(fb), .CLKFBOUT(fb), .CLKOUT0(cio_u), .CLKOUT1(cg_u), .CLKOUT2(c25_u),
             .CLKOUT3(), .CLKOUT4(), .CLKOUT5(), .LOCKED(locked), .RST(1'b0));
    BUFG b0 (.I(cg_u), .O(clkg));
    BUFG b1 (.I(c25_u), .O(clk25));
    BUFPLL #(.DIVIDE(4)) bio (.PLLIN(cio_u), .GCLK(clkg), .LOCKED(locked), .IOCLK(clkio), .LOCK(iolock), .SERDESSTROBE(iostrobe));
    // IFCLK is the inverse of clk25, so the FX2 samples in the middle of our data
    ODDR2 ifo (.Q(ifclk), .C0(clk25), .C1(~clk25), .CE(1'b1), .D0(1'b0), .D1(1'b1), .R(1'b0), .S(1'b0));
    assign ep6sel = 1'b1;
    assign slrd_n = 1'b1;
    reg [3:0] rst_sr = 4'hF;
    always @(posedge clk25) rst_sr <= {rst_sr[2:0], ~iolock};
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
    generate if (MULT == 10) begin : f500
        always @(posedge clk25) begin
            rdiv     <= r5[7] ? n1[17:1] * 3'd5 : r5[0] ? {1'b0, n1} : {n1, 1'b0};
            bad_rate <= (r5[7] & (r5[0] | n1[0])) | rdiv == 3;
        end
    end else begin : f400
        always @(posedge clk25) begin
            rdiv     <= r5[0] ? {1'b0, n1} : {n1, 1'b0};
            bad_rate <= ~r5[7] | rdiv == 3;
        end
    end endgenerate
    reg         d1 = 0, d2 = 0;
    reg  [18:0] step = 0;
    always @(posedge clk25) begin d1 <= rdiv == 1; d2 <= rdiv == 2; step <= rdiv - 19'd4; end
    always @(posedge clk25) begin
        has_trg <= |trg_mask;
        pre_n   <= has_trg ? pre_q + 19'd1 : 19'd0;
        post_n  <= has_trg ? post_q + 19'd1 : post_q + pre_q + 19'd2;
        if (start) begin start_t <= ~start_t; refuse <= bad_rate; end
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
    reg  [4:0]  clr = 5'd31;                        // start: hold everything until the pipeline is empty
    wire        go = clr != 0;
    reg  [29:0] raw_n = 0, grp_n = 0;
    always @(posedge clkg) begin
        st_s <= {st_s[1:0], start_t};
        if (st_s[2] ^ st_s[1]) clr <= 5'd31; else if (go) clr <= clr - 1'b1;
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

    // stage c: run-length coder and capture control. m[i] = a run ends just before lane i
    localparam IDLE = 3'd0, PRE = 3'd1, WAITT = 3'd2, POST = 3'd3, FLUSH = 3'd4, DRAIN = 3'd5, DONE = 3'd6;
    reg  [2:0]  st = IDLE;
    reg         have = 0, cmax = 0, prez = 0, postz = 0, full = 0, trigd = 0;
    reg  [2:0]  drain = 0;
    reg  [15:0] rc = 16'hFFFF;                      // length - 1 of the open run
    reg  [31:0] bl = 0;                             // its value: the last sample of the previous group
    reg  [24:0] prel = 0, postl = 0;                // groups
    reg  [24:0] postg = 0;
    reg  [1:0]  lane = 0;
    reg  [26:0] postc = 0;
    reg  [AW:0] ents = 0, room = 0;
    reg  [AW-1:0] wnext = 0;
    wire        run = (st == PRE || st == WAITT || st == POST);
    wire [3:0]  m = {mr[3:1], (mr[0] | cmax) & have};
    wire        hit = |ok | ~has_trg;
    reg  [3:0]   cm = 0;
    reg  [127:0] cv = 0;
    reg  [63:0]  cc = 0;
    wire [2:0]   cn = cm[0] + cm[1] + cm[2] + cm[3];
    wire [15:0]  rc_next = m[3] ? 16'd0 : m[2] ? 16'd1 : m[1] ? 16'd2 : m[0] ? 16'd3 : rc + 16'd4;
    always @(posedge clkg) begin
        cm <= 0;
        cv <= {b[95:0], bl};
        cc[15:0]  <= rc;
        cc[31:16] <= m[0] ? 16'd0 : rc + 16'd1;
        cc[47:32] <= m[1] ? 16'd0 : m[0] ? 16'd1 : rc + 16'd2;
        cc[63:48] <= m[2] ? 16'd0 : m[1] ? 16'd1 : m[0] ? 16'd2 : rc + 16'd3;
        if (bv) bl <= b[127:96];
        if (run & bv) begin
            have <= 1; cm <= m;
            rc <= rc_next; cmax <= &rc_next[15:4];
        end
        full  <= room < 32;
        postc <= {postg, 2'd0} - lane;
        case (st)
            PRE: if (bv) begin
                    prel <= prel - 1'b1; prez <= prel == 25'd2;
                    if (prez) st <= WAITT;
                 end
            WAITT: begin
                    // keep at most a quarter of the memory for the time before the trigger
                    room <= (ents[AW:AW-2] != 0) ? (3 << (AW-2)) : (1 << AW) - ents;
                    if (bv & hit) begin
                        st <= POST; trigd <= 1; postg <= 25'd1; postl <= postl - 1'b1;
                        lane <= (ok[0] | ~has_trg) ? 2'd0 : ok[1] ? 2'd1 : ok[2] ? 2'd2 : 2'd3;
                    end
                 end
            POST: begin
                    room <= room - cn;
                    if (bv) begin
                        postg <= postg + 1'b1; postl <= postl - 1'b1; postz <= postl == 25'd2;
                        if (postz | full) st <= FLUSH;
                    end
                 end
            FLUSH: begin cm <= 4'd1; st <= DRAIN; drain <= 0; end
            DRAIN: begin drain <= drain + 1'b1; if (&drain) st <= DONE; end
            default: ;
        endcase
        if (go) begin
            st <= clr != 5'd1 ? IDLE : refuse ? DONE : pre_n == 0 ? WAITT : PRE;
            have <= 0; cmax <= 0; rc <= 16'hFFFF; trigd <= 0; postg <= 0; lane <= 0; prez <= 0; postz <= 0; full <= 0;
            room <= 1 << AW;
            prel <= {pre_n, 6'd0}; postl <= {post_n, 6'd0} + has_trg;       // one group more covers a trigger inside a group
        end
    end

    // stages d, e: up to four entries per clock go to consecutive addresses, spread over four banks
    reg  [3:0]   dm = 0, we = 0;
    reg  [127:0] dv = 0;
    reg  [63:0]  dc = 0;
    reg  [7:0]   dk = 0;                            // bank of each lane
    reg  [AW-1:0] dw = 0;
    reg  [191:0] ed = 0;
    reg  [43:0]  ea = 0;
    always @(posedge clkg) begin
        dm <= cm; dv <= cv; dc <= cc; dw <= wnext;
        dk[1:0] <= wnext[1:0];
        dk[3:2] <= wnext[1:0] + cm[0];
        dk[5:4] <= wnext[1:0] + cm[0] + cm[1];
        dk[7:6] <= wnext[1:0] + cm[0] + cm[1] + cm[2];
        if (go) begin wnext <= 0; ents <= 0; end
        else begin
            wnext <= wnext + cn;
            if (!ents[AW]) ents <= (ents + cn > (1 << AW)) ? (1 << AW) : ents + cn;
        end
        for (i = 0; i < 4; i = i + 1) begin
            we[i] <= 0;
            ea[11*i +: 11] <= dw[AW-1:2] + (i < dw[1:0]);
            for (l = 0; l < 4; l = l + 1)
                if (dm[l] && dk[2*l +: 2] == i) begin we[i] <= 1; ed[48*i +: 48] <= {dc[16*l +: 16], dv[32*l +: 32]}; end
        end
    end
    reg  [AW-1:0] radr = 0;
    reg  [1:0]    rsel = 0;
    wire [191:0]  qb;
    wire [47:0]   q = qb[48 * rsel +: 48];
    always @(posedge clk25) rsel <= radr[1:0];
    generate for (k = 0; k < 4; k = k + 1) begin : bank
        reg [47:0] mem [0:(1<<(AW-2))-1];
        reg [47:0] qr = 0;
        always @(posedge clkg) if (we[k]) mem[ea[11*k +: 11]] <= ed[48*k +: 48];
        always @(posedge clk25) qr <= mem[radr[AW-1:2]];
        assign qb[48*k +: 48] = qr;
    end endgenerate

    // ---------------------------------------------------------------- read-out (clk25)
    (* ASYNC_REG = "TRUE" *) reg [1:0] done_s = 0, trig_s = 0;
    reg  [4:0]  blank = 0;                          // ignores the old status just after a start
    reg         busy = 0, ready = 0, trig25 = 0;
    reg  [2:0]  ws = 0;
    reg  [AW:0] left = 0, count = 0;
    reg  [28:0] sum = 0, total = 0, excess = 0;
    reg  [AW-1:0] first_a = 0;
    reg         walking = 0;
    // sender
    reg         sending = 0, head = 0;
    reg  [AW:0] rem = 0;
    reg  [23:0] words = 0;
    reg  [47:0] cur = 0;
    reg         cur_ok = 0;
    reg  [1:0]  part = 0;
    reg  [2:0]  pause = 0, load = 0;
    reg         full_n = 0;                         // FLAGB, registered
    always @(posedge clk25) begin
        done_s <= {done_s[0], st == DONE};
        trig_s <= {trig_s[0], trigd};
        full_n <= flagb;
        if (blank != 0) blank <= blank - 1'b1;
        else begin
            trig25 <= busy & trig_s[1] | trig25;
            if (busy & done_s[1] & ~walking & ~ready) begin
                walking <= 1; ws <= 0;
                radr <= wnext - 1'b1; left <= ents; count <= 0; sum <= 0; excess <= 0;
                total <= {2'd0, pre_n, 8'd0} + postc;
            end
        end
        // walk backwards from the last entry until the wanted number of samples is covered
        if (walking) begin
            ws <= ws + 1'b1;
            case (ws)
                3'd0: if (left == 0) begin walking <= 0; ready <= 1; end
                3'd2: sum <= sum + q[47:32] + 1'b1;
                3'd3: begin count <= count + 1'b1; left <= left - 1'b1; first_a <= radr; end
                3'd4: begin
                        if (sum >= total) begin excess <= sum - total; walking <= 0; ready <= 1; end
                        radr <= radr - 1'b1;
                        ws <= 0;
                      end
                default: ;
            endcase
        end
        // sender: 3 words per entry, then FFFF (sigrok's end marker) up to the requested length
        slwr_n <= 1;
        if (rewind & ready) begin radr <= first_a; rem <= count; head <= 1; load <= 3'd4; cur_ok <= 0; part <= 0; end
        if (load != 0) begin
            load <= load - 1'b1;
            if (load == 1) begin
                cur <= {q[47:32] - (head ? excess[15:0] : 16'd0), q[31:0]};
                if (rem != 0) begin cur_ok <= 1; rem <= rem - 1'b1; radr <= radr + 1'b1; end
                else cur_ok <= 0;
                head <= 0;
            end
        end
        if (chunk & ready) begin sending <= 1; words <= {r3[23:8], 8'd0}; pause <= 3'd7; end
        else if (sending) begin
            if (words == 0) sending <= 0;
            else if (pause != 0) pause <= pause - 1'b1;
            else if (full_n & flagb) begin
                slwr_n <= 0;
                fd <= !cur_ok ? 16'hFFFF : part == 0 ? cur[15:0] : part == 1 ? cur[31:16] : cur[47:32];
                words <= words - 1'b1;
                if (words[7:0] == 8'd1) pause <= 3'd5;          // let the full flag settle after each USB packet
                part <= part == 2 ? 2'd0 : part + 1'b1;
                if (part == 2) begin
                    cur <= q;
                    if (rem != 0) begin rem <= rem - 1'b1; radr <= radr + 1'b1; end
                    else cur_ok <= 0;
                end
            end
        end
        if (start) begin busy <= 1; ready <= 0; trig25 <= 0; walking <= 0; blank <= 5'd31; end
        if (rst) begin sending <= 0; busy <= 0; ready <= 0; end
    end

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
            6'd22: rd <= count;
            6'd23: rd <= postc;
            6'd24: rd <= MULT * 50;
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
