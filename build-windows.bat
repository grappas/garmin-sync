@echo off
rem Build build\windows\GarminSync.exe (needs Python 3.10+ on PATH)
setlocal
cd /d "%~dp0"
set B=build\windows
set PYTHONDONTWRITEBYTECODE=1
python -m venv %B%\venv || exit /b 1
%B%\venv\Scripts\python -m pip install --quiet --upgrade pyinstaller || exit /b 1
%B%\venv\Scripts\python -m PyInstaller --noconfirm --onefile --windowed --name GarminSync ^
  --distpath %B% --workpath %B%\work --specpath %B% garmin_sync.py || exit /b 1
rem everything stays in build\ (gitignored); nothing may be left next to the sources
if exist __pycache__ rmdir /s /q __pycache__
echo OK: %CD%\%B%\GarminSync.exe
