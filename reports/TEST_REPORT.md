# Verification report — V1 Enhanced backend 1.2

## Scope and environment

Tests ran on Linux x86-64 with Python 3.13.5, Shapely 2.1.2 and actual GEOS 3.13.1.
The source and launchers target the same ordinary Windows Python application as
the previous delivery. **No actual Windows process execution or real Clipper2
execution is claimed here.** The installed environment did not provide pyclipr.

| Check | Recorded result |
|---|---|
| Geometry, acceleration and HTTP unittest suite | **56 discovered: 55 passed, 1 skipped** because real Clipper2 was unavailable. Latest source run: 2.203 seconds. |
| Browser interaction checks | **14 passed**, no uncaught JavaScript errors, using the qualified real-server bridge described below. |
| Matched previous/enhanced GEOS matrix | **320 completed comparisons**, all geometry gates passed; all 320 had lower enhanced medians in this run. |
| Limits in the matrix | 22 sequential cases rejected by the existing 256-sum cap, not counted as timing successes. |
| JavaScript syntax | `node --check static/app.js` passed. Node is not a runtime/install dependency. |
| UI/dependency contract | Original V1 style block and prior extra stylesheet, presets, dependency files and algorithm menu labels/values unchanged; checked in the suite. |
| Previous backend preservation | The three 1.1 calculation modules match their recorded SHA-256 hashes. |
| Original V1 preservation | Original files remain unchanged under `reference_v1/`. |
| Strict two-engine validation gate | `--require-clipper2` exits with code 2 here rather than silently accepting an absent engine. |
| Fresh extracted archive | **56 discovered: 55 passed, 1 skipped** in 2.193 seconds after extracting to a separate directory. See `archive-rebuild-test.log`. |
| Windows batch launch / real Clipper2 | Not executed. Windows package installation is binary-only; its success still depends on compatible installed Python and wheel availability. |
| ESICUP, CGAL, libnfporb / industrial data | Not evaluated; no performance or industrial acceptance result inferred. |

## Geometry and execution regression coverage

The prior geometry/server suite is retained. It checks all original presets,
all three decompositions, independent convex hull Minkowski results, three GEOS
union strategies, output holes and nested islands, all quarter turns, real filter
ablations, translation and cache identities, invalid inputs, quantization collapse,
work limits and independent sampled-overlap classifications. The prior test methods
include 120 random convex-pair checks and 480 independent overlap samples.

The new acceleration tests add:

- Exact boundary certificates for complete partitions, subdivided collinear edges,
  bad orientation, and deliberate same-area overlap/gap cases. A multi-winding
  pentagram must not be accepted by the convexity shortcut.
- Independent GEOS coverage checks for 36 deterministic generated polygons with
  all three decomposition methods, and canonical partition equality with the prior
  reflex method on original parts plus 42 generated polygons.
- Translated-template pair sums compared against point-sum convex hulls, including
  all emitted rings, and exact rectangle pair sums at large integer coordinates.
- Bulk equal/ragged polygon conversion, large-offset Clipper contour orientation,
  and explicit rejection when no containing shell exists. These are conversion
  tests, **not execution of the real Clipper2 backend**.
- Validation cache hits without admitting booleans, nonfinite values or wrong
  types; bounded caches and clearing; grid/filter combinations; retained selected
  methods; swapped result reuse for all quarter turns with preview and no mutation.
- Previous source hashes, UI/requirements contract, on-demand matched comparison
  with result caches disabled, health/version fields and backend diagnostics.

These are finite regression checks. The exact partition certificate has its own
stated mathematical preconditions and argument in `docs/BACKEND_DESIGN.md`; that
argument is not a proof of all finite-precision Boolean output or manufacturing
correctness. Tests intentionally do not depend only on the new certificate.

## Browser testing: what was and was not exercised

The environment blocks direct browser navigation to localhost with
`ERR_BLOCKED_BY_ADMINISTRATOR`. The developer test therefore embeds the actual
HTML/CSS/JavaScript inline and bridges fetch calls to the **real local HTTP server**.
It uses actual backend computations, not fabricated NFP payloads. The delivered
application contains no bridge and normally opens its local URL directly.

The 14 checks cover preset/menu loading without automatic work; one compute click
and one request; reused input checks with a fresh calculation; rotations; all nine
independent generators; drawing; rotated vertex dragging; invalid-input errors;
holes, tree mode and previews; JSON/PNG operations; three-decomposition comparison;
new previous/enhanced comparison; narrow display; and uncaught errors.

`browser-tests.json` lists each check. Screenshot evidence is in `UI_preview.png`,
`UI_shape_editor.png`, `UI_hole_example.png`, `UI_backend_details.png` and
`UI_backend_comparison.png`. These are actual renderings, not generated mockups.
The inline origin cannot verify persistent localStorage across real browser sessions;
its graceful error path was exercised. Actual Windows browser navigation, batch
launch and persistence remain target-machine checks.

Playwright and Chromium are developer verification tools only. They are not
installed by setup or needed to run the UI.

## Performance evidence

See `PERFORMANCE.md`, `backend-comparison.json` and the five original batch reports.
The experiment used nine samples/version, alternating order, identical selected
settings and result caches OFF. The data cover 19 synthetic/custom pairs with all
three decomposition methods and GEOS batch/tree/sequential in cold/prepared modes.

All 320 completed outputs had zero measured area and boundary differences relative
to the preserved prior backend, with matching validity and region/hole counts.
The individual median-time ratios ranged from 1.03x to 3.50x; their median was 1.45x.
The smallest cold-convex gain is near measurement noise. There are no confidence
intervals or universal-fastest claim. Timings are complete service calls, excluding
startup, HTTP encoding, transport and browser drawing. A prepared run is not a
final-result cache hit. All 22 rejected matrix cases were sequential work-limit
rejections and are retained in the raw JSON.

This does not predict identical results on Windows, on real industrial parts,
under Clipper2, at other scales, or for arbitrary geometry. New UI comparisons may
show regressions; they are not forced to display a favorable ratio.

## Reproduce on demand

Full Windows two-engine test:

```powershell
.\RUN_TESTS.bat
```

Deliberate GEOS-only test:

```powershell
.\.venv\Scripts\python.exe smoke_test.py
```

Small optional comparison:

```powershell
.\.venv\Scripts\python.exe tools\benchmark_backend.py --repeats 3 --output reports\my-machine.json
```

The default UI does not run tests or benchmarks. A missing Clipper2 is disabled
in the menu and never silently replaced while retaining a Clipper2 label.
