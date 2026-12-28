#!/usr/bin/env bash
# Helper for the ISE 14.7 container (run in Git Bash on Windows).
#   ./ise.sh check            verify the downloaded installer against known checksums
#   ./ise.sh run <command>    run a command in the container, with fw/ as /work
# The installer and Xilinx.lic are looked for in the repo root (override with ISE_DOWNLOADS).
# The host ID (MAC address) your licence is made for goes in fw/ise/mac.local or ISE_MAC.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$PATH:$(cygpath -u "$LOCALAPPDATA")/Programs/DockerDesktop/resources/bin" MSYS_NO_PATHCONV=1
IMAGE=sla5032-ise:base
VOLUME=ise147                # holds the ISE installation, /opt/Xilinx in the container
NET=ise-offline              # internal network: gives a fixed MAC (licence host ID) but no internet access
MAC="${ISE_MAC:-$(cat "$HERE/mac.local" 2>/dev/null || echo 02:42:ac:11:00:02)}"   # the host ID that your own Xilinx.lic is made for; not in git
DL="$(cygpath -u "${ISE_DOWNLOADS:-$HERE/../..}")"
TAR=Xilinx_ISE_DS_Lin_14.7_1015_1.tar
# Not published by AMD where we could see it; taken from two independent guides.
SHA1=4a1d86acd78854b039c88c429854612823942977   # github.com/codepainters/ise14
MD5=e8065b2ffb411bb74ae32efa475f9817            # quoted in web search results for ISE install guides

case "${1:-}" in
check)
  [ -f "$DL/$TAR" ] || { echo "not found: $(cygpath -m "$DL/$TAR")"; exit 1; }
  T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
  sha1sum < "$DL/$TAR" > "$T/sha1" & md5sum < "$DL/$TAR" > "$T/md5" & wait
  bad=0
  [ "$(cut -c1-40 "$T/sha1")" = "$SHA1" ] && echo "SHA-1 OK" || { echo "SHA-1 MISMATCH: $(cat "$T/sha1")"; bad=1; }
  [ "$(cut -c1-32 "$T/md5")" = "$MD5" ] && echo "MD5 OK" || { echo "MD5 MISMATCH: $(cat "$T/md5")"; bad=1; }
  exit $bad ;;
run)
  shift
  docker network inspect "$NET" >/dev/null 2>&1 || docker network create --internal "$NET" >/dev/null
  lic=()
  [ -f "$DL/Xilinx.lic" ] && lic=(-v "$(cygpath -m "$DL/Xilinx.lic"):/license/Xilinx.lic:ro")
  exec docker run --rm --network "$NET" --mac-address "$MAC" --hostname ise \
    -v "$(cygpath -m "$HERE/.."):/work" -v "$VOLUME:/opt/Xilinx" ${lic[@]+"${lic[@]}"} "$IMAGE" "$@" ;;
*) sed -n '2,5p' "${BASH_SOURCE[0]}"; exit 2 ;;
esac
