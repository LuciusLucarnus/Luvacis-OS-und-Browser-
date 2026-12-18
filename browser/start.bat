@echo off
setlocal
cd /d "%~dp0"

if not exist "node_modules\electron\dist\electron.exe" (
  echo.
  echo Lucavis Browser ist noch nicht vorbereitet.
  echo Bitte zuerst install.bat ausfuehren.
  echo.
  pause
  exit /b 1
)

rem Electron direkt starten: kein Konsolenfenster, das beim Schliessen den Browser beendet.
start "" "%~dp0node_modules\electron\dist\electron.exe" "%~dp0"
exit /b 0
