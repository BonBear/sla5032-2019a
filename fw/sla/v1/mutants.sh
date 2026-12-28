#!/bin/bash
# Runs inside the ISE container: puts one fault at a time into sla_top.v; the test bench must catch each.
cd "$(dirname "$0")"; S=$PWD
one() { # name, part, sed expression
  d=/tmp/m_$1; mkdir -p $d; sed "$3" sla_top.v > $d/dut.v
  cmp -s sla_top.v $d/dut.v && { echo "$1: NOT APPLIED"; return; }
  sed "s#/tmp/\$V#$d/b#" build.sh > $d/build.sh
  (cd $d; sed -i "s#^cd \"\$(dirname.*#cd $S; SRC=\$PWD; PART=x; T=x#" build.sh; OUT=$d/out DUT=$d/dut.v PARTS="$2" timeout 100 bash build.sh sim > log 2>&1) && echo "$1: MISSED" || echo "$1: caught ($(grep -oE 'FAIL [^;]*|ERROR[^;]*' $d/log | head -1))"
}
one count 8 "s/16'hFFFD/16'hFFFE/" &
one trigpos 3 "s/postc <= 27'd1;/postc <= 27'd2;/" &
one trim 5 "s/(head ? excess\[15:0\] : 16'd0)/16'd0/" &
one flag 1 "s/full_n \& flagb/1'b1/" &
one addr 0 "s/7'h70) begin/7'h51) begin/" &
one edge 3 "s/(trg_edge\[i\] \& ~x_ne\[i\])/1'b0/" &
one strobe 0 "s@initial begin slwr_n = 1'b1@initial begin slwr_n = 1'b0@" &
wait
