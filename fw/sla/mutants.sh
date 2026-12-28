#!/bin/bash
# Runs inside the ISE container: puts one fault at a time into sla_top.v or mem_port.v; the test bench must catch each.
# All of them take about 20 minutes. Some of them: mutants.sh trailer queue ...
ONLY=" $* "
cd "$(dirname "$0")"; S=$PWD
one() { # name, part, sed expression
  [ "$ONLY" = "  " ] || [[ "$ONLY" == *" $1 "* ]] || return
  d=/tmp/m_$1; mkdir -p $d; cp sla_top.v mem_port.v $d; sed -i "$3" $d/sla_top.v $d/mem_port.v
  cmp -s sla_top.v $d/sla_top.v && cmp -s mem_port.v $d/mem_port.v && { echo "$1: NOT APPLIED"; return; }
  sed "s#B=/tmp/\$V\$R#B=$d/b#" build.sh > $d/build.sh
  (cd $d; sed -i "s#^cd \"\$(dirname.*#cd $S; SRC=\$PWD; PART=x; T=x#" build.sh; OUT=$d/out DUT=$d/sla_top.v PORT=$d/mem_port.v PARTS="$2" timeout 400 bash build.sh sim > log 2>&1); r=$?
  why=$(cat $d/b/part*.log 2>/dev/null | grep -m1 FAIL)
  if [ $r = 0 ]; then echo "$1: MISSED"; elif [ -n "$why" ]; then echo "$1: caught ($why)"
  elif [ $r = 124 ]; then echo "$1: hangs, no FAIL within 400 s"; else echo "$1: NOT TESTED, exit $r: $(tail -1 $d/log)"; fi
}
one force 8 "s/rn > 29'd65535/rn > 29'd131071/" &
one lane 3 "s/ok\[2\] ? 2'd2 : 2'd3/ok[2] ? 2'd1 : 2'd3/" &
one trim 5 "s/skip0 <= over\[32\] ? 29'd0 : over\[28:0\]/skip0 <= 29'd0/" &
one flag 1 "s/full_n \& flagb/1'b1/" &
wait
one strobe 0 "s@initial begin slwr_n = 1'b1@initial begin slwr_n = 1'b0@" &
one addr 0 "s/7'h70) begin/7'h51) begin/" &
one step 9 "s/step <= rdiv - 19'd4/step <= rdiv - 19'd3/" &
one edge 3 "s/(trg_edge\[i\] \& ~hd\[32\*l + i\])/1'b0/" &
wait
one order 6 "s/.Q1(xi\[k\]), .Q2(xi\[32+k\])/.Q2(xi[k]), .Q1(xi[32+k])/" &
one quiet 6 "s/dq <= have \& ~|mr;/dq <= have \& ~|mr[2:0];/" &
one skid 11 "s/sv <= erun \& eraw;/sv <= 0;/" &
one reserve 10 "s/(nblk < resv ? nblk : resv)/0/" &
wait
one trailer 10 "s/if (idx == 0) gst <= gsum/if (idx == 1) gst <= gsum/" &
one queue 1 "s/wr_count < 7'd44/wr_count < 7'd66/" &
one clock 7 "s/if (sw == 32) sel400 <= use400/if (sw == 32) sel400 <= 1/" &
wait
one longwait 8 "s/qmax <= qc\[CW\] \& ~erun/qmax <= 0/" &
one rewind 2 "s/wire         stop = pend | rw_s\[1\]/wire         stop = pend/" &
wait
