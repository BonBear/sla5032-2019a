#!/bin/bash
# Runs inside the ISE container:  fw/ise/ise.sh run bash sla/build.sh sim [500|400]  or  bash sla/build.sh bit
set -e -o pipefail
V=${1:-bit}; R=${2:-500}; set --
source /opt/Xilinx/14.7/ISE_DS/settings64.sh > /dev/null
cd "$(dirname "$0")"; SRC=$PWD; PART=xc6slx16-2-ftg256; T=sla_top
OUT=${OUT:-$SRC/build}; mkdir -p "$OUT"; N=sla_$R; [ $V = bit ] && N=sla; B=/tmp/$V$R; mkdir -p "$B"; cd "$B"
trap 'mkdir -p "$OUT/$N"; cp -f *.syr *.bld *.mrp *.par *.twr *.pad *.bgn *.drc *.log "$OUT/$N" 2>/dev/null || true' EXIT
if [ "$V" = sim ]; then
  # part 6 uses the real input circuits, the others a simple input (much faster)
  for v in full simple; do ( mkdir -p $v; cd $v; d=; [ $v = simple ] && d="-d SIMPLE_INPUT"
    vlogcomp -d MULT=$((R / 50)) $d "${DUT:-$SRC/sla_top.v}" "${PORT:-$SRC/mem_port.v}" "$SRC/mem_model.v" "$SRC/tb.v" "$XILINX/verilog/src/glbl.v" > sim.log 2>&1 &&
    fuse -L unisims_ver -o tb.exe work.tb work.glbl >> sim.log 2>&1 || { grep -i error -A3 sim.log; } ) & done; wait
  printf "run all\nquit\n" > run.tcl; PARTS="${PARTS:-0 1 2 3 4 5 6 7 8 9 10 11}"
  for i in $PARTS; do v=simple; [ $i = 6 ] && v=full
    mkdir -p r$i; (cd r$i; ln -sfn ../$v/isim isim; ../$v/tb.exe -testplusarg part=$i -tclbatch ../run.tcl > ../part$i.log 2>&1 || true) & done; wait
  bad=0; for i in $PARTS; do echo "part $i: $(grep -E "^(TB|FAIL|ERROR)" part$i.log | head -14 | tr '\n' ';')"; grep -q "^TB OK" part$i.log || bad=1; done
  [ $bad = 0 ] && echo "ALL PARTS OK"; exit $bad
fi
q() { "$@" > step.log 2>&1 || { grep -E "ERROR" -A4 step.log | head -40; exit 1; }; }
M=$SRC/../ddr/mig/ddr/user_design/rtl
for f in $SRC/sla_top.v $SRC/mem_port.v $SRC/../ddr/src/ddr_clocks.v $SRC/../ddr/mig/ddr_pair.v $M/memc_wrapper.v $M/mcb_controller/*.v; do echo "verilog work \"$f\""; done > p.prj
echo "run -ifn p.prj -ofn $T.ngc -top $T -p $PART -opt_mode Speed -opt_level 2 -iobuf YES -register_balancing no" > p.xst
q xst -ifn p.xst -ofn $T.syr
cat "$SRC/sla.ucf" "$SRC/../ddr/mig/ddr_mem.ucf" > $T.ucf      # our constraints + the memory's
q ngdbuild -p $PART -uc $T.ucf $T.ngc $T.ngd
q map -w -p $PART -ol high -logic_opt on -pr b -o ${T}_map.ncd $T.ngd $T.pcf
q par -w -ol high ${T}_map.ncd $T.ncd $T.pcf
q trce -v 3 $T.ncd $T.pcf -o $T.twr
grep -E "Timing errors|Minimum period|timing errors" $T.twr
grep -E "Number of (Slice Registers|Slice LUTs|RAMB16|occupied|PLL|BUFG)" ${T}_map.mrp
grep -q "Timing errors: 0" $T.twr || { grep -E "^Slack" -A6 $T.twr | head -40; echo "TIMING FAILED, no bitstream"; exit 1; }
q bitgen -w -g StartUpClk:CCLK -g UnusedPin:PullDown -g CRC:Enable $T.ncd $T.bit $T.pcf
cp $T.bit "$OUT/$N.bit"; ls -l "$OUT/$N.bit"
