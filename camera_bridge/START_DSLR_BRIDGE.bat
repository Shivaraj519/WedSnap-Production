@echo off
setlocal
cd /d "%~dp0"
title WedSnap DSLR Bridge
if not exist ".venv\Scripts\python.exe" (
  echo Run INSTALL_DSLR_BRIDGE.bat first.
  pause
  exit /b 1
)
if not exist ".env" (
  echo Missing camera_bridge\.env. Run INSTALL_DSLR_BRIDGE.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe dslr_main.py
if errorlevel 1 (
  echo.
  echo The DSLR bridge stopped with an error. See logs\dslr_bridge.log.
  pause
)
