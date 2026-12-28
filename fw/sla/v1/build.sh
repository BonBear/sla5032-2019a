#!/bin/bash
# Runs inside the ISE container:  fw/ise/ise.sh run bash sla/build.sh [sim|bit]
set -e -o pipefail
V=${1:-bit}; set --
source /opt/Xilinx/14.7/ISE_DS/settings64.sh > /dev/null
cd "$(dirname "$0")"; SRC=$PWD; PART=xc6slx16-2-ftg256; T=sla_top
OUT=${OUT:-$SRC/build}; mkdir -p "$OUT"; B=/tmp/$V; mkdir -p "$B"; cd "$B"
trap 'cp -f *.syr *.bld *.mrp *.par *.twr *.pad *.bgn *.drc *.log "$OUT" 2>/dev/null || true' EXIT
if [ "$V" = sim ]; then
  vlogcomp "${DUT:-$SRC/sla_top.v}" "$SRC/tb.v" "$XILINX/verilog/src/glbl.v" > sim.log 2>&1 || { tail -20 sim.log; exit 1; }
  fuse -L unisims_ver -o tb.exe work.tb work.glbl >> sim.log 2>&1 || { tail -20 sim.log; exit 1; }
  printf "run all\nquit\n" > run.tcl; PARTS="${PARTS:-0 1 2 3 4 5 6 7 8}"
  for i in $PARTS; do mkdir -p r$i; (cd r$i; ln -sf ../isim isim; ../tb.exe -testplusarg part=$i -tclbatch ../run.tcl > ../part$i.log 2>&1 || true) & done; wait
  bad=0; for i in $PARTS; do echo "part $i: $(grep -E "^(TB|FAIL|ERROR)" part$i.log | head -6 | tr '\n' ';')"; grep -q "^TB OK" part$i.log || bad=1; done
  [ $bad = 0 ] && echo "ALL PARTS OK"; exit $bad
fi
q() { "$@" > step.log 2>&1 || { grep -E "ERROR" -A4 step.log | head -40; exit 1; }; }
echo "verilog work \"$SRC/sla_top.v\"" > p.prj
echo "run -ifn p.prj -ofn $T.ngc -top $T -p $PART -opt_mode Speed -opt_level 2 -iobuf YES -register_balancing no" > p.xst
q xst -ifn p.xst -ofn $T.syr
q ngdbuild -p $PART -uc "$SRC/sla.ucf" $T.ngc $T.ngd
q map -w -p $PART -ol high -logic_opt on -pr b -o ${T}_map.ncd $T.ngd $T.pcf
q par -w -ol high ${T}_map.ncd $T.ncd $T.pcf
q trce -v 3 $T.ncd $T.pcf -o $T.twr
grep -E "Timing errors|Minimum period|timing errors" $T.twr
grep -E "Number of (Slice Registers|Slice LUTs|RAMB16|occupied)" ${T}_map.mrp
grep -q "Timing errors: 0" $T.twr || { grep -E "^Slack" -A6 $T.twr | head -40; echo "TIMING FAILED, no bitstream"; exit 1; }
q bitgen -w -g StartUpClk:CCLK -g UnusedPin:PullDown -g CRC:Enable $T.ncd $T.bit $T.pcf
cp $T.bit "$OUT/"; ls -l "$OUT/$T.bit"
