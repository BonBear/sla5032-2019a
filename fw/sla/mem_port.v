// One DDR2 chip seen from the capture: a queue in front of the controller that writes whole blocks (32 words of 128 bits)
// to consecutive block addresses, and single read requests when nothing is being written.
`default_nettype none
module mem_port #(parameter BW = 18) (
    input  wire         clk,
    input  wire         restart,                    // next block goes to address 0
    input  wire         push,
    input  wire [127:0] din,
    output reg          idle = 1,                   // every word pushed has been handed over with its command
    output reg          overflow = 0,
    input  wire         rq,                         // read request, only when idle and rq_ok
    input  wire [BW-1:0] rq_blk,
    input  wire [4:0]   rq_word,
    input  wire [5:0]   rq_bl,
    output wire         rq_ok,
    output reg          rd_v = 0,                   // one word is kept here, away from the controller's slow flag
    output reg  [127:0] rd_d = 0,
    input  wire         rd_pop,
    output reg          rd_none = 1,                // no read data on its way or waiting
    // controller port
    output reg          cmd_en = 0,
    output reg  [2:0]   cmd_instr = 0,
    output reg  [5:0]   cmd_bl = 0,
    output reg  [29:0]  cmd_addr = 0,
    input  wire         cmd_full,
    output reg          wr_en = 0,
    output reg  [127:0] wr_data = 0,
    input  wire [6:0]   wr_count,
    output wire         rd_en,
    input  wire [127:0] rd_data,
    input  wire         rd_empty
);
    (* RAM_STYLE = "BLOCK" *) reg [127:0] mem [0:511];
    reg  [127:0] q = 0;
    reg  [8:0]   wp = 0, rp = 0;
    reg  [8:0]   level = 0;
    reg          some = 0, qv = 0, room = 0;
    reg  [6:0]   nocmd = 0;                         // words in the controller that have no command yet
    reg  [BW-1:0] blk = 0;
    reg  [6:0]   outst = 0;
    wire         take = some & room & level != 0;
    wire         cmd_w = nocmd[6:5] != 0 & ~cmd_full & ~cmd_en;
    always @(posedge clk) if (push) mem[wp] <= din;
    always @(posedge clk) if (take) q <= mem[rp];
    always @(posedge clk) begin
        if (push) wp <= wp + 1'b1;
        if (take) rp <= rp + 1'b1;
        level <= level + push - take;
        some  <= level != 0;                        // one clock late, so the word is really in the RAM
        room  <= wr_count < 7'd44;
        if (push & (&level[8:1])) overflow <= 1;
        qv <= take; wr_en <= qv; wr_data <= q;
        nocmd <= nocmd + wr_en - (cmd_w ? 7'd32 : 7'd0);
        cmd_en <= cmd_w | rq;
        cmd_instr <= rq ? 3'b001 : 3'b000;
        cmd_bl <= rq ? rq_bl : 6'd31;
        cmd_addr <= 30'd0;
        cmd_addr[BW+8:4] <= rq ? {rq_blk, rq_word} : {blk, 5'd0};
        if (restart) blk <= 0; else if (cmd_w) blk <= blk + 1'b1;
        idle <= level == 0 & ~push & ~some & ~qv & ~wr_en & nocmd == 0 & ~cmd_en;
        outst <= outst + (rq ? rq_bl + 7'd1 : 7'd0) - (rd_pop & rd_v);
        if (rd_en) begin rd_v <= 1; rd_d <= rd_data; end else if (rd_pop) rd_v <= 0;
        rd_none <= outst == 0 & ~rq;
    end
    assign rq_ok = ~cmd_full & ~cmd_en;
    assign rd_en = ~rd_empty & (~rd_v | rd_pop);
endmodule
`default_nettype wire
