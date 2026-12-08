@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
if not exist ".venv\Scripts\python.exe" (
  echo Run SETUP_WINDOWS.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" smoke_test.py --require-clipper2
set "RESULT=%ERRORLEVEL%"
echo.
if "%RESULT%"=="0" (echo Tests passed.) else (echo Tests did not all pass. Keep the error text.)
pause
exit /b %RESULT%
