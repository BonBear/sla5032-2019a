# Makes a copy of the installed sigrok (sigrok-cli and PulseView) in the repository, with our small libusbK.dll beside the programs.
# The installed sigrok, the USB driver and the system are not changed. Remove the folder "pulseview" to undo.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
& "$PSScriptRoot\build.bat"
if (-not (Test-Path "$PSScriptRoot\build\libusbK.dll")) { throw 'the DLL was not built' }
foreach ($x in 'sigrok-cli', 'PulseView') {
    New-Item -ItemType Directory -Force "$repo\pulseview\$x" | Out-Null
    Copy-Item "$env:ProgramFiles\sigrok\$x\*" "$repo\pulseview\$x" -Recurse -Force
    Copy-Item "$PSScriptRoot\build\libusbK.dll" "$repo\pulseview\$x" -Force
}
"Ready. Start with $PSScriptRoot\PulseView-SLA5032.cmd"
