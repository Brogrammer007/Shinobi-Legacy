@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
title Shinobi Legacy - Setup
echo.
echo  Shinobi Legacy - Windows setup
echo  ===============================
echo.
echo  This downloads portable PHP, MariaDB and Node.js (~160 MB),
echo  prepares the database and gets the game ready to play.
echo.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0runtime\setup-windows.ps1" %*
set "ERR=%ERRORLEVEL%"
echo.
if not "%ERR%"=="0" (
  echo  Setup failed. Check runtime\logs\setup.log
) else (
  echo  Setup complete.
)
echo.
pause
exit /b %ERR%
