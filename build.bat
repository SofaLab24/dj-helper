@echo off
rem Makes "DJ Helper.exe" in this folder. Only needed after changing the code.
cd /d "%~dp0"
if not exist .venv python -m venv .venv || exit /b 1
.venv\Scripts\python -m pip install -q -r requirements.txt pyinstaller==6.22.3 || exit /b 1
.venv\Scripts\pyinstaller --noconfirm --clean --onefile --windowed --log-level WARN ^
  --name "DJ Helper" --icon "%~dp0src\icon.ico" --add-data "%~dp0src\window;window" --distpath . --specpath build ^
  --exclude-module matplotlib --exclude-module PIL --exclude-module tkinter src\app.py
