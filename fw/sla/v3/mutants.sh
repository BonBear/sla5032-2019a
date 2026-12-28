#!/bin/bash
# Runs inside the ISE container: puts one fault at a time into sla_top.v; the test bench must catch each.
cd "$(dirname "$0")"; S=$PWD
one() { # name, part, sed expression
  d=/tmp/m_$1; mkdir -p $d; sed "$3" sla_top.v > $d/dut.v
  cmp -s sla_top.v $d/dut.v && { echo "$1: NOT APPLIED"; return; }
  sed "s#B=/tmp/\$V\$R#B=$d/b#" build.sh > $d/build.sh
  (cd $d; sed -i "s#^cd \"\$(dirname.*#cd $S; SRC=\$PWD; PART=x; T=x#" build.sh; OUT=$d/out DUT=$d/dut.v PARTS="$2" timeout 400 bash build.sh sim > log 2>&1) && echo "$1: MISSED" || echo "$1: caught ($(grep -oE 'FAIL [^;]*|ERROR[^;]*' $d/log | head -1))"
}
one force 8 "s/cmax <= &rc_next\[15:4\]/cmax <= 1'b0/" &
one cnt3 6 "s/m\[1\] ? 16'd1 : m\[0\] ? 16'd2 : rc + 16'd3/m[1] ? 16'd1 : m[0] ? 16'd1 : rc + 16'd3/" &
one lane 3 "s/ok\[2\] ? 2'd2 : 2'd3/ok[2] ? 2'd1 : 2'd3/" &
one bank 1 "s/dk\[7:6\] <= wnext\[1:0\] + cm\[0\]/dk[7:6] <= wnext[1:0]/" &
wait
one order 6 "s/.Q1(xi\[k\]), .Q2(xi\[32+k\])/.Q2(xi[k]), .Q1(xi[32+k])/" &
one trim 5 "s/(head ? excess\[15:0\] : 16'd0)/16'd0/" &
one flag 1 "s/full_n \& flagb/1'b1/" &
one strobe 0 "s@initial begin slwr_n = 1'b1@initial begin slwr_n = 1'b0@" &
wait
one edge 3 "s/(trg_edge\[i\] \& ~hd\[32\*l + i\])/1'b0/" &
one step 9 "s/step <= rdiv - 19'd4/step <= rdiv - 19'd3/" &
one addr 0 "s/7'h70) begin/7'h51) begin/" &
wait
