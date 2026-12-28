"""Make two files from the generated controller in ddr/. Neither is kept in git:
    ddr_pair.v     from user_design/rtl/ddr.v: both controllers share one PLL (src/ddr_clocks.v)
    ddr_mem.ucf    from user_design/par/ddr.ucf: the memory's pins and constraints, without the generated clock and reset inputs

    fw/ise/ise.sh run bash ddr/mig/gen.sh     generates ddr/ (Xilinx's files, not kept in git)
    python fw/ddr/mig/make_pair.py
"""
import re
from pathlib import Path
H = Path(__file__).resolve().parent
s = (H / "ddr/user_design/rtl/ddr.v").read_text()
a, b = s.index("// Infrastructure-1 instantiation"), s.index("// Controller-1 instantiation")
s = s[:a] + """   ddr_clocks #(.MHZ(C1_MEMCLK_PERIOD == 3200 ? 312 : 250)) clocks (.clk100(c1_sys_clk), .rst_i(c1_sys_rst_i), .clk0(c1_clk0), .clk25(clk25), .rst0(c1_rst0), .async_rst(c1_async_rst),
      .drp_clk(c1_mcb_drp_clk),
      .x2_1(c1_sysclk_2x), .x2n_1(c1_sysclk_2x_180), .ce0_1(c1_pll_ce_0), .ce90_1(c1_pll_ce_90), .lock_1(c1_pll_lock),
      .x2_3(c3_sysclk_2x), .x2n_3(c3_sysclk_2x_180), .ce0_3(c3_pll_ce_0), .ce90_3(c3_pll_ce_90), .lock_3(c3_pll_lock));
   assign c3_clk0 = c1_clk0; assign c3_rst0 = c1_rst0; assign c3_async_rst = c1_async_rst; assign c3_mcb_drp_clk = c1_mcb_drp_clk;

""" + s[b:]
s, n = re.subn(r"^module ddr\b", "module ddr_pair", s, flags=re.M)
port = "   input                                            c1_sys_clk,"
assert n == 1 and port in s
s = s.replace(port, "   output                                           clk25,\n" + port, 1)
(H / "ddr_pair.v").write_text(s, newline="\n")

u = [l for l in (H / "ddr/user_design/par/ddr.ucf").read_text().splitlines()
     if l.strip() and not l.lstrip().startswith("#") and not re.search(r"VCCAUX|sys_clk|sys_rst|SYS_CLK", l)]
u = [re.sub(r'^(NET|INST) "(memc|c)\?_', r'\1 "mem/\2?_', l) for l in u]       # the controller is the instance "mem"
assert sum("LOC" in l for l in u) == 2 * 46 and sum('"mem/' in l for l in u) == 4
(H / "ddr_mem.ucf").write_text("\n".join(u) + "\n", newline="\n")
