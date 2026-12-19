@echo off
cd /d "%~dp0"
echo Optional Windows package build. Requires Python and PyInstaller already installed.
py -3 -m PyInstaller --onedir --name Saarthi --add-data "desk.html;." --add-data "Portfolio.html;." launch.py
if errorlevel 1 (
 echo Build failed. Check your Python installation and PyInstaller.
 pause
 exit /b 1
)
if not exist "dist\Saarthi\data" mkdir "dist\Saarthi\data"
for %%i in (bars reference options events contracts pkscreener fundamentals trades benchmark holdings) do if not exist "dist\Saarthi\data\%%i.csv" echo.>"dist\Saarthi\data\%%i.csv"
if not exist "dist\Saarthi\data\feeds.json" echo []>"dist\Saarthi\data\feeds.json"
echo Use dist\Saarthi\Saarthi.exe with its entire folder. Keep data outside build outputs before rebuilding.
pause
