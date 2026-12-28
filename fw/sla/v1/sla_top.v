// SLA5032 2019A: own capture bitstream that speaks the register protocol of sigrok's sysclk-sla5032 driver,
// together with the untouched original FX2 firmware. Written from the open source driver and our own measurements.
//
// Version 1: 200 MS/s and below, 32 channels, run-length coded into 8192 entries of internal RAM (no DDR2 yet).
// Rates above 200 MS/s are refused: such a capture ends at once with no samples, rather than with a wrong time base.
//
// Registers beyond sigrok's:  R20 test pattern (0 = channels, 1 = counter, 2 = counter / 32),
//                             R21 design ID (read), R22 stored entries (read),
//                             R23 samples from the trigger to the end (read)
`default_nettype none
module sla_top (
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
    localparam ID = 32'h534C4102;       // "SLA", version 2
    localparam AW = 13;

    // ---------------------------------------------------------------- clocks: 100 -> 200 (sampling), 25 (USB, I2C)
    wire fb, c200_u, c25_u, clk200, clk25, locked;
    PLL_BASE #(.CLKIN_PERIOD(10.0), .CLKFBOUT_MULT(8), .DIVCLK_DIVIDE(1), .CLKOUT0_DIVIDE(4), .CLKOUT1_DIVIDE(32),
               .COMPENSATION("INTERNAL"))
        pll (.CLKIN(clk100), .CLKFBIN(fb), .CLKFBOUT(fb), .CLKOUT0(c200_u), .CLKOUT1(c25_u),
             .CLKOUT2(), .CLKOUT3(), .CLKOUT4(), .CLKOUT5(), .LOCKED(locked), .RST(1'b0));
    BUFG b0 (.I(c200_u), .O(clk200));
    BUFG b1 (.I(c25_u), .O(clk25));
    // IFCLK is the inverse of clk25, so the FX2 samples in the middle of our data
    ODDR2 ifo (.Q(ifclk), .C0(clk25), .C1(~clk25), .CE(1'b1), .D0(1'b0), .D1(1'b1), .R(1'b0), .S(1'b0));
    assign ep6sel = 1'b1;
    assign slrd_n = 1'b1;
    reg [3:0] rst_sr = 4'hF;
    always @(posedge clk25) rst_sr <= {rst_sr[2:0], ~locked};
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
    reg         start_t = 0, too_fast = 0, has_trg = 0, div1 = 0;
    reg  [18:0] pre_n = 0, post_n = 0;              // unit 256 samples
    always @(posedge clk25) begin
        has_trg <= |trg_mask;
        div1    <= div == 0;
        pre_n   <= has_trg ? pre_q + 19'd1 : 19'd0;
        post_n  <= has_trg ? post_q + 19'd1 : post_q + pre_q + 19'd2;
        if (start) begin start_t <= ~start_t; too_fast <= r5[0] | ~r5[7]; end
    end

    // ---------------------------------------------------------------- sampling (clk200)
    (* IOB = "TRUE" *) reg [31:0] in0 = 0;
    reg [31:0] in1 = 0;
    always @(posedge clk200) begin in0 <= ch; in1 <= in0; end

    (* ASYNC_REG = "TRUE" *) reg [2:0] st_s = 0;
    reg        go = 0;
    reg [16:0] dcnt = 0;
    reg        dz = 0, tick = 0;
    reg [1:0]  warm = 0;
    reg [31:0] tcnt = 0;
    always @(posedge clk200) begin
        st_s <= {st_s[1:0], start_t};
        go   <= st_s[2] ^ st_s[1];
        if (go) begin dcnt <= div; dz <= 0; tick <= 0; tcnt <= 0; warm <= 0; end
        else begin
            dcnt <= dz ? div : dcnt - 1'b1;
            dz   <= ~dz & (dcnt == 17'd1);
            if (warm != 2'd3) warm <= warm + 1'b1;
            tick <= (warm == 2'd3) & (div1 | dz);
            if (tick) tcnt <= tcnt + 1'b1;
        end
    end

    // pipeline: a = sample, b/c = comparison and trigger results
    reg         va = 0, vb = 0, vc = 0, first = 1, fb1 = 0;
    reg  [31:0] sa = 0, sp = 0, sb = 0, sc = 0;
    reg  [10:0] ne = 0, nt = 0;
    reg         eqc = 0, trc = 0;
    wire [31:0] src = tmode == 2'd1 ? tcnt : tmode == 2'd2 ? {5'd0, tcnt[31:5]} : in1;
    wire [32:0] x_ne = {1'b0, sa ^ sp};
    reg  [32:0] bad = 0;
    reg  [31:0] diff = 0;
    integer i;
    always @(posedge clk200) begin
        va <= tick & ~go;
        if (go) first <= 1; else if (va) first <= 0;
        if (tick) begin sa <= src; sp <= sa; end
        // stage b
        vb <= va & ~go; sb <= sa; fb1 <= first;
        for (i = 0; i < 11; i = i + 1) ne[i] <= |x_ne[3*i +: 3];
        for (i = 0; i < 32; i = i + 1) bad[i] <= trg_mask[i] & ((sa[i] ^ trg_val[i]) | (trg_edge[i] & ~x_ne[i]));
        // stage c
        vc <= vb & ~go; sc <= sb;
        eqc <= ~|ne;
        trc <= ~|bad & ~(fb1 & |trg_edge_q);
    end
    reg trg_edge_any = 0;
    always @(posedge clk25) trg_edge_any <= |(trg_edge & trg_mask);
    wire trg_edge_q = trg_edge_any;

    // run-length coder and capture control
    localparam IDLE = 3'd0, PRE = 3'd1, WAITT = 3'd2, POST = 3'd3, FLUSH = 3'd4, DONE = 3'd5;
    reg  [2:0]  st = IDLE;
    reg         have = 0, cmax = 0, prez = 0, postz = 0, full = 0, trigd = 0;
    reg  [31:0] rv = 0;
    reg  [15:0] rc = 0;
    reg  [26:0] prel = 0, postl = 0, postc = 0;
    reg         we = 0;
    reg  [47:0] wdat = 0;
    reg  [AW-1:0] wadr = 0, wnext = 0;
    reg  [AW:0] ents = 0;
    reg  [AW:0] room = 0;                           // entries left after the trigger
    wire        run  = (st == PRE || st == WAITT || st == POST);
    wire        same = have & eqc & ~cmax;
    wire        emit = (run & vc & have & ~(eqc & ~cmax)) | (st == FLUSH);
    wire        hit  = trc | ~has_trg;
    always @(posedge clk200) begin
        we   <= emit;
        wdat <= {rc, rv};
        if (emit) begin
            wadr <= wnext; wnext <= wnext + 1'b1;
            if (!ents[AW]) ents <= ents + 1'b1;
        end
        if (run & vc) begin
            have <= 1;
            if (same) begin rc <= rc + 1'b1; cmax <= rc == 16'hFFFD; end
            else begin rv <= sc; rc <= 0; cmax <= 0; end
        end
        full <= room[AW:2] == 0;
        case (st)
            PRE: if (vc) begin
                    prel <= prel - 1'b1; prez <= prel == 27'd2;
                    if (prez) st <= WAITT;
                 end
            WAITT: begin
                    // keep at most a quarter of the memory for the time before the trigger
                    room <= (ents[AW:AW-2] != 0) ? (3 << (AW-2)) : (1 << AW) - ents;
                    if (vc & hit) begin st <= POST; trigd <= 1; postc <= 27'd1; postl <= postl - 1'b1; end
                 end
            POST: begin
                    if (emit) room <= room - 1'b1;
                    if (vc) begin
                        postc <= postc + 1'b1; postl <= postl - 1'b1; postz <= postl == 27'd2;
                        if (postz | full) st <= FLUSH;
                    end
                 end
            FLUSH: st <= DONE;
            default: ;
        endcase
        if (go) begin
            st <= too_fast ? DONE : pre_n == 0 ? WAITT : PRE;
            have <= 0; cmax <= 0; rc <= 0; ents <= 0; wnext <= 0; trigd <= 0; postc <= 0; prez <= 0; postz <= 0; full <= 0;
            room <= 1 << AW;
            prel <= {pre_n[18:0], 8'd0}; postl <= {post_n[18:0], 8'd0};
        end
    end

    reg [47:0] mem [0:(1<<AW)-1];
    always @(posedge clk200) if (we) mem[wadr] <= wdat;
    reg [AW-1:0] radr = 0;
    reg [47:0] q = 0;
    always @(posedge clk25) q <= mem[radr];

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
        now0 <= in1; now1 <= now0;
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
