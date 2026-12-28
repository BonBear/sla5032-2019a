#!/bin/bash
# Runs inside the ISE container:  fw/ise/ise.sh run bash ddr/build.sh [sim|bit] [250|312]
set -e -o pipefail
V=${1:-bit}; F=${2:-250}; PS=$([ $F = 312 ] && echo 3200 || echo 4000); set --
source /opt/Xilinx/14.7/ISE_DS/settings64.sh > /dev/null
cd "$(dirname "$0")"; SRC=$PWD; PART=xc6slx16-2-ftg256; T=ddr_top; OUT=${OUT:-$SRC/build}; mkdir -p "$OUT"; B=/tmp/ddr_$V$F; mkdir -p $B; cd $B
M=$SRC/mig/ddr/user_design; R=$M/rtl
FILES="$SRC/src/ddr_top.v $SRC/src/mem_engine.v $SRC/src/ddr_clocks.v $SRC/mig/ddr_pair.v $R/memc_wrapper.v $R/mcb_controller/*.v"
# the I2C register module is shared with the capture design
sed -n '/^module i2c_regs/,/^endmodule/p' "$SRC/../sla/sla_top.v" > i2c_regs.v
trap 'mkdir -p "$OUT/$V$F"; cp -f *.syr *.bld *.mrp *.par *.twr *.pad *.bgn *.drc *.log "$OUT/$V$F" 2>/dev/null || true' EXIT
if [ $V = sim ]; then
  { vlogcomp -i "$SRC/src" $FILES i2c_regs.v "$SRC/src/tb.v" "$XILINX/verilog/src/glbl.v" &&
    vlogcomp -d x1Gb -d sg3 -d x16 -i "$M/sim" "$M/sim/ddr2_model_c1.v" "$M/sim/ddr2_model_c3.v" &&
    fuse -L unisims_ver -L secureip -o tb.exe work.tb work.glbl; } > compile.log 2>&1 || { grep -i error -A3 compile.log | head -40; exit 1; }
  printf "run all\nquit\n" > run.tcl; ./tb.exe -tclbatch run.tcl > sim.log 2>&1 || true
  grep -E "^(TB|FAIL|ERROR)" sim.log | head -40; grep -ciE "violation|ERROR" sim.log || true; grep -q "^TB OK" sim.log; exit
fi
q() { "$@" > step.log 2>&1 || { grep -E "ERROR" -A4 step.log | head -40; exit 1; }; }
for f in $FILES i2c_regs.v; do echo "verilog work \"$f\""; done > p.prj
echo "run -ifn p.prj -ofn $T.ngc -top $T -generics {PS=$PS} -p $PART -opt_mode Speed -opt_level 1 -iobuf YES -vlgincdir {$SRC/src} -register_balancing no" > p.xst
q xst -ifn p.xst -ofn $T.syr
cat "$SRC/src/ddr.ucf" "$SRC/mig/ddr_mem.ucf" > $T.ucf      # our constraints + the memory's
q ngdbuild -p $PART -uc $T.ucf $T.ngc $T.ngd
q map -w -p $PART -ol high -logic_opt on -pr b -o ${T}_map.ncd $T.ngd $T.pcf
q par -w -ol high ${T}_map.ncd $T.ncd $T.pcf
q trce -v 3 $T.ncd $T.pcf -o $T.twr
grep -E "Timing errors|Minimum period" $T.twr
grep -E "Number of (Slice Registers|Slice LUTs|RAMB16|occupied|MCB|PLL|BUFG)" ${T}_map.mrp
grep -q "Timing errors: 0" $T.twr || { grep -E "^Slack" -A6 $T.twr | head -40; echo "TIMING FAILED, no bitstream"; exit 1; }
q bitgen -w -g StartUpClk:CCLK -g UnusedPin:PullDown -g CRC:Enable $T.ncd $T.bit $T.pcf
cp $T.bit "$OUT/ddr_$F.bit"; ls -l "$OUT/ddr_$F.bit"
