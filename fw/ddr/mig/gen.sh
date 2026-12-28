#!/bin/bash
# Runs inside the ISE container: generate the memory controller from mig.prj
set --; source /opt/Xilinx/14.7/ISE_DS/settings64.sh >/dev/null; S=$(cd "$(dirname "$0")"; pwd)
rm -rf /tmp/g; mkdir /tmp/g; cp $S/mig.prj $S/ddr.xco $S/ddr.cgp /tmp/g; cd /tmp/g; unset DISPLAY
coregen -b ddr.xco -p ddr.cgp > log 2>&1; echo "coregen rc $?"; grep -iE "error|warn|success" log | head -20; tail -25 log; cat ddr*.log mig.log 2>/dev/null | grep -i error | head
find ddr -type f | head -60; [ -d ddr ] && cp -r ddr $S/
