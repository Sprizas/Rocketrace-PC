@echo off
cd /d "%~dp0"
if exist "dist\RocketRacePC.exe" (
  start "" "dist\RocketRacePC.exe"
) else if exist "build\Pixels.dll" (
  start "" "build\ahk\AutoHotkey64.exe" "RocketRacePC.ahk"
) else (
  echo Run build.bat first.
  exit /b 1
)
