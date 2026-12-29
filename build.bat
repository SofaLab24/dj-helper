@echo off
rem Makes "Real Quality Checker.exe" in this folder. Only needed after changing the code.
cd /d "%~dp0"
if not exist .venv python -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install -q -r requirements.txt pyinstaller || exit /b 1
.venv\Scripts\pyinstaller --noconfirm --clean --onefile --windowed --log-level WARN ^
  --name "Real Quality Checker" --icon "%~dp0icon.ico" --add-data "%~dp0ui.html;." --distpath . --specpath build ^
  --exclude-module matplotlib --exclude-module PIL --exclude-module tkinter app.py
