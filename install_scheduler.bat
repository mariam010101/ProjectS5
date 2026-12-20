@echo off
cd /d "%~dp0"

powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0automation\install_scheduler.ps1"

if errorlevel 1 (
    echo Scheduler installation failed.
    pause
    exit /b 1
)

echo Weekly schedule installed.
pause
