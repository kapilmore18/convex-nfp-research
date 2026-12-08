@echo off
setlocal
cd /d "%~dp0"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PYTHONUTF8=1"
echo.
echo NFP V1 Enhanced 1.2 - local Python setup
 echo No administrator rights, compiler, Ubuntu, MSYS2 or GPU are needed.
echo Only prebuilt Python wheels will be installed into this folder's .venv.
echo.
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if not errorlevel 1 goto use_py
where python >nul 2>nul
if not errorlevel 1 goto use_python
echo Python was not found. Install 64-bit Python 3.12 or 3.13 from python.org,
echo then run this file again. Do not install Visual Studio or MSYS2 for this package.
goto fail
:use_py
py -3 check_environment.py
if errorlevel 1 goto fail
py -3 -m venv .venv
if errorlevel 1 goto fail
goto install
:use_python
python check_environment.py
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" check_environment.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --only-binary=:all: --no-cache-dir -r requirements-windows.txt
if errorlevel 1 goto wheel_fail
".venv\Scripts\python.exe" -c "from nfp import features; f=features(); print(f); assert f['engines']['geos'] and f['engines']['clipper2'], 'A geometry dependency did not load'"
if errorlevel 1 goto fail
echo ready>".venv\nfp_setup_complete.txt"
echo.
echo Setup complete. Double-click START_UI.bat to open the local interface.
echo Optional geometry tests: RUN_TESTS.bat
exit /b 0
:wheel_fail
echo.
echo A prebuilt package could not be installed. No source compilation was attempted.
echo Check your Internet connection and that Python is supported 64-bit CPython.
echo See WINDOWS_START_HERE.md for the GEOS-only command if Clipper2 is unavailable.
goto fail
:fail
echo.
echo Setup did not complete. Read the error above; do not install a compiler as a workaround.
pause
exit /b 1
