// Test bench: an I2C master and an FX2 slave FIFO model (setup, hold, late full flag, random back-pressure).
`timescale 1ns / 1ps
module tb;
    reg clk = 0; always #5 clk = ~clk;
    reg scl_l = 0, sda_l = 0;                         // master pulls low
    wire scl = ~scl_l; tri1 sda; assign sda = sda_l ? 1'b0 : 1'bz;
    wire ifclk, ep6sel, slrd_n, slwr_n; wire [15:0] fd; reg flagb = 1;
    reg [31:0] ch = 0;
`ifndef MULT
`define MULT 10
`endif
    localparam FAST = `MULT == 10;
    sla_top #(.MULT(`MULT)) dut (.clk100(clk), .scl(scl), .sda(sda), .ifclk(ifclk), .ep6sel(ep6sel), .slrd_n(slrd_n), .slwr_n(slwr_n),
                 .fd(fd), .flagb(flagb), .ch(ch));
    integer fails = 0;
    task check(input ok, input [8*40:1] what); if (!ok) begin fails = fails + 1; $display("FAIL %0s at %0t", what, $time); end endtask

    // ---- I2C, 400 kHz
    integer Q = 250;                                  // 1 MHz to save time; part 0 also runs at 400 kHz
    integer part;
    reg ack; reg [31:0] v;
    task i2c_start; begin sda_l = 0; #Q scl_l = 0; #Q sda_l = 1; #Q scl_l = 1; #Q; end endtask
    task i2c_stop; begin sda_l = 1; #Q scl_l = 0; #Q sda_l = 0; #Q; #Q; end endtask
    task i2c_wr(input [7:0] b); integer k; begin
        for (k = 7; k >= 0; k = k - 1) begin sda_l = ~b[k]; #Q scl_l = 0; #Q; #Q scl_l = 1; #Q; end
        sda_l = 0; #Q scl_l = 0; #Q ack = ~sda; #Q scl_l = 1; #Q; end endtask
    task i2c_rd(output [7:0] b, input last); integer k; begin
        sda_l = 0;
        for (k = 7; k >= 0; k = k - 1) begin #Q scl_l = 0; #Q b[k] = sda; #Q scl_l = 1; #Q; end
        sda_l = ~last; #Q scl_l = 0; #Q; #Q scl_l = 1; #Q sda_l = 0; end endtask
    task w(input [5:0] r, input [31:0] x); begin
        i2c_start; i2c_wr(8'hE0); check(ack, "ack addr"); i2c_wr({r, 2'b00}); i2c_wr(x[31:24]); i2c_wr(x[23:16]); i2c_wr(x[15:8]);
        i2c_wr(x[7:0]); check(ack, "ack data"); i2c_stop; end endtask
    task r(input [5:0] a); reg [7:0] b0, b1, b2, b3; begin
        i2c_start; i2c_wr(8'hE0); i2c_wr({a, 2'b00}); i2c_stop; i2c_start; i2c_wr(8'hE1); check(ack, "ack read");
        i2c_rd(b0, 0); i2c_rd(b1, 0); i2c_rd(b2, 0); i2c_rd(b3, 1); i2c_stop; v = {b0, b1, b2, b3}; end endtask

    // from power-up until the first read-out the write strobe must never be low
    reg began = 0, early = 0;
    initial begin #1; while (!began) begin if (slwr_n !== 1) early = 1; #10; end check(!early, "strobe low before the first read-out"); end
    // ---- FX2 EP6: 4 buffers of 256 words
    reg [15:0] rx [0:65535]; integer nrx = 0, used = 0; integer slow = 0;
    realtime t_d = 0, t_i = 0;
    always @(fd or slwr_n) begin t_d = $realtime; if (nrx > 0 && !slwr_n) check($realtime - t_i > 4.5, "hold"); end
    reg fullnow = 0;
    always @(posedge ifclk) begin
        t_i = $realtime;
        if (!slwr_n) begin
            check($realtime - t_d > 12.1, "setup"); check(used < 1024, "write while full");
            check(ep6sel === 1 && slrd_n === 1, "control pins");
            rx[nrx] = fd; nrx = nrx + 1; used = used + 1;
        end
        fullnow = used >= 1024; flagb <= #13.5 ~fullnow;
    end
    always begin #((slow ? 14000 : 5000) + ($random & 2047)); if (used >= 256) used = used - 256; end

    // ---- channels: a new random value every 10 ns, so every value is exactly 2 samples at 200 MS/s
    reg live = 0; reg [31:0] base = 0;
    integer hold = 2;                               // each value lasts 1 to 9 samples, so runs end in every lane
    initial begin #0.7; forever begin #(hold * (FAST ? 2.0 : 2.5)); if (live) begin hold = 1 + ($random & 15) % 9; ch = $random; end end end

    // ---- sigrok's sequences
    reg [31:0] r5; integer guard; reg mul2 = 1, mul125 = FAST;      // default: the base rate
    task set_bit(input integer b, input x); begin r(5); r5 = v; r5[b] = x; w(5, r5); end endtask
    task capture(input [31:0] pre, post, div, input [31:0] tv, te, tm); begin
        w(7, pre); w(6, post); w(0, tv); w(1, te); w(2, tm); w(4, div); set_bit(0, mul2); set_bit(7, ~mul125); w(14, 1);
        set_bit(2,0); set_bit(3,0); set_bit(5,0); set_bit(6,1); set_bit(1,1); set_bit(1,0); set_bit(8,1); set_bit(8,0); set_bit(6,1);
        set_bit(2,1); end endtask
    task wait_done; begin guard = 0; r(2); while (!v[3] && guard < 60) begin guard = guard + 1; r(2); end check(v[3], "done"); end endtask
    integer nent, nsamp; 
    task readout(input [31:0] words); integer k; begin
        began = 1; nrx = 0; w(5, 32'h08); w(5, 32'h28); w(3, words); set_bit(4, 0); set_bit(4, 1);
        guard = 0; while (nrx < words && guard < 4000) begin #5000 guard = guard + 1; end
        #3000 check(nrx == words, "word count");
        nent = 0; nsamp = 0;
        while (nent * 3 + 2 < nrx && rx[nent*3+2] != 16'hFFFF) begin nsamp = nsamp + rx[nent*3+2] + 1; nent = nent + 1; end
        for (k = nent * 3; k < nrx; k = k + 1) if (rx[k] !== 16'hFFFF) begin check(0, "padding"); k = nrx; end
    end endtask
    function [31:0] val(input integer e); val = {rx[e*3+1], rx[e*3]}; endfunction

    integer e, bad, pos;
    task steps(input integer d, input m2, m125, input [31:0] r4); begin
        mul2 = m2; mul125 = m125; capture(0, 0, r4, 0, 0, 0); wait_done; readout(32'h700);
        bad = 0; for (e = 1; e < nent; e = e + 1) if (val(e) != val(0) + e * d || rx[e*3+2] != 0) bad = bad + 1;
        check(bad == 0 && nent >= 512 && nent <= 516, "divider"); $display("TB divider %0d: %0d entries, step %0d, %0d bad", d, nent, val(1) - val(0), bad); end endtask
    initial begin
        if (!$value$plusargs("part=%d", part)) part = 0;
        #3000;
        if (part == 0) begin Q = 625;
        r(21); check(v == 32'h534C4103, "id"); r(24); check(v == `MULT * 50, "base rate"); r(2); check(v == 32'hA5A5A5A1, "status idle");
        i2c_start; i2c_wr(8'hA2); check(!ack, "0x51 must not be acknowledged"); i2c_wr(8'h00); check(!ack, "0x51 data"); i2c_stop;
        w(4, 32'h1ABCD); r(4); check(v == 32'h1ABCD, "register readback");
        $display("TB registers done, fails %0d", fails);

        end if (part == 1) begin
        // 1: counter, more than fits: exactly the first 8190 or so samples, gap free, with a slow USB host
        slow = 1;
        w(20, 1); capture(3, 200, 0, 0, 0, 0); wait_done; readout(32'h6100);
        bad = 0; for (e = 0; e < nent; e = e + 1) if (val(e) != e || rx[e*3+2] != 0) bad = bad + 1;
        check(bad == 0, "counter"); check(nent > 8140 && nent <= 8192, "counter length"); r(22); check(v == nent, "entries");
        $display("TB counter: %0d entries, %0d bad", nent, bad);
        end if (part == 2) begin
        // 2: counter / 32, exact number of samples, second read-out gives the same
        slow = 1; w(20, 2); capture(3, 11, 1, 0, 0, 0); wait_done; readout(32'h300);
        bad = 0; for (e = 0; e < nent; e = e + 1) if (val(e) != e || rx[e*3+2] != 31) bad = bad + 1;
        check(bad == 0 && nsamp == 4096, "slow counter"); readout(32'h300); check(nsamp == 4096 && val(5) == 5, "read again");
        $display("TB slow counter: %0d samples in %0d entries", nsamp, nent);
        end if (part == 3) begin
        // 3: trigger on bit 12 rising of the counter with pre samples: position must be exact
        w(20, 1); capture(1, 3, 0, 32'h1000, 32'h1000, 32'h1000); wait_done; check(v[1], "triggered"); readout(32'h1300);
        check(nsamp >= 512 + 1024 && nsamp <= 512 + 1028, "trigger length"); r(23); check(v == nsamp - 512, "samples after trigger"); check(val(512) == 32'h1000 && val(0) == 32'hE00, "trigger position");
        $display("TB edge trigger: first %h, at trigger %h, %0d samples", val(0), val(512), nsamp);
        // all four samples of a group
        for (e = 0; e < 4; e = e + 1) begin capture(0, 0, 0, 32'h400 + e, 0, 32'hFFFFFFFF); wait_done; r(23); pos = v; readout(32'h700);
            check(val(256) == 32'h400 + e && nsamp - pos == 256, "trigger lane"); end
        // already high when armed: an edge trigger must wait for the next rising edge, sample 0x600
        capture(2, 3, 0, 32'h200, 32'h200, 32'h200); wait_done; readout(32'h1500); check(val(768) == 32'h600, "edge, not level");
        end if (part == 4) begin
        // 4: level trigger on two bits, trimmed first run (counter / 32)
        w(20, 2); capture(0, 0, 0, 32'h30, 0, 32'h31); wait_done; readout(32'h100);
        check(nsamp >= 512 && nsamp <= 516 && val(8) == 32'h30, "level trigger"); 
        end if (part == 5) begin
        // 5: no trigger condition met: must keep waiting; a new start must recover
        w(20, 0); ch = 0; capture(0, 0, 0, 32'h1, 0, 32'h1); #20000 r(2); check(v == 32'hA5A5A5A1, "still waiting");
        // long wait, trigger from the channel, and runs longer than 65535 samples
        #800000 ch = 32'h80000001; #1000 wait_done; readout(32'h100);
        check(nsamp >= 512 && nsamp <= 516 && val(nent-1) == 32'h80000001 && rx[(nent-1)*3+2] == nsamp - 257 && rx[2] == 255 && val(0) == 0, "trimmed wait");
        end if (part == 8) begin
        w(20, 0); ch = 32'h80000001; capture(0, 399, 0, 0, 0, 0); wait_done; readout(32'h100);
        check(nsamp == 401*256 && nent == 2 && rx[2] >= 16'hFFF0 && rx[2] != 16'hFFFF, "long run");
        $display("TB long run: %0d samples in %0d entries", nsamp, nent);
        end if (part == 6) begin
        // 6: random channels, values that last 1 to 9 samples, compared with a replay of the sequence
        live = 1; #100 capture(0, 14, 0, 0, 0, 0); wait_done; readout(32'h1900); live = 0;
        check(nsamp == 4096, "random channels");
        check_seq;
        end if (part == 7) begin
        // 7: refused rate gives an empty capture
        ch = 32'h12345678; set_bit(7, FAST); set_bit(2, 0); set_bit(0, 1); set_bit(2, 1); wait_done; readout(32'h100); check(nent == 0, "refused rate");
        r(1); check(v == ch, "live value");
        end if (part == 9) begin
        // 9: rate divider: a counter at the base rate must be seen in steps of the divider
        w(20, 3);
        steps(1, 1, FAST, 0); steps(FAST ? 2 : 2, FAST ? 0 : 0, FAST, 0);
        steps(FAST ? 5 : 4, 0, 0, 1); steps(FAST ? 10 : 8, 0, 0, 3); steps(7, 1, FAST, 6); steps(FAST ? 500 : 400, 0, 0, 199);
        mul2 = 1; mul125 = FAST; capture(0, 0, 2, 0, 0, 0); wait_done; readout(32'h100); check(nent == 0, "divider 3 is refused");
        end
        began = 1; #20;
        if (fails == 0) $display("TB OK"); else $display("TB FAILED %0d", fails);
        $finish;
    end
    // log of driven values: the captured values must be a contiguous piece of it
    reg [31:0] lg [0:1048575]; integer ll [0:1048575]; integer nl = 0; reg [31:0] lastch = 32'hx;
    always @(ch) if (live) begin lg[nl] = ch; ll[nl] = hold; nl = nl + 1; end
    task check_seq; integer a; begin
        a = 0; while (a < nl && lg[a] != val(1)) a = a + 1;
        check(a < nl, "sequence start"); bad = 0;
        for (e = 1; e < nent; e = e + 1) if (lg[a+e-1] !== val(e) || (e < nent - 1 && rx[e*3+2] + 1 !== ll[a+e-1])) bad = bad + 1;
        check(bad == 0, "sequence"); $display("TB random: %0d entries follow the %0d driven values and lengths, %0d bad", nent, nl, bad); end endtask
endmodule
