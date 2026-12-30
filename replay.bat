@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (echo Usage: replay.bat recording.mp4 [--reference] & exit /b 2)
if not exist "build\Pixels.dll" (echo Run build.bat first. & exit /b 2)
where ffmpeg >nul || exit /b 2
where ffprobe >nul || exit /b 2
ffprobe -v error -select_streams v:0 -show_entries frame=best_effort_timestamp_time -of default=nw=1:nk=1 "%~f1" >build\pts.txt || exit /b 1
for /f "tokens=1,2 delims=x" %%a in ('ffprobe -v error -select_streams v:0 -show_entries stream^=width,height -of csv^=s^=x:p^=0 "%~f1"') do set /a "w=(536*%%a+%%b/2)/%%b"
ffmpeg -v error -i "%~f1" -vf scale=%w%:536:flags=area -enc_time_base 1:90000 -fps_mode passthrough -pix_fmt bgra -f rawvideo - | "build\ahk\AutoHotkey64.exe" /ErrorStdOut=UTF-8 tools\Replay.ahk %w% build\pts.txt build\replay.csv %2
exit /b %errorlevel%
