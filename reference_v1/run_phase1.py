"""
PHASE 1 RUNNER -- running prototype, end to end.

  1. correctness gates   (cross-backend + independent oracle, both directions)
  2. timing, BOTH regimes reported separately (cold / amortised)
  3. SVG render of every instance for visual inspection

Run:  python3 run_phase1.py
"""

import time
import statistics
from shapely.geometry import Polygon, MultiPolygon

import instances
from geom import reflex_count, reflect
from backends import (make_backends, oracle_agreement, oracle_false_positive)

REPS = 5


# ------------------------------------------------------------ timing

def time_backend(be, A, B, reps=REPS):
    """Returns (cold_s, amortised_s, stats).

    cold      = prepare(A) + prepare(-B) + compute
    amortised = compute only; decompositions cached, as they are in a real
                nesting run where each part is decomposed once and reused
                across every pair and every rotation.
    """
    cold_best = amort_best = None
    st = {}
    for _ in range(reps):
        t0 = time.perf_counter()
        Ap = be.prepare(A)
        Bp = be.prepare(B, reflected=True)
        t_prep = time.perf_counter() - t0

        t0 = time.perf_counter()
        geom = be.compute(Ap, Bp)
        t_comp = time.perf_counter() - t0

        if cold_best is None or t_prep + t_comp < cold_best:
            cold_best = t_prep + t_comp
            amort_best = t_comp
            st = dict(be.last)
            st['prepare'] = t_prep
    return cold_best, amort_best, st, geom


# ------------------------------------------------------------ gates

def run_gates(cases):
    print("=" * 100)
    print("CORRECTNESS GATES")
    print("=" * 100)
    print("  exact    : two different DECOMPOSITIONS through the same union engine.")
    print("             Both are exact identities on integer input, so this must")
    print("             be bit-identical. Any nonzero value is a decomposition bug.")
    print("  quantum  : Clipper2 (int grid) vs GEOS (double). Union boundary")
    print("             intersections are irrational, so disagreement here is")
    print("             quantization at scale S and is bounded, not eliminated.")
    print("  oracle-in : overlap-producing translations the NFP contains (no false negatives)")
    print("  oracle-out: NFP interior points that genuinely overlap  (no false positives)")
    print()
    EXACT_TOL, QUANT_TOL = 1e-12, 1e-5
    bes = make_backends()
    by_name = {b.name: b for b in bes}
    all_ok = True

    print(f"{'instance':<26}{'exact':>12}{'quantum':>12}{'oracle-in':>12}"
          f"{'oracle-out':>12}{'holes':>7}{'verdict':>10}")
    print("-" * 100)

    for name, A, B in cases:
        g = {}
        for be in bes:
            g[be.name] = be.compute(be.prepare(A), be.prepare(B, reflected=True))

        base = g["decomp+Clipper2"]
        ex = base.symmetric_difference(g["triang+Clipper2"]).area / base.area
        qu = base.symmetric_difference(g["decomp+GEOS"]).area / base.area

        cov, _ = oracle_agreement(base, A, B, res=60)
        fp, _ = oracle_false_positive(base, A, B, res=60)

        gg = base if isinstance(base, MultiPolygon) else MultiPolygon([base])
        holes = sum(len(p.interiors) for p in gg.geoms)

        ok = ex < EXACT_TOL and qu < QUANT_TOL and cov > 0.995 and fp > 0.995
        all_ok &= ok
        print(f"{name:<26}{ex:>12.1e}{qu:>12.1e}{cov*100:>11.1f}%"
              f"{fp*100:>11.1f}%{holes:>7}{'PASS' if ok else 'FAIL':>10}")

    print("-" * 100)
    print(f"gate status: {'ALL PASS' if all_ok else 'FAILURES PRESENT'}\n")
    return all_ok


# ------------------------------------------------------------ timing table

def run_timing(cases):
    print("=" * 100)
    print("TIMING -- both regimes reported separately")
    print("=" * 100)
    bes = make_backends()

    for be in bes:
        print(f"\nbackend: {be.name}")
        print("-" * 100)
        print(f"{'instance':<26}{'m':>4}{'n':>4}{'pairs':>7}{'edges':>7}"
              f"{'prep ms':>10}{'mink ms':>9}{'union ms':>10}"
              f"{'COLD ms':>10}{'AMORT ms':>10}")
        print("-" * 100)
        cold_tot = amort_tot = 0.0
        for name, A, B in cases:
            c, a, st, _ = time_backend(be, A, B)
            cold_tot += c
            amort_tot += a
            print(f"{name:<26}{st['m']:>4}{st['n']:>4}{st['pairs']:>7}"
                  f"{st['edges']:>7}{st['prepare']*1000:>10.2f}"
                  f"{st['minkowski']*1000:>9.2f}{st['union']*1000:>10.2f}"
                  f"{c*1000:>10.2f}{a*1000:>10.2f}")
        print("-" * 100)
        print(f"{'TOTAL':<26}{'':>22}{'':>29}"
              f"{cold_tot*1000:>10.2f}{amort_tot*1000:>10.2f}")

    print("\nnote: amortised excludes decomposition, which is paid once per part")
    print("      and reused across every pair and rotation in a real nesting run.\n")


# ------------------------------------------------------------ svg

def _ring_path(coords, ox, oy, sc, h):
    return " ".join(
        f"{'M' if i == 0 else 'L'}{(x-ox)*sc:.1f},{h-(y-oy)*sc:.1f}"
        for i, (x, y) in enumerate(coords)) + " Z"


def render_svg(cases, path="phase1_nfp.svg"):
    W, H, PAD = 420, 340, 18
    rows = []
    for name, A, B in cases:
        be = make_backends()[0]
        Ap, Bp = be.prepare(A), be.prepare(B, reflected=True)
        nfp = be.compute(Ap, Bp)

        ga, gnfp = Polygon(A), nfp
        xmin = min(ga.bounds[0], gnfp.bounds[0])
        ymin = min(ga.bounds[1], gnfp.bounds[1])
        xmax = max(ga.bounds[2], gnfp.bounds[2])
        ymax = max(ga.bounds[3], gnfp.bounds[3])
        sc = min((W - 2*PAD) / (xmax - xmin), (H - 2*PAD) / (ymax - ymin))
        ox, oy = xmin - PAD/sc, ymin - PAD/sc

        gg = gnfp if isinstance(gnfp, MultiPolygon) else MultiPolygon([gnfp])
        d = []
        for p in gg.geoms:
            d.append(_ring_path(list(p.exterior.coords), ox, oy, sc, H))
            for r in p.interiors:
                d.append(_ring_path(list(r.coords), ox, oy, sc, H))
        nfp_d = " ".join(d)

        pieces_d = " ".join(_ring_path(list(Polygon(pc).exterior.coords),
                                       ox, oy, sc, H) for pc in Ap)
        a_d = _ring_path(list(ga.exterior.coords), ox, oy, sc, H)

        rows.append(f'''<g>
  <rect width="{W}" height="{H}" fill="#fbfbfd" stroke="#d8d8e0"/>
  <path d="{nfp_d}" fill="#4f7cff" fill-rule="evenodd" fill-opacity="0.16"
        stroke="#2b4fd0" stroke-width="1.6"/>
  <path d="{pieces_d}" fill="none" stroke="#c94f7c" stroke-width="0.7"
        stroke-dasharray="3 2"/>
  <path d="{a_d}" fill="#1a1a2e" fill-opacity="0.14" stroke="#1a1a2e"
        stroke-width="1.4"/>
  <text x="10" y="18" font-family="monospace" font-size="12"
        fill="#1a1a2e">{name}</text>
</g>''')

    cols = 2
    parts = []
    for i, r in enumerate(rows):
        parts.append(f'<g transform="translate({(i%cols)*(W+14)},'
                     f'{(i//cols)*(H+14)})">{r}</g>')
    total_h = ((len(rows)+cols-1)//cols) * (H+14)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" '
           f'width="{cols*(W+14)}" height="{total_h}" '
           f'viewBox="0 0 {cols*(W+14)} {total_h}">'
           f'<rect width="100%" height="100%" fill="white"/>'
           + "".join(parts) +
           '</svg>')
    with open(path, "w") as f:
        f.write(svg)
    return path


if __name__ == '__main__':
    cases = instances.load_all()
    print("\ninstance summary")
    print("-" * 48)
    print(f"{'instance':<28}{'N_A':>5}{'r_A':>5}{'N_B':>5}{'r_B':>5}")
    for name, A, B in cases:
        print(f"{name:<28}{len(A):>5}{reflex_count(A):>5}"
              f"{len(B):>5}{reflex_count(B):>5}")
    print()

    ok = run_gates(cases)
    run_timing(cases)
    p = render_svg(cases)
    print(f"rendered: {p}")
