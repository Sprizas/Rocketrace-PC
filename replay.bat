@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
  echo Drag one Rocket Race recording onto replay.bat to see an annotated replay.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" call install.bat
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m rocketpc.replay "%~f1" --preview
if errorlevel 1 pause
