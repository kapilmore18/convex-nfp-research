# Convex-Decomposition NFP — working prototype

Accelerating No-Fit Polygon computation for industrial sheet-metal nesting.
This is the convex-decomposition arm; the FFT arm lives in `NFP_FFT` and is
compared against it through the same harness.

```
NFP(A, B) = A ⊕ (−B) = ⋃ᵢⱼ ( Aᵢ ⊕ (−Bⱼ) )
```

An exact identity, not an approximation, provided the decomposition is exact.

---

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python3 run_all.py            # benchmark, then UI at http://localhost:5000
python3 run_all.py bench      # benchmark only
python3 run_all.py ui         # UI only
```

Python 3.9+. No compiler needed — `pyclipr` and `shapely` ship wheels.

In the UI: pick a preset or draw your own polygons (click to add vertices,
right-click to close), choose a decomposer, hit **compute NFP**. The panel
shows piece counts, union input size, and the per-stage timing split.

---

## Results (this machine, CPython)

**Optimisation ladder**, four hard instances, amortised regime:

| variant | m·n pairs | edges fed | union ms | total ms |
|---|---|---|---|---|
| triangulation, no opts | 4538 | 26880 | 1960.14 | 2004.18 |
| Hertel–Mehlhorn | 743 | 5856 | 12.64 | 21.57 |
| **Bayazit reflex-resolving** | **455** | **4057** | **4.31** | **9.87** |
| + dedup | 455 | 4057 | 4.46 | 11.06 |
| + containment prune | 297 | 2880 | 2.93 | 19.43 |

**103× end to end**, essentially all of it from cutting piece count.

**Piece counts vs the no-Steiner lower bound** — Bayazit hits it exactly on
both gears:

| part | N | r | HM | Bayazit | lower bound |
|---|---|---|---|---|---|
| gear(9) | 36 | 18 | 16 | **10** | 10 |
| gear(12) | 48 | 24 | 19 | **13** | 13 |
| comb(8) | 36 | 16 | 10 | 10 | 9 |

**Matrix regime** — 18 parts, all ordered pairs, 4 rotations = 1296 NFPs:
2.02 ms per NFP, with decomposition just 3.3% of total. This is the regime
that matters industrially, since real nesting needs the whole matrix anyway.

---

## Findings worth reporting, including the awkward ones

**Containment pruning is currently a net loss.** It removes 35% of union
input (455 → 297 polygons) and cuts union time by a third, but the Python
filter costs more than it saves. It is off by default. In C++ the filter
stops being 40× slower than the union it feeds, so it becomes a candidate
again — but right now, claiming it as a win would be false.

**Dedup never fires on this instance set.** Zero duplicates found. It should
earn its place on real ESICUP parts with repeated slots and tabs; on
synthetic ones it does not. Off by default.

**The piece-level cache gives nothing as keyed.** Keys include part identity,
so they never repeat. Making it work needs keying by piece *geometry* rather
than identity. Known, not yet done.

**Union cost is linear in edges fed** — fitted exponent E^0.98. So the levers
that reduce union input translate straight into runtime, one for one. That
is why decomposition quality dominates everything else here.

**Phase 0 predicted the union at 96% of amortised time; it is now 13–27%.**
Not a contradiction — that estimate was taken with triangulation-era piece
counts. Cutting pieces by 10× cut union work by more, so the bottleneck
moved. In a C++ port the interpreted stages shrink ~40× while the union does
not, and the union becomes dominant again.

---

## Correctness

`bench.py` runs five independent gates. All pass on all nine instances.

- **G0 primitive** — every convex sum equals the convex hull of pairwise
  vertex sums (6483/6483 exact). An independent identity sharing no code
  with the edge merge it validates.
- **exact** — three different decompositions through one union engine must
  be bit-identical. Any nonzero value is a decomposition bug.
- **quantum** — Clipper2 (integer grid) vs GEOS (double). Bounded by the
  fixed-point scale, not eliminated; see below.
- **oracle in/out** — an independent overlap test, both directions: no false
  negatives *and* no false positives. The second direction is the one that
  catches an NFP that is too large.
- **ablation** — the full optimisation stack must produce output identical
  to no optimisations at all.

### On the exactness claim

State it precisely, because the loose version is wrong:

> The Minkowski stage is exact at any resolution. Total accuracy is bounded
> by the fixed-point scale S and is tunable to any required tolerance at no
> runtime cost.

Integer coordinates make each convex sum exact — integer plus integer is
integer. But where two sums *overlap*, boundary intersection points are
generally irrational; Clipper2 snaps them to the int64 grid. Measured error
against GEOS: S=10² → 1.4e-4, S=10³ → 1.3e-5, S=10⁴ → 6.7e-7, S=10⁵ → 1.5e-7.
Default is S=10⁴. The FFT arm has no equivalent — its accuracy is bounded by
raster resolution, which costs runtime quadratically.

### Two bugs this caught

Worth knowing about, because both produced plausible-looking output:

1. `reflect()` negated coordinates *and* reversed vertex order. Negation
   about the origin is a 180° rotation and already preserves orientation, so
   the reversal flipped every reflected piece to clockwise. The sums were
   individually valid polygons of plausible area and completely wrong. Only
   the hull identity gate caught it.
2. The edge merge had a non-terminating branch: with one list exhausted and
   a positive cross product, neither index advanced and it allocated until
   the process was killed.

Both are why G0 tests the primitive directly rather than trusting end-to-end
area checks.

---

## Files

| file | purpose |
|---|---|
| `geom.py` | integer geometry, ear clipping, HM decomposition, exact convex Minkowski sum |
| `decomp.py` | Bayazit reflex-resolving decomposition (the main lever) |
| `nfp.py` | the engine — optimisation ladder, rotation reuse, caching |
| `instances.py` | 5 correctness fixtures + 4 hard instances, frozen |
| `synth.py` | parametric parts with reflex count independent of vertex count |
| `bench.py` | gates, ablation, three timing regimes, scaling fit |
| `server.py`, `static/index.html` | the UI |
| `esicup.py` | tolerant ESICUP XML loader — **untested against a real file** |
| `spike.py`, `regimes.py` | Phase 0 viability spike, kept for the record |

---

## Not done yet

- **libnfporb comparison.** The success criterion. Not yet wired in.
- **Keil–Snoeyink optimal DP.** Bayazit hits the lower bound on gears but is
  a heuristic with no guarantee. The proven-minimum method is still the
  reference target.
- **CGAL reduced convolution.** The real state of the art for non-convex
  Minkowski sums, and quite possibly faster than this. Needs to be in the
  harness before any claim is made.
- **Real ESICUP instances.** `esicup.py` is written against the format
  description, not verified against a file.
- **C++ port.** Every timing here is CPython. Ratios are informative;
  absolute numbers are not competitive evidence.
- **Arbitrary-angle rotation.** Only multiples of 90° are exact today.
