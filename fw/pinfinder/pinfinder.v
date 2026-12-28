// SLA5032 2019A "pin finder": reports the state of every bank 0/2 ball to the FX2.
//
// Only two outputs, both to FX2 pins that are inputs by design (RDY0, RDY1). Everything else is an input.
// Clocked by the FPGA's internal configuration oscillator (about 50 MHz, not accurate), so no board clock is needed.
//
// SPI-like link, driven slowly by the FX2 (well below 1 MHz):
//   cs_n falling : snapshot is loaded;  sck rising : next bit on sdo, sdi is shifted in;  cs_n rising : last 8 bits
//   received select the pin for the frequency counter, and the seen0/seen1 flags restart.
// Frame, MSB first: A55A5032, sel[8], N[8], fast[24], slow[16], value[N], seen1[N], seen0[N]
//   fast = rising edges / 256 of the selected pin in 2^GATE internal clocks,  slow = sampled rising edges in the same time
//   Both are from the last complete gate: after changing the selection, wait two gates (45 ms) before reading.
`default_nettype none
module pinfinder #(parameter N = 73, parameter GATE = 20) (
    input  wire sck, sdi, cs_n,
    output wire sdo, beat,
    input  wire [N-1:0] pin
);
    wire cfgmclk, clk;
    STARTUP_SPARTAN6 startup (.CFGMCLK(cfgmclk), .CFGCLK(), .EOS(), .CLK(1'b0), .GSR(1'b0), .GTS(1'b0), .KEYCLEARB(1'b1));
    BUFG clkbuf (.I(cfgmclk), .O(clk));

    reg [19:0] div = 0;
    always @(posedge clk) div <= div + 1'b1;
    assign beat = div[15];                      // about 760 Hz: "alive" on RDY1

    // synchronisers
    reg [2:0] sck_s = 0, cs_s = 3'b111;
    reg [1:0] sdi_s = 0;
    reg [N-1:0] p0 = 0, p1 = 0;
    always @(posedge clk) begin
        sck_s <= {sck_s[1:0], sck};
        cs_s  <= {cs_s[1:0], cs_n};
        sdi_s <= {sdi_s[0], sdi};
        p0 <= pin;
        p1 <= p0;
    end
    wire sck_rise = sck_s[2:1] == 2'b01;
    wire cs_fall  = cs_s[2:1] == 2'b10;
    wire cs_rise  = cs_s[2:1] == 2'b01;

    // frequency of one selected pin
    reg [7:0] sel = 0;
    wire raw = (sel < N) ? pin[sel[6:0]] : 1'b0;
    reg [7:0] pre = 0;                          // clocked by the pin itself
    always @(posedge raw) pre <= pre + 1'b1;
    reg [2:0] pre_s = 0, raw_s = 0;
    reg [23:0] fast_n = 0, fast = 0;
    reg [15:0] slow_n = 0, slow = 0;
    wire gate_end = &div[GATE-1:0];
    always @(posedge clk) begin
        pre_s <= {pre_s[1:0], pre[7]};
        raw_s <= {raw_s[1:0], raw};
        if (gate_end) begin
            fast <= fast_n; fast_n <= 0;
            slow <= slow_n; slow_n <= 0;
        end else begin
            if (pre_s[2:1] == 2'b01) fast_n <= fast_n + 1'b1;
            if (raw_s[2:1] == 2'b01 && !(&slow_n)) slow_n <= slow_n + 1'b1;
        end
    end

    // activity flags and the frame
    localparam W = 32 + 8 + 8 + 24 + 16 + 3 * N;
    reg [N-1:0] seen1 = 0, seen0 = 0;
    reg [W-1:0] sr = 0;
    reg [7:0] cmd = 0;
    wire [7:0] n8 = N;
    assign sdo = sr[W-1];
    always @(posedge clk) begin
        seen1 <= (cs_rise ? {N{1'b0}} : seen1) | p1;
        seen0 <= (cs_rise ? {N{1'b0}} : seen0) | ~p1;
        if (cs_fall)
            sr <= {32'hA55A5032, sel, n8, fast, slow, p1, seen1, seen0};
        else if (sck_rise && !cs_s[1]) begin
            sr  <= {sr[W-2:0], 1'b0};
            cmd <= {cmd[6:0], sdi_s[1]};
        end
        if (cs_rise) sel <= cmd;
    end
endmodule
`default_nettype wire
