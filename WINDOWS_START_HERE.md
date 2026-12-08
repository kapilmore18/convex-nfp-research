# Windows: start here — backend 1.2

## Upgrade the existing app without reinstalling packages

Before closing the old UI, export any unsaved custom shapes as JSON. Stop its
server with Ctrl+C. Extract the new ZIP completely. It deliberately keeps the
inner folder name `NFP_V1_Improved` so the source files can be copied over the
existing installation. Accept replacement of the application files and **keep
that existing folder's `.venv` directory**. No new runtime dependencies were added.

In PowerShell opened inside the existing project folder, run:

```powershell
.\START_UI.bat
```

The existing completed setup is reused. Do not copy or move the virtual environment
to a differently located folder; Python environments are not portable installations.
To keep the previous app separately, extract into another parent directory and
follow fresh setup below.

For a deliberately GEOS-only existing environment, start without the full-setup
launcher check:

```powershell
.\.venv\Scripts\python.exe server.py --open
```

Both starts serve the same UI. Missing Clipper2 stays visibly disabled. A hard
browser refresh (Ctrl+F5) is useful after replacing the code. Existing presets,
shape editors and algorithm menus remain in their original places. New diagnostics
are under **backend execution details**; version comparison is inside the existing
comparison panel. Neither runs automatically.

## Fresh installation

Extract `NFP_V1_Enhanced_Backend_Windows.zip` completely. Open the resulting
`NFP_V1_Improved` folder; it must contain `START_UI.bat` and `server.py`.
Do not run these files from inside File Explorer's ZIP preview.

Double-click **START_UI.bat**. On its first run it creates `.venv` and installs
prebuilt dependencies. On later runs it goes directly to the local UI.
No administrator rights or terminal environment activation are needed.

Or, right-click the extracted folder → Open in Terminal, and paste into PowerShell:

```powershell
.\SETUP_WINDOWS.bat
.\START_UI.bat
```

The browser opens at `http://127.0.0.1:5000`. Keep the terminal open. Click
**compute NFP** after choosing/editing shapes and algorithms. Stop with Ctrl+C.

## Python is missing

Check normal Windows Python (not the MSYS2 terminal):

```powershell
py -3 --version
```

This launcher targets ordinary 64-bit CPython 3.10–3.14 on Windows x86-64.
A Python 3.12 or 3.13 64-bit installation is suitable. Install it from the official
Python Windows downloads page when absent, then re-open the terminal. Do not
install a compiler, WSL or MSYS2 for this ZIP.

A manual setup using an existing Python 3.12 installation is:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-cache-dir -r requirements-windows.txt
.\.venv\Scripts\python.exe server.py --open
```

The binary-only switch is important: a missing wheel produces an error rather
than compiling native code on your laptop. First-time installation needs Internet;
normal calculation does not use Internet.

## Port 5000 is already being used

Close the previous NFP terminal, or choose a different local port:

```powershell
.\START_UI.bat --port 5001
```

Then use `http://127.0.0.1:5001`.

## Clipper2 wheel cannot be installed

Do not install compiler tools as a workaround for a presentation run. Check that
you are using ordinary 64-bit Windows Python, not a 32-bit, ARM-native, free-threaded
or MSYS2/MinGW build without a matching wheel.

To deliberately run **GEOS only**, using an existing Windows Python:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-cache-dir -r requirements.txt
.\.venv\Scripts\python.exe server.py --open
```

For future GEOS-only sessions use the last command, rather than START_UI.bat,
which checks for completion of the full two-engine setup. Clipper2 is disabled in
the UI when unavailable; GEOS still offers batch, tree and sequential strategies.
This is deliberately partial engine availability, not a Clipper2 substitute.

## Optional tests

Full two-engine check:

```powershell
.\RUN_TESTS.bat
```

GEOS-only check, where a skipped Clipper2 test is expected and reported:

```powershell
.\.venv\Scripts\python.exe smoke_test.py
```

## Optional backend comparison

The existing comparison section now includes **compare previous / enhanced backend**.
It runs three samples per version with your selected settings and result caching
OFF. Uncheck prepared-shape reuse to measure cold work. Leave it checked to measure
fresh NFP calculations with prepared geometry. It is not run at startup.

For the nine supplied shapes from PowerShell:

```powershell
.\.venv\Scripts\python.exe tools\benchmark_backend.py --repeats 3
```

The default local benchmark writes `reports/backend-comparison.json`. Rename or
copy the supplied evidence first to retain both datasets. No long benchmark or
configuration tuner is needed just to present the UI.

## Remove the app

Close its terminal, then delete this extracted project folder when no longer
needed. Its Python packages are inside this folder's `.venv`; the app does not
modify Windows services, register scheduled jobs, or install a global toolchain.
