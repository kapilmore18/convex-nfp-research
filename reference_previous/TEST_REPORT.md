# Verification report — V1 Improved 1.1

## What was exercised

The product was tested in a Linux x86-64 environment with Python 3.13.5 and
Shapely 2.1.2. The actual GEOS backend was used. No Windows execution or actual
Clipper2 execution is claimed for this environment.

| Check | Observed result |
|---|---|
| Geometry and HTTP unittest suite | 32 tests discovered: **31 passed; 1 skipped** (real Clipper2 unavailable). Latest source-tree run: 2.420 seconds. |
| Browser interactions | **12 checks passed**, no uncaught JavaScript errors. See the test-mode qualification below. |
| Fresh ZIP extraction | Extracted the deliverable to a different directory and reran the suite: **31 passed; 1 skipped** in 2.347 seconds. See `archive-rebuild-test.log`. |
| JavaScript syntax | `node --check static/app.js` passed. Node is a developer check, not an application dependency. |
| V1 styling | Original V1 `<style>` block is byte-for-byte identical; asserted in the suite. |
| Original source preservation | Every original file is preserved byte-for-byte under `reference_v1/`; see `source-preservation.json`. |
| GEOS comparison with V1 | All nine supplied fixtures agreed within the comparison gate; raw samples included. |
| Actual Windows batch launch | **Not executed here.** Windows launch scripts and wheel-only setup are included. |
| Actual Clipper2 union | **Not executed here.** pyclipr could not be installed in this environment. |
| ESICUP / libnfporb / CGAL evaluation | **Not run.** No corresponding performance or industrial validation claim. |

`RUN_TESTS.bat` uses `--require-clipper2`: on the user's machine it **fails** if
Clipper2 is unavailable, instead of treating the skipped-engine run above as full
validation. The optional GEOS-only route intentionally does not require Clipper2.

## Calculation and service coverage

The suite checks all original presets and all three decomposition methods,
convexity/coverage of decompositions, independent convex Minkowski hull checks,
GEOS batch/tree/sequential union, output holes, nested shell/hole/island
conversion, all quarter turns, true duplicate/pruning ablations, geometry-keyed
preparation reuse, translated/rotated result-cache reuse, limits, invalid inputs,
quantization collapse, swapped input identities, seeded radial polygons and
independent overlap samples. HTTP tests cover compute, comparison, presets,
static assets, one-computation-at-a-time rejection, request size/type/origin/host
checks, and missing paths.

There are 120 independent random convex-pair comparisons and 480 independent
sampled-overlap checks inside the test methods. These finite tests are regression
evidence, not a mathematical proof for arbitrary inputs.

## Browser test mode and coverage

Direct browser URL navigation is blocked by the test environment. The developer
harness therefore embeds the product HTML/CSS/JavaScript inline and uses a
**test-only fetch bridge to the real local HTTP server**. The delivered product
contains no bridge. The server endpoints are separately exercised over HTTP.

The 12 checks cover loading presets/options without automatic NFP work; one
request per compute; rotated B and its pieces; all nine independent generators;
stable drawing coordinates; rotated vertex dragging; inline invalid-polygon
errors; hole-preserving output and cache-hit labels; JSON/PNG import/export;
explicit decomposition comparison; a narrow display; and uncaught JS errors.
Custom shapes are labelled as custom rather than left with an old preset name.

The restricted inline origin cannot exercise persistent localStorage normally.
Its graceful error path was checked, but actual browser save/restore persistence
was not verified here. Real Windows browser navigation and launcher operation
remain target-machine checks.

Screenshots are actual renderings of the updated UI in this harness:
`UI_preview.png`, `UI_shape_editor.png`, and `UI_hole_example.png`.

## Preliminary V1 comparison — interpret carefully

`tools/benchmark_v1.py --repeats 7` compares the unchanged V1 Bayazit-style GEOS
prepared path with the new service. Prepared-shape reuse is on and result-cache
reuse is off. Each number below is the median of seven observations in this
container, not a Windows laptop result.

V1 timing includes its NFP call and output-contour conversion. New timing also
includes input validation, preparation-cache lookup, display decomposition
output and metrics. Thus these are not identical kernel-only workloads. The
original V1 module imports pyclipr eagerly even for GEOS: an import-only stub in
the developer comparison harness enables that module to load here. No Clipper2
function is invoked, substituted or benchmarked through the stub.

| Supplied synthetic pair | V1 Bayazit, ms | Improved Bayazit, ms | Improved HM-style, ms |
|---|---:|---:|---:|
| I1 convex × convex | 0.078 | 0.185 | 0.175 |
| I2 concave × convex | 0.199 | 0.305 | 0.388 |
| I3 concave × concave | 0.665 | 0.651 | 0.602 |
| I4 high-reflex × convex | 0.422 | 0.546 | 0.616 |
| I5 high-reflex × high-reflex | 2.889 | 2.417 | 2.339 |
| H1 gear12 × gear8 | 6.642 | 5.203 | 5.007 |
| H2 comb8 × comb5 | 3.697 | 3.079 | 3.106 |
| H3 zigzag10 × gear10 | 6.993 | 5.564 | 5.549 |
| H4 gear16 × comb6 | 7.675 | 6.033 | 5.969 |

Several more complex supplied cases improve in these observations; some small
cases are slower because of validation and diagnostic overhead. The purpose of
this delivery is to improve V1 logic and presentation without a compiler setup,
not to claim universal acceleration or equality with the separate native C++
v0.2 engine. Union/decomposition winners remain data- and hardware-dependent.

## Reproduce only when requested

For a full two-engine Windows check, run `RUN_TESTS.bat` after setup. For a
GEOS-only source-tree check:

```
python smoke_test.py
```

Optional on-demand synthetic comparison (not part of startup):

```
python tools/benchmark_v1.py --repeats 3
```

`tools/browser_smoke.py` is developer-only and requires a separate Playwright
installation and browser. It is **not** a prerequisite to run or present the UI,
and is not installed by the Windows setup script.
