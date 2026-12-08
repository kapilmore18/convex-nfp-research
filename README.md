# Efficient No-Fit Polygon Generation Using Convex Decomposition

**Undergraduate Research Project · IIT Kanpur · August–November 2026**  
**Author:** Kapil More (`mkapil23@iitk.ac.in`)  
**Supervisor:** Prof. Akash Anand · **Implementation:** V1 Enhanced 1.2

A Python computational-geometry research prototype that determines where one polygonal part can be placed relative to another without overlap. Its No-Fit Polygon (NFP) represents the translations at which the parts intersect. It decomposes simple concave polygons into checked convex pieces, computes their pairwise Minkowski sums via linear angular edge merging, and combines the results while preserving valid output holes.

The project provides three convex decomposition choices, **GEOS** (via Shapely) and optional **Clipper2** (via `pyclipr`) union engines, and a local browser interface for inspecting shapes, convex partitions, NFP regions, and execution timings.

This is a geometric building block for irregular nesting and collision checking; it does not optimize a complete sheet layout.

| Research focus | Evidence |
|---|---|
| Algorithm design | Three convex decomposition methods and linear convex Minkowski sums |
| Geometric verification | Integer-grid partition certificates and independent reference checks |
| Evaluation | 320 completed GEOS comparisons across 19 synthetic/custom shape pairs |
| Regression tests | 55 passed; one optional Clipper2 test skipped |

![Archived H1 gear-pair demonstration using HM-style decomposition and GEOS](reports/UI_preview.png)

*Actual archived application output. The displayed request time is a single observation, not a benchmark median.*

[Research Report (PDF)](docs/reports/NFP_Final_Illustrated_Report.pdf) ·
[Architecture](docs/ARCHITECTURE.md) ·
[Reproducibility](docs/REPRODUCIBILITY.md) ·
[Benchmark Provenance](docs/BENCHMARK_PROVENANCE.md) ·
[Asset Provenance](docs/ASSET_PROVENANCE.md)

---

## Pipeline Overview

```mermaid
flowchart LR
  A[Input A and B] --> V[Validate and quantize]
  V --> D[Selected convex decomposition]
  D --> C[Check partition boundaries and area]
  C --> M[Convex pair Minkowski sums]
  M --> F[Optional duplicate and containment filters]
  F --> U[Selected union engine and grouping]
  U --> O[NFP shells and holes in translation space]
```

## Run Locally on Windows

Install a compatible 64-bit Windows CPython (3.10–3.14; 3.12 or 3.13 recommended) and Git. Start from a fresh folder:

```powershell
git clone https://github.com/kapilmore18/convex-nfp-research.git
cd convex-nfp-research
.\SETUP_WINDOWS.bat
.\START_UI.bat
```

The application opens at `http://127.0.0.1:5000`. Select the parts and settings, then click **compute NFP**. Keep the terminal open; press `Ctrl+C` to stop. See [WINDOWS_START_HERE.md](WINDOWS_START_HERE.md) and [Reproducibility](docs/REPRODUCIBILITY.md) for the GEOS-only setup, API usage, and port troubleshooting.

### Quick demonstration

1. Select **H1 gear12 × gear8**, **bayazit-style**, **geos**, **batch**, and **0°** rotation.
2. Keep final-result reuse off and click **compute NFP**.
3. Inspect the convex pieces, resulting NFP, hole count, and timing diagnostics. Editing a shape does not automatically run a calculation.

### Run the regression tests

After setup, run:

```powershell
.\.venv\Scripts\python.exe smoke_test.py
```

To require the real Clipper2 engine as well, append `--require-clipper2`. The strict check fails when that engine is unavailable; a skipped test does not validate it. For a GEOS-only installation, follow [Reproducibility](docs/REPRODUCIBILITY.md).

## What Is Implemented

- **Convex Decomposition:** Ear-clipping triangulation, Hertel–Mehlhorn-style greedy merging, and Bayazit-style prioritized reflex splitting (with checked triangulation fallback).
- **Integer-Grid Partition Certificate:** Validates positive area, counterclockwise orientation, total area equality, and exact cancellation of oriented internal boundaries (including subdivided collinear edges).
- **Linear Convex Minkowski Sums:** Angular edge merging in $O(p + q)$ per convex pair, with exact axis-aligned rectangle shortcuts and translated-component template reuse.
- **Union Engines & Hole Preservation:** Batch, spatial-tree (groups of up to 8), and sequential union strategies via GEOS or optional Clipper2, separating outer shells and preserved holes.
- **Interactive Local UI:** Shape generators, vertex dragging/editing, quarter-turn rotations (`0°`, `90°`, `180°`, `270°`), and JSON/PNG export.

![Archived hole-preservation regression example (C-shaped cavity, area 576)](reports/UI_hole_example.png)

## Recorded Results (Archived Benchmark)

The archived Linux x86-64 experiment (27 September 2026 UTC, Python 3.13.5, Shapely 2.1.2, GEOS 3.13.1) evaluates **342 attempted configurations** across 19 synthetic/custom shape pairs: **320 completed** with zero measured symmetric-difference area and boundary Hausdorff differences relative to the preserved previous backend, and **22 sequential configurations** reached the configured 256-sum limit.

With fixed **Bayazit-style + GEOS batch** settings (scale `10,000`, `0°` rotation, final-result caching off, 9 observations per median):

| Shape Pair | Pair Sums | Cold (ms) | Prepared (ms) |
|---|---:|---:|---:|
| `I1` convex × convex | 1 | 0.223 | 0.076 |
| `I2` concave × convex | 3 | 0.539 | 0.185 |
| `I3` concave × concave | 9 | 0.960 | 0.400 |
| `I4` hi-reflex × convex | 7 | 1.168 | 0.360 |
| `I5` hi-reflex × hi-reflex | 50 | 3.974 | 1.708 |
| `H1` gear12 × gear8 | 117 | 8.275 | 3.591 |
| `H2` comb8 × comb5 | 70 | 4.289 | 2.295 |
| `H3` zigzag10 × gear10 | 132 | 8.423 | 4.034 |
| `H4` gear16 × comb6 | 136 | 11.307 | 4.474 |

*Note: These are archived observations, not latency guarantees. Prepared timings still compute fresh pair sums and unions (they reuse checked/prepared parts, not a cached final NFP). See [Benchmark Provenance](docs/BENCHMARK_PROVENANCE.md) for raw data extraction and full details.*

## Validation Status

- **Archived Verification (`reports/TEST_REPORT.md`):** 55 passed, 1 Clipper2 test skipped, plus 14 browser-bridge interaction checks.
- **Local GEOS Smoke Run (Windows 11, Python 3.14.5, Shapely 2.1.2, GEOS 3.13.1):** `python smoke_test.py` discovered 56 tests — **55 passed, 1 skipped** (`test_22_clipper2_against_geos`, Clipper2 wheel not installed), exit code `0`.

For new measurements, use a new `--output` filename with `tools/benchmark_backend.py`; its default output path overwrites the archived benchmark. See [Benchmark Provenance](docs/BENCHMARK_PROVENANCE.md) for the full procedure.

## Scope & Limitations

- **Supported Inputs:** Simple, hole-free polygons with `3–128` vertices, quarter-turn rotations (`0°/90°/180°/270°`), and grid scales `10²–10⁶`.
- **Precision:** Integer predicates and partition certificates apply to the selected grid. Input rounding and Boolean intersections have separate numerical limitations.
- **Safeguards:** Caps of `4,096` component pairs, `60,000` potential sweep edges, `256` retained sums for sequential union, and a cooperative 6-second compute budget.
- **Out of Scope:** Arbitrary-angle rotations, input holes, curved CAD/DXF/SVG geometry, kerf/clearance rules, whole-sheet nesting optimization, and industrial certification.

## Repository Structure

| Path | Purpose |
|---|---|
| `geometry.py`, `nfp.py`, `backends.py` | Core validation, convex decomposition, Minkowski edge merging, reuse, and union engines |
| `server.py`, `run_all.py`, `static/` | Local HTTP server and interactive browser UI |
| `data/` | Standard presets (`presets.json`), example API payload (`example.json`), hole regression (`hole_regression.json`) |
| `tests/`, `smoke_test.py` | Geometry, acceleration, and server test suites |
| `tools/` | Benchmark CLI (`benchmark_backend.py`) and optional browser checks |
| `reference_previous/`, `reference_v1/` | Preserved baseline snapshots and hash contracts |
| `reports/` | Archived experiment JSON/CSV/logs, test logs, and UI screenshots |
| `docs/` | Detailed architecture, reproducibility, provenance, and the illustrated PDF report |

## Attribution & License

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [docs/SOURCES.md](docs/SOURCES.md) for third-party geometry libraries (Shapely/GEOS, NumPy, optional pyclipr/Clipper2) and development disclosures. No separate open-source license file is currently attached to this repository.
