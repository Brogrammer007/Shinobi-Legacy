@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
title Shinobi Legacy - Online server
echo.
echo  Starting Shinobi Legacy in online mode (friends can join)...
echo.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0runtime\launch-windows.ps1" -Online %*
set "ERR=%ERRORLEVEL%"
echo.
if not "%ERR%"=="0" (
  echo  Could not start. Check runtime\logs\ and run setup.bat if this is your first time.
  echo.
  pause
)
exit /b %ERR%
