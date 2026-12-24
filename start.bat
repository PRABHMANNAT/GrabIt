@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist "dist\index.html" goto setup
set "PYTHONUTF8=1"
".venv\Scripts\python.exe" launch.py
if errorlevel 1 (
 echo Could not start the app. Check the error above.
 if not defined FETCH_UNATTENDED pause
 exit /b 1
)
exit /b 0
:setup
echo Run setup.bat first.
if not defined FETCH_UNATTENDED pause
exit /b 1
