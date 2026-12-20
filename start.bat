@echo off
setlocal
cd /d "%~dp0"
title Berlin Rental Price Estimator

echo ==========================================
echo    BERLIN RENTAL PRICE ESTIMATOR
echo ==========================================

where py >nul 2>&1
if errorlevel 1 goto python_error

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python environment...
    py -3.12 -m venv .venv
    if errorlevel 1 goto python_error
)

if not exist ".venv\installed.ok" (
    echo Installing dependencies...
    .venv\Scripts\python.exe -m pip install --upgrade pip
    if errorlevel 1 goto install_error

    .venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 goto install_error

    echo OK > ".venv\installed.ok"
)

echo Starting application...
.venv\Scripts\python.exe launch_windows.py
pause
exit /b

:python_error
echo Please install Python 3.12 from python.org
pause
exit /b 1

:install_error
echo Dependency installation failed.
pause
exit /b 1
