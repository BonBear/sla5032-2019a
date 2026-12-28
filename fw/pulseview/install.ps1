# Makes a copy of the installed sigrok (sigrok-cli and PulseView) with our small libusbK.dll beside the programs.
# The installed sigrok, the USB driver and the system are not changed. Remove the copy to undo.
# In the release package the DLL is ready made and the copy is put in "sigrok" beside this file.
# In the repository the DLL is built first and the copy is put in "pulseview" in the repository's top folder.
$ErrorActionPreference = 'Stop'
$dll = "$PSScriptRoot\libusbK.dll"
$to = "$PSScriptRoot\sigrok"
if (-not (Test-Path $dll)) {
    & "$PSScriptRoot\build.bat"
    if ($LASTEXITCODE) { throw 'the DLL was not built' }
    $dll = "$PSScriptRoot\build\libusbK.dll"
    $to = (Resolve-Path "$PSScriptRoot\..\..").Path + '\pulseview'
}
$from = "$env:ProgramFiles\sigrok"
if (-not (Test-Path "$from\PulseView\pulseview.exe")) { throw "PulseView (64-bit) was not found in $from. Install it from https://sigrok.org/wiki/Downloads" }
foreach ($x in 'sigrok-cli', 'PulseView') {
    if (-not (Test-Path "$from\$x")) { "$x is not installed, skipped"; continue }
    New-Item -ItemType Directory -Force "$to\$x" | Out-Null
    Copy-Item "$from\$x\*" "$to\$x" -Recurse -Force
    Copy-Item $dll "$to\$x" -Force
}
"Ready. Start with $PSScriptRoot\PulseView-SLA5032.cmd"
