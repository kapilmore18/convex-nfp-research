# Reproducibility Guide

## 1. Environment & Prerequisites

The codebase targets 64-bit CPython `3.10–3.14` on Windows x86-64 (Python `3.12` or `3.13` recommended; `check_environment.py` checks the interpreter contract). No compiler, Node.js, Docker, or GPU is required.

### Full Windows Setup (GEOS + Clipper2)
```powershell
.\SETUP_WINDOWS.bat
.\START_UI.bat
```
Manual equivalent:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-cache-dir -r requirements-windows.txt
.\.venv\Scripts\python.exe server.py --open
```

### GEOS-Only Setup
```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-cache-dir -r requirements.txt
.\.venv\Scripts\python.exe server.py --open
```
In GEOS-only mode, Clipper2 remains explicitly unavailable (never silently substituted).

---

## 2. Running the Smoke Test Suite

```powershell
$env:PYTHONUTF8 = '1'
.\.venv\Scripts\python.exe smoke_test.py
```

To require Clipper2 (exits with code `2` if `pyclipr` is not installed):
```powershell
.\.venv\Scripts\python.exe smoke_test.py --require-clipper2
```

### Recorded Local Verification (Windows 11)
- **Environment:** `Windows-11-10.0.26300-SP0`, CPython `3.14.5`, Shapely `2.1.2`, GEOS `3.13.1`, NumPy `2.5.3` (`pyclipr` absent)
- **Command:** `python smoke_test.py` (with `PYTHONUTF8=1`)
- **Result:** `Ran 56 tests in 15.039s — OK (skipped=1)` (`test_22_clipper2_against_geos` skipped), exit code `0`.

---

## 3. Local API Demonstration

While `server.py` is running on `http://127.0.0.1:5000`:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:5000/api/health'
$nfpBody = Get-Content -LiteralPath '.\data\example.json' -Raw
$nfpResult = Invoke-RestMethod -Uri 'http://127.0.0.1:5000/api/nfp' -Method Post -ContentType 'application/json' -Body $nfpBody
$nfpResult.stats
```

---

## 4. Running New Benchmarks Safely

> **Important:** `tools/benchmark_backend.py` overwrites `reports/backend-comparison.json` by default. Always pass `--output` pointing to a new path under `local-results/` (gitignored) so archived evidence is preserved.

```powershell
New-Item -ItemType Directory -Force -Path .\local-results | Out-Null
.\.venv\Scripts\python.exe tools\benchmark_backend.py --repeats 3 --union geos --decomposer bayazit --union-mode batch --output .\local-results\benchmark-run-001.json
```
