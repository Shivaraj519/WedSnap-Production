@echo off
setlocal
cd /d "%~dp0"
title WedSnap DSLR Bridge - Setup

echo ==========================================
echo       WedSnap DSLR Bridge Setup
echo ==========================================
echo.

where py >nul 2>nul
if %errorlevel%==0 (
  set "PY=py -3"
) else (
  where python >nul 2>nul
  if %errorlevel%==0 (
    set "PY=python"
  ) else (
    echo Python 3 is not installed or not on PATH.
    echo Install Python 3.11 or newer from https://www.python.org/downloads/windows/
    echo During installation, enable: Add python.exe to PATH.
    pause
    exit /b 1
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating private Python environment...
  %PY% -m venv .venv
  if errorlevel 1 goto failed
)

echo Installing bridge dependencies...
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo A template configuration file was created: .env
  echo Ask the WedSnap administrator to prepare this package with its device token.
  start "" notepad.exe ".env"
)

if not exist "%PUBLIC%\Pictures\WedSnap-DSLR-Inbox" mkdir "%PUBLIC%\Pictures\WedSnap-DSLR-Inbox"
echo.
echo Setup complete.
echo DSLR photo inbox: %PUBLIC%\Pictures\WedSnap-DSLR-Inbox
echo.
echo Configure Canon EOS Utility to save JPEG files to the inbox above.
echo Then run START_DSLR_BRIDGE.bat.
echo.
pause
exit /b 0

:failed
echo.
echo Setup failed. Check the error above and try again.
pause
exit /b 1
