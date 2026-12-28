// Memory test for one DDR2 chip: streams 32-word bursts (128-bit words) out and back and compares every bit.
// Data is a function of the word address, so a wrong row, bank or column shows as an error, not only bad data pins.
`default_nettype none
module mem_engine (
    input  wire         clk, rst,
    input  wire         start,                      // one clock
    input  wire         do_wr, do_rd,
    input  wire [1:0]   pat,                        // 0 hash of the address, 1 its inverse, 2 all pins toggling but one, 3 the address
    input  wire         inject,                     // flip one written bit (word 5 of the first burst): the test must find it
    input  wire [31:0]  seed,
    input  wire [17:0]  first,                      // first burst (512 bytes each)
    input  wire [18:0]  count,
    // controller port
    output reg          cmd_en = 0,
    output reg  [2:0]   cmd_instr = 0,
    output wire [5:0]   cmd_bl,
    output wire [29:0]  cmd_addr,
    input  wire         cmd_full,
    output reg          wr_en = 0,
    output reg  [127:0] wr_data = 0,
    input  wire [6:0]   wr_count,
    input  wire         wr_empty,
    output wire         rd_en,
    input  wire [127:0] rd_data,
    input  wire         rd_empty,
    // results
    output reg          busy = 0,
    output reg  [31:0]  errors = 0,                 // 128-bit words with at least one wrong bit
    output reg  [31:0]  words = 0,                  // words compared
    output reg  [22:0]  err_addr = 0,               // word address of the first
    output reg  [15:0]  err_dq = 0,                 // data pins that were ever wrong
    output reg  [7:0]   err_beat = 0,
    output reg  [31:0]  t_wr = 0, t_rd = 0          // clocks
);
    `include "hash_masks.vh"
    localparam IDLE = 2'd0, WRITE = 2'd1, SETTLE = 2'd2, READ = 2'd3;
    reg  [1:0]  st = IDLE;
    reg  [18:0] fill = 0, todo = 0;                 // bursts still to fill, and to command
    reg  [17:0] burst = 0;
    reg  [6:0]  settle = 0;
    assign cmd_bl = 6'd31;
    assign cmd_addr = {3'd0, burst, 9'd0};

    // ---------------------------------------------------------------- data generators, two clocks
    // p1/p2: write side.  q1/q2: expected data for the read side
    reg  [22:0] wa = 0, ra = 0;
    reg  [255:0] wh = 0, rh = 0;                    // half-finished parities
    reg  [22:0] wa1 = 0, ra1 = 0;
    reg         w1 = 0, r1 = 0, r2 = 0, r3 = 0;
    reg  [127:0] rd1 = 0, rd2 = 0, ex2 = 0, df = 0;
    reg  [22:0] ra2 = 0, ra3 = 0;
    integer i;
    function [127:0] mix(input [255:0] h, input [22:0] a, input [1:0] p, input [31:0] s);
        integer j;
        begin
            for (j = 0; j < 128; j = j + 1)
                case (p)
                    2'd0: mix[j] = h[2*j] ^ h[2*j+1] ^ s[j & 31];
                    2'd1: mix[j] = ~(h[2*j] ^ h[2*j+1] ^ s[j & 31]);
                    2'd2: mix[j] = ((j >> 4) & 1) ^ ((j & 15) == a[3:0]);
                    2'd3: mix[j] = (j & 31) < 23 ? a[(j & 31) % 23] : ((j >> 5) >> ((j & 31) - 23)) & 1;
                endcase
        end
    endfunction

    // ---------------------------------------------------------------- write side
    wire        push = st == WRITE && fill != 0 && wr_count < 7'd48;
    reg  [6:0]  ready_w = 0;                        // words in the controller's FIFO that have no command yet
    wire        cmd_w = st == WRITE && todo != 0 && ready_w >= 7'd32 && !cmd_full && !cmd_en;
    // ---------------------------------------------------------------- read side: never ask for more than the FIFO holds
    reg  [6:0]  outst = 0;
    wire        cmd_r = st == READ && todo != 0 && outst <= 7'd32 && !cmd_full && !cmd_en;
    assign      rd_en = st == READ && !rd_empty;

    always @(posedge clk) begin
        // write pipeline
        w1 <= push; wa1 <= wa;
        for (i = 0; i < 128; i = i + 1) begin
            wh[2*i]   <= ^(wa[11:0]  & HM[23*i +: 12]);
            wh[2*i+1] <= ^(wa[22:12] & HM[23*i + 12 +: 11]);
            rh[2*i]   <= ^(ra[11:0]  & HM[23*i +: 12]);
            rh[2*i+1] <= ^(ra[22:12] & HM[23*i + 12 +: 11]);
        end
        wr_en   <= w1;
        wr_data <= mix(wh, wa1, pat, seed) ^ ((inject && wa1 == {first, 5'd5}) ? 128'd1 << 77 : 128'd0);
        if (push) begin
            wa <= wa + 1'b1;
            if (&wa[4:0]) fill <= fill - 1'b1;
        end
        ready_w <= ready_w + wr_en - (cmd_w ? 7'd32 : 7'd0);
        // read pipeline
        r1 <= rd_en; rd1 <= rd_data; ra1 <= ra; if (rd_en) ra <= ra + 1'b1;
        r2 <= r1; rd2 <= rd1; ra2 <= ra1; ex2 <= mix(rh, ra1, pat, seed);
        r3 <= r2; ra3 <= ra2; df <= rd2 ^ ex2;
        if (r3) begin
            words <= words + 1'b1;
            if (df != 0) begin
                errors <= errors + 1'b1;
                if (errors == 0) err_addr <= ra3;
                for (i = 0; i < 128; i = i + 1) if (df[i]) begin err_dq[i & 15] <= 1; err_beat[i >> 4] <= 1; end
            end
        end
        outst <= outst + (cmd_r ? 7'd32 : 7'd0) - rd_en;
        // commands: the address moves on after the clock in which the command is taken
        cmd_en <= cmd_w | cmd_r;
        cmd_instr <= st == READ ? 3'b001 : 3'b000;
        if (cmd_en) burst <= burst + 1'b1;
        if (cmd_w | cmd_r) todo <= todo - 1'b1;

        if (st == WRITE) t_wr <= t_wr + 1'b1;
        if (st == READ)  t_rd <= t_rd + 1'b1;
        case (st)
            WRITE:  if (todo == 0 && !cmd_en && wr_empty) begin st <= SETTLE; settle <= 0; end
            SETTLE: begin
                        settle <= settle + 1'b1; burst <= first; todo <= count; ra <= {first, 5'd0}; outst <= 0; ready_w <= 0;
                        if (&settle) begin
                            if (do_rd && count != 0) st <= READ; else begin st <= IDLE; busy <= 0; end
                        end
                    end
            READ:   if (todo == 0 && !cmd_en && outst == 0 && !r1 && !r2 && !r3) begin st <= IDLE; busy <= 0; end
            default: ;
        endcase
        if (start && st == IDLE) begin
            busy <= 1; errors <= 0; words <= 0; err_addr <= 0; err_dq <= 0; err_beat <= 0; t_wr <= 0; t_rd <= 0;
            burst <= first; wa <= {first, 5'd0}; fill <= count; todo <= count; ready_w <= 0; settle <= 0;
            st <= do_wr && count != 0 ? WRITE : SETTLE;
        end
        if (rst) begin st <= IDLE; busy <= 0; cmd_en <= 0; wr_en <= 0; w1 <= 0; r1 <= 0; r2 <= 0; r3 <= 0; ready_w <= 0; outst <= 0; end
    end
endmodule
`default_nettype wire
