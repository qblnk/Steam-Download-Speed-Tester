@echo off
setlocal
cd /d "%~dp0"

echo [1/2] Installing PyInstaller...
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto :error

echo [2/2] Building SteamDownloadSpeedTester.exe...
python -m PyInstaller --noconfirm --clean --windowed --onefile ^
  --name SteamDownloadSpeedTester ^
  --icon "assets\icon.ico" ^
  --collect-all customtkinter ^
  --add-data "servers.json;." ^
  --add-data "assets\icon.ico;assets" ^
  main.py
if errorlevel 1 goto :error

echo.
echo Build complete: dist\SteamDownloadSpeedTester.exe
pause
exit /b 0

:error
echo.
echo Build failed.
pause
exit /b 1
