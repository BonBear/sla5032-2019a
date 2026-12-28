#!/bin/bash
# Proof that tb.v notices faults: the original must pass and every mutant of pinfinder.v must fail.
#   fw/ise/ise.sh run bash pinfinder/mutants.sh
cd "$(dirname "$0")"
one() {   # name, sed expression
  t=/tmp/mut_$1; mkdir -p "$t"; sed "$2" pinfinder.v > "$t/dut.v"
  if [ "$1" != original ] && cmp -s pinfinder.v "$t/dut.v"; then echo "ERROR $1: change did not apply"; return; fi
  DUT=$t/dut.v OUT=$t TAG=w_$1 bash build.sh sim > "$t/out" 2>&1
  if grep -q "^TB OK" "$t/out"; then r=pass; elif grep -q "^TB FAILED" "$t/out"; then r=fail; else r=norun; fi
  want=fail; [ "$1" = original ] && want=pass
  [ $r = $want ] && s=ok || s=ERROR
  echo "$s $1: $r $(grep '^FAIL' "$t/out" | sort | uniq -c | sort -rn | head -2 | tr -s ' ' | tr '\n' ';')"
}
export -f one
xargs -P 4 -d '\n' -n 1 bash -c 'one "${0%%#*}" "${0#*#}"' <<'LIST' | tee /tmp/mut_all
original#
magic#s/A55A5032/A55A5033/
bitorder#s/{sr\[W-2:0\], 1'b0}/{1'b0, sr[W-1:1]}/
seen0#s/seen0) | ~p1/seen0) | p1/
seen1stuck#s/{N{1'b0}} : seen1) | p1/{N{1'b0}} : seen1)/
select#s/if (cs_rise) sel <= cmd/if (cs_rise) sel <= 0/
slow#s/raw_s\[2:1\] == 2'b01/raw_s[2:1] == 2'b11/
prescaler#s/pre\[7\]}/pre[6]}/
LIST
! grep -q ERROR /tmp/mut_all && [ "$(wc -l < /tmp/mut_all)" = 8 ]
