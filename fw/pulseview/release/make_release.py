"""Make the ready-to-use package for Windows, which needs neither Visual Studio nor Python.

    python make_release.py v1.0.0     -> fw/pulseview/build/SLA5032-2019A-PulseView-v1.0.0.zip

Run ../build.bat first. Test the unpacked and installed package with ../sigrok_test.py <folder>.
"""
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path
H = Path(__file__).resolve().parent
P, R = H.parent, H.parents[2]
name = f"SLA5032-2019A-PulseView-{sys.argv[1]}"
sigrok = Path("C:/Program Files/sigrok")


def version(exe, word):
    out = subprocess.run([str(sigrok / exe), "--version"], capture_output=True, text=True).stdout
    return next((l.strip(" -") for l in out.splitlines() if word in l), "")


versions = "Tested with\n-----------\n" + "\n".join((version("PulseView/pulseview.exe", "PulseView "), version("sigrok-cli/sigrok-cli.exe", "sigrok-cli "), version("sigrok-cli/sigrok-cli.exe", "libsigrok ")))
text = {n: f.read_text(encoding="utf-8").replace("@VERSIONS@", versions).replace("\n", "\r\n").encode() for n, f in {
    "README.txt": H / "README.txt", "Install.cmd": H / "Install.cmd", "LICENSE.txt": R / "LICENSE",
    "install.ps1": P / "install.ps1", "PulseView-SLA5032.cmd": P / "PulseView-SLA5032.cmd"}.items()}
files = dict(text, **{"libusbK.dll": (P / "build/libusbK.dll").read_bytes(),
                      "firmware/sysclk-sla5032.bit": (R / "fw/sla/build/firmware/sysclk-sla5032.bit").read_bytes()})
out = P / f"build/{name}.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n, data in sorted(files.items()):
        z.writestr(zipfile.ZipInfo(f"{name}/{n}", (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
print(out, out.stat().st_size, "bytes, SHA-256", hashlib.sha256(out.read_bytes()).hexdigest())
