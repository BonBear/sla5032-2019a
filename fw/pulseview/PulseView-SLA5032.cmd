@echo off
rem PulseView with direct control of the SLA5032. Uses our own bitstream, never the original one.
set "SIGROK_FIRMWARE_DIR=%~dp0..\sla\build\firmware"
if not exist "%SIGROK_FIRMWARE_DIR%\sysclk-sla5032.bit" (echo Our bitstream is missing: %SIGROK_FIRMWARE_DIR% & pause & exit /b 1)
if not exist "%~dp0..\..\pulseview\PulseView\libusbK.dll" (echo Run install.ps1 first & pause & exit /b 1)
start "" "%~dp0..\..\pulseview\PulseView\pulseview.exe" -d sysclk-sla5032 %*
