"""
PHASE 0 VIABILITY SPIKE
=======================
Answers exactly ONE question: what fraction of decomposition-based NFP time
is the final union of the m*n pairwise convex Minkowski sums?

  > 85%  -> this is a union-optimisation project; decomposition-quality
           study drops to a supporting chapter
  < 60%  -> decomposition quality and piece count are the live levers,
           optimisation ladder items 2/3/4 carry the project

CAVEAT ON METHOD: this is Python. Absolute timings are meaningless. But
every stage pays the same interpreter tax, EXCEPT the union -- which runs
in compiled C++ (Clipper2 / GEOS) while the decomposition and Minkowski
stages run in pure Python. So the measured union share is a LOWER BOUND on
its true share in a C++ implementation. Any "union dominates" verdict here
is therefore conservative and safe to act on. The reverse verdict would
NOT be, and would need C++ before it could be trusted.
"""

import time
import statistics
from geom import (hertel_mehlhorn, minkowski_convex, reflect,
                  reflex_count, ensure_ccw, dedupe)
import synth

try:
    import pyclipr
    HAVE_CLIPPER = True
except ImportError:
    HAVE_CLIPPER = False

from shapely.geometry import Polygon
from shapely.ops import unary_union


# ------------------------------------------------------------ union engines

def union_clipper2(polys):
    pc = pyclipr.Clipper()
    pc.scaleFactor = 1
    pc.addPaths([[list(p) for p in poly] for poly in polys],
                pyclipr.Subject)
    return pc.execute(pyclipr.Union, pyclipr.FillRule.NonZero)


def union_geos(polys):
    shp = []
    for p in polys:
        if len(p) >= 3:
            g = Polygon(p)
            if not g.is_valid:
                g = g.buffer(0)
            if not g.is_empty:
                shp.append(g)
    return unary_union(shp)


# ------------------------------------------------------------ the pipeline

def nfp_decomp(A, B, union_fn):
    """NFP(A,B) = union over i,j of (A_i (+) (-B_j)).  Exact identity."""
    t = {}

    t0 = time.perf_counter()
    Ap = hertel_mehlhorn(A)
    Bp = hertel_mehlhorn(reflect(B))
    t['decompose'] = time.perf_counter() - t0

    t0 = time.perf_counter()
    sums = []
    for a in Ap:
        for b in Bp:
            s = minkowski_convex(a, b)
            if len(s) >= 3:
                sums.append(s)
    t['minkowski'] = time.perf_counter() - t0

    t0 = time.perf_counter()
    result = union_fn(sums)
    t['union'] = time.perf_counter() - t0

    edges = sum(len(s) for s in sums)
    return result, t, dict(m=len(Ap), n=len(Bp), pairs=len(sums), edges=edges)


# ------------------------------------------------------------ correctness

def sanity_checks():
    """Cheap gates. Full CGAL vertex-exact validation is Phase 2."""
    print("correctness gates")
    print("-" * 68)

    # 1. rect (+) rect is analytic: dimensions add
    A = synth.rect(400, 300)
    B = synth.rect(200, 100)
    res, _, _ = nfp_decomp(A, B, union_geos)
    xs = [p[0] for p in res.exterior.coords]
    ys = [p[1] for p in res.exterior.coords]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    ok1 = abs(w - 600) < 1e-6 and abs(h - 400) < 1e-6
    print(f"  rect(+)rect bbox 600x400 -> {w:.0f}x{h:.0f}   {'PASS' if ok1 else 'FAIL'}")

    # 2. area of Minkowski sum of convex sets: A + B + 2*mixed >= A + B
    a_area, b_area = Polygon(A).area, Polygon(B).area
    ok2 = res.area > a_area + b_area
    print(f"  area {res.area:.0f} > {a_area + b_area:.0f}          {'PASS' if ok2 else 'FAIL'}")

    # 3. concave L-shape: decomposition union must equal the original part
    L = synth.lshape()
    pieces = hertel_mehlhorn(L)
    recon = unary_union([Polygon(p) for p in pieces])
    err = abs(recon.area - Polygon(L).area) / Polygon(L).area
    ok3 = err < 1e-12
    print(f"  L decomp exact ({len(pieces)} pieces) rel.err {err:.1e}  "
          f"{'PASS' if ok3 else 'FAIL'}")

    # 4. the two union engines must agree
    if HAVE_CLIPPER:
        C = synth.comb(3)
        D = synth.rect(300, 200)
        r_g, _, _ = nfp_decomp(C, D, union_geos)
        r_c, _, _ = nfp_decomp(C, D, union_clipper2)
        ca = sum(abs(Polygon(p).area) for p in r_c)
        rel = abs(ca - r_g.area) / r_g.area
        ok4 = rel < 1e-9
        print(f"  Clipper2 vs GEOS area rel.diff {rel:.1e}        "
              f"{'PASS' if ok4 else 'FAIL'}")
    print()


# ------------------------------------------------------------ the measurement

def run(cases, union_fn, label, reps=3):
    print(f"union engine: {label}")
    print("-" * 90)
    print(f"{'case':<26}{'N_A':>5}{'r_A':>5}{'m':>4}{'n':>4}{'pairs':>7}"
          f"{'edges':>7}{'decomp%':>9}{'mink%':>8}{'union%':>8}{'ms':>9}")
    print("-" * 90)
    shares = []
    for name, A, B in cases:
        best = None
        for _ in range(reps):
            res, t, st = nfp_decomp(A, B, union_fn)
            tot = sum(t.values())
            if best is None or tot < best[0]:
                best = (tot, t, st)
        tot, t, st = best
        share = 100 * t['union'] / tot
        shares.append(share)
        print(f"{name:<26}{len(A):>5}{reflex_count(ensure_ccw(A)):>5}"
              f"{st['m']:>4}{st['n']:>4}{st['pairs']:>7}{st['edges']:>7}"
              f"{100*t['decompose']/tot:>8.1f}%{100*t['minkowski']/tot:>7.1f}%"
              f"{share:>7.1f}%{tot*1000:>9.1f}")
    print("-" * 90)
    print(f"union share: mean {statistics.mean(shares):.1f}%  "
          f"median {statistics.median(shares):.1f}%  "
          f"max {max(shares):.1f}%\n")
    return shares


def build_cases():
    return [
        ("rect x rect",           synth.rect(400, 300),   synth.rect(200, 150)),
        ("L x rect",              synth.lshape(),         synth.rect(200, 150)),
        ("L x L",                 synth.lshape(),         synth.lshape(400, 250)),
        ("comb(2) x rect",        synth.comb(2),          synth.rect(200, 150)),
        ("comb(4) x rect",        synth.comb(4),          synth.rect(200, 150)),
        ("comb(4) x L",           synth.comb(4),          synth.lshape(400, 250)),
        ("comb(6) x comb(2)",     synth.comb(6),          synth.comb(2, 500, 300)),
        ("comb(8) x comb(4)",     synth.comb(8),          synth.comb(4, 500, 300)),
        ("gear(6) x rect",        synth.gear(6),          synth.rect(200, 150)),
        ("gear(10) x L",          synth.gear(10),         synth.lshape(400, 250)),
        ("gear(12) x gear(6)",    synth.gear(12),         synth.gear(6, 300, 200)),
        ("zigzag(4) x rect",      synth.zigzag(4),        synth.rect(200, 150)),
        ("zigzag(8) x comb(3)",   synth.zigzag(8),        synth.comb(3, 500, 300)),
        ("zigzag(10) x gear(8)",  synth.zigzag(10),       synth.gear(8, 300, 220)),
    ]


if __name__ == '__main__':
    print("=" * 90)
    print("PHASE 0 VIABILITY SPIKE -- union share of decomposition-based NFP")
    print("=" * 90 + "\n")
    sanity_checks()
    cases = build_cases()
    sg = run(cases, union_geos, "GEOS (shapely unary_union)")
    if HAVE_CLIPPER:
        sc = run(cases, union_clipper2, "Clipper2 (pyclipr, batched NonZero)")
