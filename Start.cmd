@echo off
setlocal
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_NO_CACHE_DIR=1"
if exist ".venv\Scripts\python.exe" goto run
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto python_path
py -3 -m venv .venv
if errorlevel 1 goto fail
goto run
:python_path
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
:run
".venv\Scripts\python.exe" -c "from lz4 import block" >nul 2>&1
if not errorlevel 1 goto gui
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
:gui
".venv\Scripts\python.exe" -m emotesync gui
if errorlevel 1 goto fail
exit /b 0
:fail
echo HD2-EmoteSync requires Python 3.10+ with tkinter, venv and pip.
echo Check the README for manual setup. Install into a writable project folder.
pause
exit /b 1
