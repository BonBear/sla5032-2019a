// One PLL for both memory controllers. MHZ = 250: 500 MHz pair for the memory pins; MHZ = 312: 625 MHz pair (312.5 MHz DDR2).
// Always 125 MHz logic, 62.5 MHz calibration and 25 MHz USB
`default_nettype none
module ddr_clocks #(parameter MHZ = 250) (
    input  wire clk100, rst_i,
    output wire clk0, clk25, rst0, async_rst, drp_clk,
    output wire x2_1, x2n_1, ce0_1, ce90_1, lock_1,
    output wire x2_3, x2n_3, ce0_3, ce90_3, lock_3
);
    wire fb, u0, u180, ulog, udrp, u25, locked;
    PLL_BASE #(.CLKIN_PERIOD(10.0), .CLKFBOUT_MULT(MHZ == 312 ? 25 : 5), .DIVCLK_DIVIDE(MHZ == 312 ? 4 : 1), .CLKOUT0_DIVIDE(1), .CLKOUT1_DIVIDE(1), .CLKOUT1_PHASE(180.0),
               .CLKOUT2_DIVIDE(MHZ == 312 ? 5 : 4), .CLKOUT3_DIVIDE(MHZ == 312 ? 10 : 8), .CLKOUT4_DIVIDE(MHZ == 312 ? 25 : 20), .COMPENSATION("INTERNAL"))
        pll (.CLKIN(clk100), .CLKFBIN(fb), .CLKFBOUT(fb), .CLKOUT0(u0), .CLKOUT1(u180), .CLKOUT2(ulog), .CLKOUT3(udrp), .CLKOUT4(u25),
             .CLKOUT5(), .LOCKED(locked), .RST(1'b0));
    BUFG   bl (.I(ulog), .O(clk0));
    BUFG   bu (.I(u25),  .O(clk25));
    BUFGCE bd (.I(udrp), .O(drp_clk), .CE(locked));
    BUFPLL_MCB m1 (.IOCLK0(x2_1), .IOCLK1(x2n_1), .LOCKED(locked), .GCLK(drp_clk), .SERDESSTROBE0(ce0_1), .SERDESSTROBE1(ce90_1),
                   .PLLIN0(u0), .PLLIN1(u180), .LOCK(lock_1));
    BUFPLL_MCB m3 (.IOCLK0(x2_3), .IOCLK1(x2n_3), .LOCKED(locked), .GCLK(drp_clk), .SERDESSTROBE0(ce0_3), .SERDESSTROBE1(ce90_3),
                   .PLLIN0(u0), .PLLIN1(u180), .LOCK(lock_3));
    // rst_i (from a register) restarts the memory controllers, including their calibration
    reg up = 0;
    always @(posedge drp_clk or posedge rst_i) if (rst_i) up <= 0; else if (lock_1 & lock_3) up <= 1;
    assign async_rst = rst_i | ~up;
    reg [24:0] sr = {25{1'b1}};
    always @(posedge clk0 or posedge async_rst) if (async_rst) sr <= {25{1'b1}}; else sr <= sr << 1;
    assign rst0 = sr[24];
endmodule
`default_nettype wire
