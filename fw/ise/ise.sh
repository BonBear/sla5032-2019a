#!/usr/bin/env bash
# Helper for the ISE 14.7 container (run in Git Bash on Windows).
#   ./ise.sh check            verify the downloaded installer against known checksums
#   ./ise.sh install          build the container image and install ISE WebPACK in a Docker volume (once; 5-20 minutes, 40 GB free disk)
#   ./ise.sh run <command>    run a command in the container, with fw/ as /work
# The installer and Xilinx.lic are looked for in the repo root (override with ISE_DOWNLOADS).
# The host ID (MAC address) your licence is made for goes in fw/ise/mac.local or ISE_MAC.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$PATH:$(cygpath -u "$LOCALAPPDATA")/Programs/DockerDesktop/resources/bin" MSYS_NO_PATHCONV=1
IMAGE="${ISE_IMAGE:-sla5032-ise:base}"
VOLUME="${ISE_VOLUME:-ise147}"   # holds the ISE installation, /opt/Xilinx in the container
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
install)
  "${BASH_SOURCE[0]}" check
  docker version >/dev/null || { echo "Docker is not running"; exit 1; }
  if docker volume inspect "$VOLUME" >/dev/null 2>&1; then
    echo "The Docker volume $VOLUME already exists, so ISE is probably installed. Nothing was changed. To start over, remove it first: docker volume rm $VOLUME"; exit 1
  fi
  echo "== 1/4 building the image $IMAGE"
  docker build -q -t "$IMAGE" "$(cygpath -m "$HERE")"
  UNPACKED="$VOLUME-installer"; LOG="$HERE/install.log"; MINE=()
  trap '[ ${#MINE[@]} = 0 ] || docker volume rm "${MINE[@]}" >/dev/null 2>&1 || true' EXIT      # removes only what this run created
  docker volume inspect "$UNPACKED" >/dev/null 2>&1 && { echo "The Docker volume $UNPACKED already exists, remove it first"; exit 1; }
  docker volume create "$UNPACKED" >/dev/null; MINE=("$UNPACKED")
  echo "== 2/4 unpacking the installer (a few minutes)"
  mkdir -p "$HERE/licenses"
  docker run --rm --network none -v "$(cygpath -m "$DL/$TAR"):/in.tar:ro" -v "$UNPACKED:/inst" -v "$(cygpath -m "$HERE/licenses"):/lic" "$IMAGE" bash -c '
    set -e; tar -xf /in.tar -C /inst; f=$(find /inst -name "unified_*_eulas.txt"); [ "$(echo "$f" | wc -l)" -ge 2 ]; cp $f /lic/'
  echo "== 3/4 licence agreements"
  echo "Read the agreements from Xilinx and others before you go on:"
  for f in "$HERE"/licenses/unified_*_eulas.txt; do echo "    $(cygpath -w "$f")"; done
  read -r -p 'Type "I accept" to accept all of them, anything else to stop: ' answer || answer=
  [ "$answer" = "I accept" ] || { echo "Not accepted, nothing was installed"; exit 1; }
  echo "== 4/4 installing (a few minutes or more, log in $(cygpath -w "$LOG"))"
  docker volume create "$VOLUME" >/dev/null; MINE+=("$VOLUME")
  docker run --rm --network none -e TERM=xterm -v "$UNPACKED:/inst:ro" -v "$VOLUME:/opt/Xilinx" -v "$(cygpath -m "$HERE/webpack-install.txt"):/cfg.txt:ro" "$IMAGE" bash -c '
    cp /cfg.txt /tmp/c.txt; cd /inst/Xil*; yes Y | ./bin/lin64/batchxsetup --batch /tmp/c.txt 2>&1; exit ${PIPESTATUS[1]}' > "$LOG" ||
    { echo "The installation failed:"; tr '\r' '\n' < "$LOG" | tail -15; exit 1; }
  docker run --rm --network none -v "$VOLUME:/opt/Xilinx" "$IMAGE" bash -c '
    source /opt/Xilinx/14.7/ISE_DS/settings64.sh >/dev/null && for t in xst ngdbuild map par trce bitgen coregen fuse; do command -v $t >/dev/null || { echo "$t is missing"; exit 1; }; done; xst -help | grep -m1 Release'
  MINE=("$UNPACKED")
  echo "ISE is installed in the Docker volume $VOLUME. The builds also need your licence, Xilinx.lic: see README.md" ;;
run)
  shift
  docker network inspect "$NET" >/dev/null 2>&1 || docker network create --internal "$NET" >/dev/null
  lic=()
  [ -f "$DL/Xilinx.lic" ] && lic=(-v "$(cygpath -m "$DL/Xilinx.lic"):/license/Xilinx.lic:ro")
  exec docker run --rm --network "$NET" --mac-address "$MAC" --hostname ise \
    -v "$(cygpath -m "$HERE/.."):/work" -v "$VOLUME:/opt/Xilinx" ${lic[@]+"${lic[@]}"} "$IMAGE" "$@" ;;
*) sed -n '2,6p' "${BASH_SOURCE[0]}"; exit 2 ;;
esac
