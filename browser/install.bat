@echo off
setlocal
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  echo.
  echo Node.js wurde nicht gefunden.
  echo Bitte von https://nodejs.org die LTS-Version installieren und dieses Fenster neu starten.
  echo.
  pause
  exit /b 1
)

echo.
echo Lucavis Browser wird vorbereitet - Electron wird heruntergeladen ^(ca. 90 MB^).
echo.
call npm install
if errorlevel 1 (
  echo.
  echo Die Installation ist fehlgeschlagen. Bitte die Meldung oben pruefen.
  pause
  exit /b 1
)

echo.
echo Fertig. Starte den Browser mit start.bat
echo.
pause
