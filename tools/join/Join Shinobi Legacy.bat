@echo off
setlocal
chcp 65001 >nul
title Join Shinobi Legacy
echo.
echo  SHINOBI LEGACY - join a friend's server
echo.
set "HOSTIP=%~1"
if "%HOSTIP%"=="" set /p "HOSTIP= Host address from your friend (e.g. 192.168.1.20 or 100.x.y.z): "
if "%HOSTIP%"=="" exit /b 1

set "BROWSER="
for %%B in ("%ProgramFiles%\Google\Chrome\Application\chrome.exe" "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" "%LocalAppData%\Google\Chrome\Application\chrome.exe" "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe") do (
  if not defined BROWSER if exist %%B set "BROWSER=%%~B"
)
if not defined BROWSER (
  echo  Chrome or Edge was not found. Install one of them and try again.
  pause
  exit /b 1
)

rem A separate browser profile used only for the game: the host's certificate is
rem self-signed, so certificate errors are ignored in this profile only.
set "GAMEPROFILE=%LocalAppData%\ShinobiLegacyJoin"
set "RULES=MAP shinobi.legacy %HOSTIP%:8443,MAP ninjasage.id %HOSTIP%:8443,MAP ns-assets.ninjasage.id %HOSTIP%:8443,MAP www.ninjasage.id %HOSTIP%:8443"
start "" "%BROWSER%" --user-data-dir="%GAMEPROFILE%" --ignore-certificate-errors --host-resolver-rules="%RULES%" --autoplay-policy=no-user-gesture-required --test-type --no-first-run --no-default-browser-check --window-size=1440,900 --app="https://shinobi.legacy/play"
echo  Opening the game... Create an account on the login screen (Register).
timeout /t 4 >nul
