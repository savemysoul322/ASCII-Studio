@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
call "%~dp0Prepare-Python.bat"
if errorlevel 1 goto missing
"%~dp0.venv\Scripts\python.exe" -m pip install --upgrade "yt-dlp[default]"
if errorlevel 1 goto failed
"%~dp0.venv\Scripts\python.exe" -c "import server,sys; sys.exit(0 if server.supported_runtime() else 1)"
if not errorlevel 1 goto check
echo If you already downloaded deno.exe, put it next to server.py and rerun this script.
where winget >nul 2>nul
if errorlevel 1 goto manual
choice /C YN /M "Install Deno (official WinGet package) for YouTube"
if errorlevel 2 goto manual
winget install --id DenoLand.Deno --exact
if errorlevel 1 goto manual
goto check
:manual
echo Install Deno 2.3+ from https://deno.com or Node.js 22+ from https://nodejs.org/
:check
"%~dp0.venv\Scripts\python.exe" server.py --check-youtube
if errorlevel 1 (
  echo Not ready. If Deno was just installed, close this window and reopen Update-YouTube.bat.
) else (
  echo Components ready. Close this window and run Start-Windows.bat.
)
pause
exit /b
:missing
echo Install Python 3.11+ from https://www.python.org/downloads/windows/ and run this again.
pause
exit /b 1
:failed
echo Package update failed. Read the pip error above, check internet and retry.
pause
exit /b 1
