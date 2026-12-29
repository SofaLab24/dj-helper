@echo off
rem Double-click to open, or drop a folder on this file to scan it.
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo First run: installing...
  python -m venv .venv && .venv\Scripts\python -m pip install -q -r requirements.txt || (pause & exit /b 1)
)
start "" .venv\Scripts\pythonw.exe realquality.py %1
