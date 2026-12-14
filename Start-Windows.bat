@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
call "%~dp0Prepare-Python.bat"
if errorlevel 1 goto offline
"%~dp0.venv\Scripts\python.exe" -c "import yt_dlp, yt_dlp_ejs" >nul 2>nul
if errorlevel 1 (
  echo Installing YouTube components...
  "%~dp0.venv\Scripts\python.exe" -m pip install -U "yt-dlp[default]"
  if errorlevel 1 echo Install failed. Run Update-YouTube.bat to repair.
)
"%~dp0.venv\Scripts\python.exe" server.py --check-youtube
if errorlevel 1 echo YouTube is not ready. Run Update-YouTube.bat. Local media still works.
"%~dp0.venv\Scripts\python.exe" server.py --open %*
echo Server stopped. If port 8765 is busy, close the previous ASCII Studio terminal.
pause
exit /b
:offline
echo Python 3.11+ is required for YouTube. Download: https://www.python.org/downloads/windows/
echo Local GIF and files work in offline mode.
start "" "%~dp0www\index.html"
pause
