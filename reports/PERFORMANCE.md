# Backend 1.2 matched performance report

## What these numbers compare

This report compares the immediately preceding delivered **V1 Improved 1.1**
backend with the enhanced **1.2** backend. The 1.1 calculation files are preserved
byte-for-byte in `reference_previous/` and checked against their SHA-256 hashes.
It is not a comparison with the separate C++ v0.2 project or a different library.

Environment: Linux x86-64, Python 3.13.5, Shapely 2.1.2, GEOS 3.13.1. Measurements
were recorded on 2026-09-27 UTC. **These are not Windows laptop measurements.**
Actual Clipper2, CGAL, libnfporb and ESICUP results are not available here.

Both versions receive identical shapes, decomposition, union engine, union mode,
grid, filtering, preview and preparation settings. Final-result caching is OFF.
Each row is the median of nine complete `service.compute` calls per version, with
alternating order. Timings include validation, preparation when needed, pair sums,
filtering, union, returned contours and diagnostics. They exclude import/startup,
HTTP JSON encoding, transport and browser rendering. Both versions use the same
union implementation dependency, in the same Python process.

Cold mode disables prepared/input reuse. Prepared mode enables the same preparation
checkbox for both versions and excludes one warm-up per version. The new version
also reuses checked unchanged input under that checkbox. The prepared numbers are
fresh NFP computations, **not final-result cache hits**.

## Coverage and observed results

- 19 pairs: nine supplied synthetic presets plus ten deterministic held-out/custom
  pairs (radial polygons, a 128-vertex part, thin features, translations, output hole).
- Three decomposition methods x three GEOS union strategies x two preparation modes
  give 342 attempted configurations, with fixed grid/rotation/filter settings.
- **320 comparisons completed**; all passed geometry agreement. In these outputs,
  symmetric-difference area and boundary Hausdorff difference were both zero, and
  validity plus region/hole counts agreed.
- **22 sequential configurations** exceeded the existing 256-sum reference limit.
  They are recorded as rejected, not timed and not counted as performance successes.
- All 320 completed rows had a lower enhanced median in this run. Individual speedup
  ratios ranged from **1.03x to 3.50x**; their median was **1.45x**. This is a median
  of configuration ratios, not total-workload throughput or a confidence interval.

The 342 configurations do not mean every possible polygon/setting combination.
The matrix used GEOS, scale 10,000, zero rotation, deduplication/pruning/preview OFF.
Separate regression tests cover other grid scales, rotations, filtering and previews.
Three union/decomposition choices are compared as selected, with no per-case winner
selection. Runs were divided into five contiguous fixture batches to fit the execution
environment; all batches and their provenance are included.

## Fixed-setting cold calculations

Every row below uses **Bayazit-style + GEOS batch**, with preparations and result
reuse OFF. This is not a collection of individually selected algorithm winners.

| Supplied shape pair | Previous 1.1, ms | Enhanced 1.2, ms | Ratio |
|---|---:|---:|---:|
| I1 convex x convex | 0.231 | 0.223 | 1.03x |
| I2 concave x convex | 0.662 | 0.539 | 1.23x |
| I3 concave x concave | 1.273 | 0.960 | 1.33x |
| I4 hi-reflex x convex | 2.009 | 1.168 | 1.72x |
| I5 hi-reflex x hi-reflex | 9.440 | 3.974 | 2.38x |
| H1 gear12 x gear8 | 23.308 | 8.275 | 2.82x |
| H2 comb8 x comb5 | 7.775 | 4.289 | 1.81x |
| H3 zigzag10 x gear10 | 16.593 | 8.423 | 1.97x |
| H4 gear16 x comb6 | 38.897 | 11.307 | 3.44x |

## Same fixed settings, prepared geometry

Result reuse remains OFF. Each version had one excluded preparation warm-up.

| Supplied shape pair | Previous 1.1, ms | Enhanced 1.2, ms | Ratio |
|---|---:|---:|---:|
| I1 convex x convex | 0.184 | 0.076 | 2.41x |
| I2 concave x convex | 0.317 | 0.185 | 1.71x |
| I3 concave x concave | 0.598 | 0.400 | 1.49x |
| I4 hi-reflex x convex | 0.563 | 0.360 | 1.56x |
| I5 hi-reflex x hi-reflex | 2.387 | 1.708 | 1.40x |
| H1 gear12 x gear8 | 5.099 | 3.591 | 1.42x |
| H2 comb8 x comb5 | 3.140 | 2.295 | 1.37x |
| H3 zigzag10 x gear10 | 5.554 | 4.034 | 1.38x |
| H4 gear16 x comb6 | 6.045 | 4.474 | 1.35x |

## Interpretation

Larger cold Bayazit cases benefit especially from priority-preserving diagonal
search and replacing the separate partition-validation union with exact boundary
cancellation. All paths benefit where repeated input checks, Python geometry
construction or result extraction were significant. Repeated congruent component
families can reuse exact pair templates within a fresh request.

This finite run does **not** prove the enhanced version faster for every polygon,
hardware platform, tolerance or union engine. The 1.03x small convex cold result is
near timer/system variation and should not be sold as a stable gain. The report
has medians and raw samples, not statistical confidence intervals. Large or unusual
inputs can still be limited by the union operation or resource guard. No accuracy
or manufacturing certification follows from matching these examples.

## Reproduce a small local check

From the Windows project directory with its existing environment:

```powershell
.\.venv\Scripts\python.exe tools\benchmark_backend.py --repeats 3
```

Or click **compare previous / enhanced backend** in the UI. It measures only the
current pair with the selected algorithms, three samples per version, and reports
cold or prepared according to the existing preparation checkbox. It does not
change the current canvas or controls and never runs automatically.

The full optional matrix command (not recommended for a lightweight presentation):

```text
python tools/benchmark_backend.py --repeats 9 --full-matrix --include-holdout
```

For staged reproduction use the script's `--start`, `--count` and `--output`
arguments as recorded in the included batch reports. Native Boolean calls cannot
be interrupted mid-operation by the cooperative work timer.

## Raw evidence

`backend-comparison.json` contains all 320 rows, raw alternating samples, settings,
geometry errors, statistics, 22 limit rejections and batch provenance.
`backend-comparison.csv` is a flat summary. `matrix-part1.json` through
`matrix-part5.json` preserve the original batches and their timestamps. The JSON
geometry agreement gate is empirical: its configured tolerance is not a global
proof of correctness, although this run measured zero differences.

The on-demand local script overwrites its default report path. Give `--output`
a different filename to retain the distributed measurements unchanged.
