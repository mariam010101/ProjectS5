@echo off
setlocal
cd /d "%~dp0"
title Berlin Rental Market Update

if not exist ".venv\installed.ok" (
    echo Please run start.bat first.
    pause
    exit /b 1
)

.venv\Scripts\python.exe automation\run_weekly.py

if errorlevel 1 (
    echo UPDATE FAILED. Check the logs folder.
    pause
    exit /b 1
)

echo UPDATE COMPLETED SUCCESSFULLY
pause
