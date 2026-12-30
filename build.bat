@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call install.bat
if errorlevel 1 exit /b 1
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements-build.txt || exit /b 1
"%PY%" -m unittest discover -s tests -v || exit /b 1
"%PY%" -m PyInstaller --clean --noconfirm --onefile --windowed --name RocketRacePC --add-data "rocketpc\assets;rocketpc\assets" --collect-all dxcam --collect-submodules comtypes --exclude-module av main.py || exit /b 1
start "" /wait "dist\RocketRacePC.exe" --self-test
if errorlevel 1 exit /b 1
echo Built and smoke tested dist\RocketRacePC.exe
