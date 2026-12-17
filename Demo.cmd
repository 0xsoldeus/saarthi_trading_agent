@echo off
cd /d "%~dp0"
py -3 bot.py --demo
if errorlevel 1 (
 pause
 exit /b 1
)
start "" "demo\index.html"
