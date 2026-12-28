#!/bin/bash
# Runs inside the ISE container:  fw/ise/ise.sh run bash pinfinder/build.sh [sim|up|down|float|low]
set -e -o pipefail
V=${1:-up}; set --          # settings64.sh reads the positional arguments, so clear them first
source /opt/Xilinx/14.7/ISE_DS/settings64.sh > /dev/null
cd "$(dirname "$0")"; SRC=$PWD; PART=xc6slx16-2-ftg256
OUT=${OUT:-$SRC/build}; mkdir -p "$OUT"; B=/tmp/${TAG:-$V}; mkdir -p "$B"; cd "$B"
trap 'cp -f *.syr *.bld *.mrp *.par *.twr *.pad *.bgn *.drc *.log "$OUT" 2>/dev/null || true' EXIT
if [ "$V" = sim ]; then
  vlogcomp "${DUT:-$SRC/pinfinder.v}" "$SRC/tb.v" "$XILINX/verilog/src/glbl.v" > sim.log
  fuse -L unisims_ver -o tb.exe work.tb work.glbl >> sim.log
  printf "run all\nquit\n" > run.tcl; ./tb.exe -tclbatch run.tcl >> sim.log 2>&1
  grep -E "^(TB|FAIL|FRAME|gate)" sim.log; grep -q "^TB OK" sim.log; exit
fi
echo "verilog work \"$SRC/pinfinder.v\"" > p.prj
echo "run -ifn p.prj -ofn $V.ngc -top pinfinder -p $PART -opt_mode Speed -opt_level 1 -iobuf YES" > p.xst
xst -ifn p.xst -ofn $V.syr > /dev/null
ngdbuild -p $PART -uc "$SRC/pinfinder_$V.ucf" $V.ngc $V.ngd > /dev/null
map -w -p $PART -o ${V}_map.ncd $V.ngd $V.pcf > /dev/null
par -w ${V}_map.ncd $V.ncd $V.pcf > /dev/null
trce -v 1 $V.ncd $V.pcf -o $V.twr > /dev/null
bitgen -w -g StartUpClk:CCLK -g UnusedPin:PullDown -g CRC:Enable $V.ncd $V.bit $V.pcf > /dev/null
cp $V.bit "$OUT/pinfinder_$V.bit"; ls -l "$OUT/pinfinder_$V.bit"
grep -E "All constraints|timing errors|Timing errors" $V.par $V.twr || true
