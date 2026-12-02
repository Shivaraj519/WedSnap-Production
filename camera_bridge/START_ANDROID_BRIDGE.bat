@echo off
setlocal
cd /d "%~dp0"
title WedSnap Android USB Bridge
if not exist ".venv\Scripts\python.exe" (
  echo Run INSTALL_DSLR_BRIDGE.bat first to install bridge dependencies.
  pause
  exit /b 1
)
.venv\Scripts\python.exe main.py
if errorlevel 1 pause
