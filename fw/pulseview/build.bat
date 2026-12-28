@echo off
rem Builds libusbK.dll with Visual Studio Build Tools
cd /d "%~dp0"
set "VS="
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath`) do set "VS=%%i"
set "PATH=%PATH%;%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist build mkdir build
cl /nologo /O1 /W3 /GS- /Fobuild\ libusbK_shim.c /link /DLL /NODEFAULTLIB /ENTRY:DllMain /OUT:build\libusbK.dll kernel32.lib
