@echo off
rem PulseView with direct control of the SLA5032. Uses our own bitstream, never the original one.
rem In the release package everything lies beside this file, in the repository it does not.
set "SIGROK_FIRMWARE_DIR=%~dp0firmware"
set "PV=%~dp0sigrok\PulseView"
if not exist "%~dp0libusbK.dll" set "SIGROK_FIRMWARE_DIR=%~dp0..\sla\build\firmware"
if not exist "%~dp0libusbK.dll" set "PV=%~dp0..\..\pulseview\PulseView"
if not exist "%SIGROK_FIRMWARE_DIR%\sysclk-sla5032.bit" (echo Our bitstream is missing: %SIGROK_FIRMWARE_DIR% & pause & exit /b 1)
if not exist "%PV%\libusbK.dll" (echo Run the installation first & pause & exit /b 1)
start "" "%PV%\pulseview.exe" -d sysclk-sla5032 %*
