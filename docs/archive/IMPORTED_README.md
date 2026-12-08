# NFP — V1 presentation, enhanced backend 1.2

The same local shape editor and NFP presentation, with a faster implementation
behind the existing controls. The V1 canvas, colours, typography, presets,
independent shape generators, drawing/editing, rotation and algorithm menus are
retained. The original style block and all existing algorithm menu values/labels
are checked against the previous delivery.

**This is an upgrade of `NFP_V1_Improved`, not the separate `nfp_accel` C++ project.**

## Upgrade your existing Windows installation — no new packages

Close the old server with Ctrl+C. Extract
`NFP_V1_Enhanced_Backend_Windows.zip`. The archive deliberately retains the root
folder name **`NFP_V1_Improved`**. Copy its contents over the existing folder and
accept replacement of the application files. **Keep the existing `.venv` folder**;
the ZIP contains no virtual environment and the dependency files are unchanged.

Open PowerShell in that existing project folder and run:

```powershell
.\START_UI.bat
```

For a previous intentionally GEOS-only installation, keep its environment and run:

```powershell
.\.venv\Scripts\python.exe server.py --open
```

Do not move a virtual environment between folders. To keep the old application
untouched, extract the upgrade into a separate parent folder and use fresh setup.
Export any unsaved custom shapes as JSON before upgrading.

## Fresh Windows setup

With ordinary 64-bit Windows CPython 3.10–3.14 installed, extract the ZIP completely
and double-click **START_UI.bat** inside `NFP_V1_Improved`. First launch creates a
project-local `.venv`; subsequent launches do not reinstall completed setup.

Or run these commands separately in PowerShell inside that folder:

```powershell
.\SETUP_WINDOWS.bat
.\START_UI.bat
```

The browser opens at `http://127.0.0.1:5000`. Keep the terminal open and press
Ctrl+C there to stop. No administrator terminal, execution-policy changes,
activation command, compiler, MSYS2, Ubuntu, WSL, Docker, Node or GPU is needed.

The package requirements are unchanged: Shapely 2.1.2, its NumPy dependency,
and optional/full-setup pyclipr 0.1.8. Setup accepts prebuilt wheels only and never
starts a source compilation. Normal calculation is local; Internet is needed only
for initial dependency installation. The Windows scripts have not been executed
in this Linux verification environment.

See [WINDOWS_START_HERE.md](WINDOWS_START_HERE.md) for port, Python and GEOS-only help.

## Same presentation, two small additions

Choose shapes and algorithms exactly as before, then click **compute NFP**.
Nothing computes automatically when a shape or option changes.

- Inside the existing advanced controls, **backend execution details** explains
  which exact checks, template reuse, fast paths and caches served this request.
- Inside the existing comparison section, **compare previous / enhanced backend**
  runs the archived 1.1 backend and enhanced 1.2 backend with your selected settings.
  It reports three alternating samples per version as medians, with final-result
  caches OFF. The preparation checkbox determines cold versus prepared mode.

Both additions are collapsible. They do not change the canvas or select a different
algorithm. A slower measurement or geometry disagreement is displayed honestly.
Comparison runs only on its own button, not during normal computation or startup.

A presentation sequence: choose H1 gear12 x gear8, choose bayazit-style + GEOS,
compute, inspect backend execution details, and then run the previous/enhanced
comparison. Uncheck prepared-shape reuse to demonstrate cold calculations.
Modify a shape and compute again. Use the hole example to show preserved holes.

## Existing controls retained

| Area | Controls |
|---|---|
| Presets | All nine original pairs plus the hole-preservation example. |
| Individual shapes | Rectangle, triangle, regular polygon, L-bracket, U-channel, star, gear, slotted comb, zigzag. Dimensions/detail/depth for A or B. |
| Editing | Draw A/B, undo/cancel/finish, drag vertices, edit JSON coordinates. |
| Decomposition | Bayazit-style reflex splitting, HM-style merging, triangulation. Custom implementations, not CGAL wrappers or optimality claims. |
| Union | GEOS and optional Clipper2; batch, spatial tree, sequential. Missing engine visibly disabled. |
| Numerical settings | The same five grid scales, quarter-turn rotation of B and optional drawing snap. |
| Optimizations | Prepared-shape reuse, optional result cache, deduplication, bounded containment pruning. |
| Presentation/export | Piece and NFP overlays, pair-sum preview, translation probe, PNG/JSON export and JSON import, browser save/restore. |
| Timings | Validation, preparation, convex kernels, filtering, union, output, request and browser round trip. Cache hits remain labelled. |

## Actual backend improvements

The mathematical pipeline is unchanged:

```
validated grid polygons -> convex pieces -> pairwise convex Minkowski sums
-> selected Boolean union -> NFP regions with explicit shells and holes
```

1. **Reflex search:** higher-priority cuts are searched first under the old scoring
   rules; duplicate symmetric candidates are removed and a heap avoids sorting
   every candidate. Visibility checks and selected decomposition rules are retained.
2. **Partition checking:** exact integer oriented-boundary cancellation, convexity
   and area checks replace a separate GEOS validation union. This is a different
   correctness check, not removal of decomposition validation. Independent tests
   still use GEOS to check coverage. The winding-number argument and assumptions
   are documented in `docs/BACKEND_DESIGN.md`.
3. **Convex kernels:** streamlined linear edge merge, an exact rectangle-pair
   shortcut, and request-local reuse for translated-congruent component pairs.
   Every required pair region is still emitted and used.
4. **Union overhead:** bulk Shapely polygon construction, array dispatch at each
   selected tree-union level, and vectorized output extraction reduce Python
   overhead. Sequential union stays sequential; Clipper2 is not replaced by GEOS.
5. **Repeat requests:** the existing preparation checkbox also reuses validation
   for an identical coordinate sequence and scale. Strict types, finite values,
   ranges and counts are checked on every request. The optional result cache also
   recognizes swapped pairs with the appropriate exact quarter-turn transform.
6. **Filtering/holes:** lower-overhead exact deduplication and bounded containment
   tests; robust signed-area evaluation when reconstructing Clipper contours at
   large grid coordinates. No topology simplification or raster approximation.

No learned model, approximate hull replacement, GPU or new application dependency
was introduced. This remains the lightweight Python pipeline using existing native
geometry-library wheels, not the separate custom C++ engine.

## Measured results and limitations

The matched GEOS matrix contains **320 completed comparisons** across 19 supplied
or deterministic custom shape pairs, all three decomposition choices, all three
union strategies and cold/prepared modes. Another 22 sequential cases correctly
hit the existing 256-sum cap and were not timed. Each completed comparison uses
nine samples per version, alternating execution order, with result caching OFF.

All 320 completed comparisons passed the geometry gate, with measured area and
boundary differences of zero, and all had lower 1.2 medians in this run. The
observed speedup range was **1.03–3.50x**, with a **1.45x median of per-case ratios**.
The 1.03x small-case result is close to timing noise, not strong evidence of a
repeatable improvement on every machine.

Read [reports/PERFORMANCE.md](reports/PERFORMANCE.md) for fixed-setting tables,
raw-sample links and methodology. These are Linux GEOS measurements, **not Windows,
Clipper2, ESICUP, CGAL or libnfporb results**. They do not establish universal
acceleration for arbitrary geometry, workloads or hardware.

## Explicit tests and optional benchmarking

Full installed two-engine validation:

```powershell
.\RUN_TESTS.bat
```

This fails if Clipper2 is unavailable rather than silently accepting a skip.
For GEOS-only validation:

```powershell
.\.venv\Scripts\python.exe smoke_test.py
```

Optional short comparison of the nine supplied fixtures, not part of startup:

```powershell
.\.venv\Scripts\python.exe tools\benchmark_backend.py --repeats 3
```

The UI comparison is the simpler presentation route. Neither comparison should
be confused with final-result caching or a certified benchmark on your hardware.
The verification scope is documented in [reports/TEST_REPORT.md](reports/TEST_REPORT.md).

## Low-load behavior and geometric scope

One active calculation at a time; no background benchmarks or periodic computation.
Validation and part caches each have 32-entry caps plus coordinate-weight limits.
Optional final results have an eight-entry/40,000-coordinate-unit cap. Input is
limited to 128 vertices per part, 4,096 component pairs and 60,000 potential sweep
edges. Sequential union is limited to 256 sums. The pair preview returns the first
120 rings; it does not truncate the NFP calculation.

The cooperative six-second compute budget is checked between operations, not a
hard interruption of a native Boolean call. Explicit version comparison has an
overall cooperative budget as well. These reduce unnecessary work, not a guaranteed
CPU or RAM ceiling. The prototype is not an unrestricted industrial batch runner.

Inputs remain simple hole-free polygons and quarter-turn rotations around (0,0).
Output holes are preserved. NFP coordinates are translations of rotated B, not its
first vertex. Input holes, arbitrary angles, kerf, clearance, material units,
a nesting optimizer and contact-only degenerate fits were not silently added.

The certificate and integer kernels apply to the chosen grid geometry. Input
quantization and floating/rounded Boolean intersections still have limitations;
a larger grid scale does not prove industrial correctness. Tree/sequential integer
union can round at intermediate stages. Manufacturing acceptance needs its own
specified tolerances and representative data.

## Source and evidence map

`geometry.py`: integer validation, decomposition, certificate and convex kernels.
`nfp.py`: execution, bounded caches and diagnostics. `backends.py`: union adapters
and hole-safe output. `server.py`: loopback HTTP interface and work guard.
`static/`: retained V1-based presentation. `benchmark_backend.py` and
`previous_backend.py`: explicit matched comparison only.

`reference_previous/`: byte-preserved 1.1 backend, hashes, UI/dependency contract
and clearly labelled historical evidence. `reference_v1/`: original uploaded V1
source unchanged. These are references, not application entry points.

`tools/benchmark_backend.py`: reproducible immediate-previous comparison.
`tools/browser_smoke.py`: developer-only browser test; Playwright/Chromium are not
application requirements and are not installed by setup. `docs/BACKEND_DESIGN.md`,
`docs/CHANGES.md`, `docs/SOURCES.md` and `reports/` contain reasoning and evidence.
