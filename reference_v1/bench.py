"""
FULL BENCHMARK -- convex-decomposition NFP arm.

Sections
  1. CORRECTNESS   exact + quantum + independent oracle, both directions
  2. ABLATION      each optimisation switched on in turn, on HARD instances
  3. REGIMES       cold / amortised / matrix, reported separately
  4. SCALING       union cost vs union input size

Run:  python3 bench.py
"""

import time
import statistics
from shapely.geometry import Polygon, MultiPolygon, Point, MultiPoint
from shapely.affinity import translate

import instances
from geom import reflex_count
from nfp import NFPEngine, Part


# =============================================================== 1. gates

def oracle_points(A, B, res=55):
    ga, gb = Polygon(A), Polygon(B)
    axmin, aymin, axmax, aymax = ga.bounds
    bxmin, bymin, bxmax, bymax = gb.bounds
    lo_x = axmin - (bxmax - bxmin) - bxmin
    hi_x = axmax - bxmin
    lo_y = aymin - (bymax - bymin) - bymin
    hi_y = aymax - bymin
    hits = []
    for i in range(res):
        for j in range(res):
            x = lo_x + (hi_x - lo_x) * i / (res - 1)
            y = lo_y + (hi_y - lo_y) * j / (res - 1)
            if ga.intersection(translate(gb, x, y)).area > 1e-9:
                hits.append((x, y))
    return hits


def primitive_gate(cases):
    """G0: every convex sum must equal the convex hull of pairwise vertex sums.

    This is an INDEPENDENT identity -- it shares no code with the angular
    edge-merge it validates. It exists because a reflect() orientation bug
    once produced sums that were individually valid polygons, individually
    plausible in area, and completely wrong. Cheap gates that check the
    primitive directly catch that class; end-to-end area checks do not.
    """
    from nfp import DECOMPOSERS
    from geom import minkowski_convex, reflect
    bad = tot = 0
    for _, A, B in cases:
        for dec in DECOMPOSERS:
            pa = DECOMPOSERS[dec](A)
            pb = [reflect(p) for p in DECOMPOSERS[dec](B)]
            for a in pa:
                for b in pb:
                    tot += 1
                    mine = Polygon(minkowski_convex(a, b))
                    hull = MultiPoint([(x + u, y + v) for x, y in a
                                       for u, v in b]).convex_hull
                    if mine.symmetric_difference(hull).area / hull.area > 1e-12:
                        bad += 1
    print(f"   G0 convex-sum primitive vs convex-hull identity: "
          f"{tot-bad}/{tot} exact  {'PASS' if bad == 0 else 'FAIL'}\n")
    return bad == 0


def gates(cases):
    print("=" * 104)
    print("1. CORRECTNESS GATES")
    print("=" * 104)
    print("   exact  : three DECOMPOSITIONS through one union engine -- must be bit-identical")
    print("   quantum: Clipper2 (int grid) vs GEOS (double) -- bounded by fixed-point scale")
    print("   in/out : independent overlap oracle, no false negatives / no false positives")
    print("   ablate : full optimisation stack vs no optimisations -- must be identical")
    print()
    print(f"{'instance':<26}{'exact':>11}{'quantum':>11}{'ablate':>11}"
          f"{'in':>8}{'out':>8}{'holes':>7}{'':>8}")
    print("-" * 104)

    ok_all = True
    for name, A, B in cases:
        geoms = {}
        for dec in ('triangulate', 'hm', 'bayazit'):
            e = NFPEngine(decomposer=dec)
            geoms[dec] = e.nfp(e.prepare(A), e.prepare(B))
        base = geoms['bayazit']

        ex = max(base.symmetric_difference(geoms[d]).area / base.area
                 for d in ('triangulate', 'hm'))

        eg = NFPEngine(decomposer='bayazit', union='geos')
        qu = base.symmetric_difference(
            eg.nfp(eg.prepare(A), eg.prepare(B))).area / base.area

        eo = NFPEngine(decomposer='bayazit', dedup=False, prune=False,
                       cache=False)
        ab = base.symmetric_difference(
            eo.nfp(eo.prepare(A), eo.prepare(B))).area / base.area

        pts = oracle_points(A, B)
        grown = base.buffer(1e-6)
        cov = sum(1 for p in pts if grown.contains(Point(p))) / max(len(pts), 1)

        ga, gb = Polygon(A), Polygon(B)
        shrunk = base.buffer(-1e-6)
        xmin, ymin, xmax, ymax = base.bounds
        tested = good = 0
        for i in range(45):
            for j in range(45):
                x = xmin + (xmax - xmin) * i / 44
                y = ymin + (ymax - ymin) * j / 44
                if not shrunk.contains(Point(x, y)):
                    continue
                tested += 1
                if ga.intersection(translate(gb, x, y)).area > 1e-9:
                    good += 1
        fp = good / tested if tested else 1.0

        gg = base if isinstance(base, MultiPolygon) else MultiPolygon([base])
        holes = sum(len(p.interiors) for p in gg.geoms)

        ok = ex < 1e-12 and qu < 1e-5 and ab < 1e-12 and cov > 0.995 and fp > 0.995
        ok_all &= ok
        print(f"{name:<26}{ex:>11.1e}{qu:>11.1e}{ab:>11.1e}"
              f"{cov*100:>7.1f}%{fp*100:>7.1f}%{holes:>7}"
              f"{'PASS' if ok else 'FAIL':>8}")
    print("-" * 104)
    print(f"   {'ALL PASS' if ok_all else 'FAILURES PRESENT'}\n")
    return ok_all


# ============================================================ 2. ablation

LADDER = [
    ("L0 triangulate, no opts", dict(decomposer='triangulate', dedup=False, prune=False)),
    ("L0+ HM decomposition",    dict(decomposer='hm',          dedup=False, prune=False)),
    ("L1 + Bayazit decomp",     dict(decomposer='bayazit',     dedup=False, prune=False)),
    ("L4 + dedup",              dict(decomposer='bayazit',     dedup=True,  prune=False)),
    ("L2 + containment prune",  dict(decomposer='bayazit',     dedup=True,  prune=True)),
]


def ablation(cases, reps=3):
    print("=" * 104)
    print("2. OPTIMISATION LADDER  (hard instances, amortised regime)")
    print("=" * 104)
    print(f"{'variant':<26}{'pairs':>8}{'fed':>7}{'dedup':>7}{'prune':>7}"
          f"{'edges':>8}{'mink ms':>10}{'filt ms':>9}{'union ms':>10}{'TOTAL ms':>10}")
    print("-" * 104)
    baseline = None
    for label, cfg in LADDER:
        agg = dict(raw_pairs=0, fed=0, deduped=0, pruned=0, edges=0,
                   t_minkowski=0.0, t_filter=0.0, t_union=0.0, t_total=0.0)
        for name, A, B in cases:
            e = NFPEngine(cache=False, **cfg)
            pa, pb = e.prepare(A), e.prepare(B)
            best = None
            for _ in range(reps):
                e.nfp(pa, pb)
                if best is None or e.stats['t_total'] < best['t_total']:
                    best = dict(e.stats)
            for k in agg:
                agg[k] += best[k]
        if baseline is None:
            baseline = agg['t_total']
        print(f"{label:<26}{agg['raw_pairs']:>8}{agg['fed']:>7}"
              f"{agg['deduped']:>7}{agg['pruned']:>7}{agg['edges']:>8}"
              f"{agg['t_minkowski']*1000:>10.2f}{agg['t_filter']*1000:>9.2f}"
              f"{agg['t_union']*1000:>10.2f}{agg['t_total']*1000:>10.2f}")
    print("-" * 104)
    print(f"   cumulative speedup vs L0: {baseline/agg['t_total']:.2f}x\n")


# ============================================================= 3. regimes

def regimes(cases, reps=5):
    print("=" * 104)
    print("3. TIMING REGIMES")
    print("=" * 104)
    print(f"{'instance':<26}{'m':>4}{'n':>4}{'fed':>7}{'edges':>8}"
          f"{'prep ms':>10}{'COLD ms':>10}{'AMORT ms':>11}{'union%':>9}")
    print("-" * 104)
    tc = ta = 0.0
    for name, A, B in cases:
        e = NFPEngine()
        t0 = time.perf_counter()
        pa, pb = e.prepare(A), e.prepare(B)
        t_prep = time.perf_counter() - t0
        best = None
        for _ in range(reps):
            e.reset_cache()
            e.nfp(pa, pb)
            if best is None or e.stats['t_total'] < best['t_total']:
                best = dict(e.stats)
        cold = t_prep + best['t_total']
        tc += cold
        ta += best['t_total']
        print(f"{name:<26}{best['m']:>4}{best['n']:>4}{best['fed']:>7}"
              f"{best['edges']:>8}{t_prep*1000:>10.2f}{cold*1000:>10.2f}"
              f"{best['t_total']*1000:>11.2f}"
              f"{100*best['t_union']/best['t_total']:>8.1f}%")
    print("-" * 104)
    print(f"{'TOTAL':<26}{'':>23}{'':>10}{tc*1000:>10.2f}{ta*1000:>11.2f}\n")


def matrix_regime(cases, rotations=4, reps=1):
    """The regime that matters industrially: every part against every part,
    at every rotation. Decomposition is paid once per part; piece-level
    Minkowski sums are cached across pairs."""
    print("=" * 104)
    print(f"4. MATRIX REGIME  (P parts, all ordered pairs, {rotations} rotations)")
    print("=" * 104)
    polys, seen = [], set()
    for _, A, B in cases:
        for p in (A, B):
            k = tuple(p)
            if k not in seen:
                seen.add(k)
                polys.append(p)
    P = len(polys)
    total = P * P * rotations
    print(f"   distinct parts P = {P}   NFPs computed = P*P*R = {total}\n")

    for cache in (False, True):
        e = NFPEngine(cache=cache)
        t0 = time.perf_counter()
        parts = [e.prepare(p) for p in polys]
        t_prep = time.perf_counter() - t0

        t0 = time.perf_counter()
        for a in parts:
            for b in parts:
                for r in range(rotations):
                    e.nfp(a, b, 0, r)
        t_all = time.perf_counter() - t0
        tag = "cache ON " if cache else "cache OFF"
        print(f"   {tag}  decompose {t_prep*1000:8.1f} ms   "
              f"compute {t_all*1000:9.1f} ms   "
              f"per-NFP {t_all/total*1000:7.3f} ms   "
              f"decomp share {100*t_prep/(t_prep+t_all):5.2f}%")
    print()


# ============================================================= 5. scaling

def scaling(cases):
    print("=" * 104)
    print("5. UNION SCALING  (is union input size really the lever?)")
    print("=" * 104)
    print(f"{'instance':<26}{'edges fed':>12}{'union ms':>11}{'us/edge':>10}")
    print("-" * 104)
    pts = []
    for name, A, B in cases:
        e = NFPEngine()
        pa, pb = e.prepare(A), e.prepare(B)
        best = None
        for _ in range(5):
            e.reset_cache()
            e.nfp(pa, pb)
            if best is None or e.stats['t_union'] < best['t_union']:
                best = dict(e.stats)
        pts.append((best['edges'], best['t_union']))
        print(f"{name:<26}{best['edges']:>12}{best['t_union']*1000:>11.3f}"
              f"{best['t_union']*1e6/max(best['edges'],1):>10.2f}")
    import math
    pts = [(e, t) for e, t in pts if e > 3 and t > 0]
    if len(pts) > 2:
        n = len(pts)
        sx = sum(math.log(e) for e, _ in pts)
        sy = sum(math.log(t) for _, t in pts)
        sxx = sum(math.log(e) ** 2 for e, _ in pts)
        sxy = sum(math.log(e) * math.log(t) for e, t in pts)
        slope = (n * sxy - sx * sy) / (n * sxx - sx * sx)
        print("-" * 104)
        print(f"   fitted exponent: union time ~ E^{slope:.2f}   "
              f"(E = edges fed to the union)\n")


if __name__ == '__main__':
    easy = instances.load_all()
    hard = instances.load_hard()
    allc = easy + hard

    print("\n" + "=" * 104)
    print("CONVEX-DECOMPOSITION NFP -- FULL BENCHMARK")
    print("=" * 104 + "\n")
    print(f"{'instance':<26}{'N_A':>5}{'r_A':>5}{'N_B':>5}{'r_B':>5}")
    print("-" * 48)
    for n, A, B in allc:
        print(f"{n:<26}{len(A):>5}{reflex_count(A):>5}{len(B):>5}{reflex_count(B):>5}")
    print()

    primitive_gate(allc)
    gates(allc)
    ablation(hard)
    regimes(allc)
    matrix_regime(allc)
    scaling(allc)
