@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (
  echo Setup failed. See the message above.
  if not defined FETCH_UNATTENDED pause
  exit /b 1
)
echo Ready. Run start.bat to open the app.
if not defined FETCH_UNATTENDED pause
