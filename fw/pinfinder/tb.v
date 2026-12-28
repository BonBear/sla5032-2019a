// Checks the frame format, the activity flags and the frequency counter select.
`timescale 1ns/1ps
module tb;
    localparam N = 73, W = 88 + 3 * N;
    reg sck = 0, sdi = 0, cs_n = 1, tog = 0;
    reg [N-1:0] fixed = 73'h1_23_4567_89AB_CDEF_0123;
    wire sdo, beat;
    wire [N-1:0] pin = {fixed[N-1:6], tog, fixed[4:0]};
    reg [W-1:0] rx;
    integer i, errors = 0;
    integer edges = 0, gate_edges = 0;           // reference: edges of the toggling pin in one gate
    always @(posedge tog) edges = edges + 1;
    always @(posedge dut.clk) if (dut.gate_end) begin gate_edges = edges; edges = 0; end
    integer fast, slow;
    pinfinder #(.N(N), .GATE(12)) dut (.sck(sck), .sdi(sdi), .cs_n(cs_n), .sdo(sdo), .beat(beat), .pin(pin));
    always #37 tog = ~tog;
    task frame(input [7:0] s); begin
        cs_n = 0; #2000;
        for (i = 0; i < W; i = i + 1) begin
            sdi = (i >= W - 8) ? s[W - 1 - i] : 1'b0;
            #500 rx = {rx[W-2:0], sdo}; sck = 1; #500 sck = 0;
        end
        #1000 cs_n = 1; #5000;
    end endtask
    task check(input ok, input [8*24-1:0] what); if (!ok) begin errors = errors + 1; $display("FAIL %0s", what); end endtask
    initial begin
        #3000 frame(8'd5);
        #200000;                                    // two gates
        check(rx[W-1 -: 32] === 32'hA55A5032, "magic");
        check(rx[W-41 -: 8] === N, "N");
        frame(8'd5);
        check(rx[W-33 -: 8] === 8'd5, "select echo");
        for (i = 0; i < N; i = i + 1) if (i != 5) begin
            check(rx[2*N + i] === fixed[i], "value");
            check(rx[N + i] === fixed[i] && rx[i] === ~fixed[i], "flags of a steady pin");
        end
        check(rx[N + 5] && rx[5], "flags of a toggling pin");
        fast = rx[W-49 -: 24]; slow = rx[W-73 -: 16];
        check(gate_edges > 1000 && slow >= gate_edges - 2 && slow <= gate_edges + 2, "slow count");
        check(fast * 256 >= gate_edges - 256 && fast * 256 <= gate_edges + 256, "fast count");
        $display("gate %0d edges, slow %0d, fast %0d*256", gate_edges, slow, fast);
        $display("FRAME %h", rx);
        frame(8'd200);                              // not a pin: must read as no signal, not hang
        #200000 frame(8'd200);
        check(rx[W-33 -: 8] === 8'd200 && rx[W-49 -: 40] === 40'd0, "select out of range");
        if (errors == 0) $display("TB OK"); else $display("TB FAILED, %0d errors", errors);
        $finish;
    end
endmodule
