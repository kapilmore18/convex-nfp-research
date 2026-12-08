@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "NUMEXPR_NUM_THREADS=1"
if exist ".venv\nfp_setup_complete.txt" goto launch
call SETUP_WINDOWS.bat
if errorlevel 1 exit /b 1
:launch
if not exist ".venv\Scripts\python.exe" (
  echo The local Python environment is missing. Run SETUP_WINDOWS.bat again.
  pause
  exit /b 1
)
echo Keep this window open while presenting. Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" server.py --open %*
if errorlevel 1 pause
