@echo off
setlocal
pushd "%~dp0" || exit /b 1
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-FreeHand.ps1" %*
if errorlevel 1 (
    pause
    popd
    exit /b 1
)
popd
