@echo off
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>nul
  if not errorlevel 1 exit /b 0
  echo Existing .venv is not usable. Rename or delete only the .venv folder, then retry.
  exit /b 1
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>nul
if not errorlevel 1 (
  py -3 -m venv "%~dp0.venv"
  if errorlevel 1 exit /b 1
  exit /b 0
)
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>nul
if errorlevel 1 exit /b 1
python -m venv "%~dp0.venv"
exit /b %errorlevel%
