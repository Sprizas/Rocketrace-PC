@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12-64 -m venv .venv || goto failed
)
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto failed
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto failed
".venv\Scripts\python.exe" main.py --self-test || goto failed
echo Rocket Race is ready. Open launch.bat.
exit /b 0
:failed
echo Setup failed. Install 64-bit Python 3.12 with the Python launcher and try again.
if not defined CI pause
exit /b 1
