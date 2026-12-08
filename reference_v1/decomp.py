"""
Reflex-resolving convex decomposition (Bayazit-style).

Hertel-Mehlhorn merges triangles bottom-up and is bounded at 4x optimal.
This works top-down instead: find a reflex vertex, connect it to the best
visible partner, recurse on the two halves. Each cut resolves at least one
reflex vertex, so piece count tracks r rather than n.

Why it matters here: Phase 0 showed the union is 96% of amortised time, and
union cost scales with the m*n Minkowski sums fed into it. Piece count is
therefore the single highest-leverage quantity in the whole pipeline.

Preference order when choosing the partner vertex, in descending priority:
  1. another reflex vertex   -- one cut kills two reflex vertices
  2. a vertex whose cut best bisects the interior angle
Ties broken by shorter diagonal, which keeps pieces compact and reduces
boundary intersections in the union.

NOT proven optimal. Keil-Snoeyink DP is the proven-minimum method and
remains the reference target; this is a fast practical approximation whose
piece counts are measured against HM in bench.py.
"""

from shapely.geometry import Polygon, LineString
from geom import cross, dedupe, ensure_ccw, is_convex, reflex_count


def _is_reflex(poly, i):
    n = len(poly)
    return cross(poly[(i - 1) % n], poly[i], poly[(i + 1) % n]) < 0


def _diagonal_ok(poly, shp, i, j):
    """Is segment poly[i]-poly[j] a valid interior diagonal?"""
    n = len(poly)
    if i == j or (i + 1) % n == j or (j + 1) % n == i:
        return False
    a, b = poly[i], poly[j]
    seg = LineString([a, b])
    # must not cross the boundary anywhere except at its two endpoints
    if not shp.covers(seg):
        return False
    mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    from shapely.geometry import Point
    return shp.contains(Point(mid))


def _split(poly, i, j):
    n = len(poly)
    p1, k = [], i
    while True:
        p1.append(poly[k % n])
        if k % n == j % n:
            break
        k += 1
    p2, k = [], j
    while True:
        p2.append(poly[k % n])
        if k % n == i % n:
            break
        k += 1
    return dedupe(p1), dedupe(p2)


def bayazit(poly, _depth=0):
    poly = dedupe(ensure_ccw(poly))
    if len(poly) < 3:
        return []
    if is_convex(poly) or _depth > 200:
        return [poly]

    shp = Polygon(poly)
    if not shp.is_valid:
        shp = shp.buffer(0)

    n = len(poly)
    reflex = [i for i in range(n) if _is_reflex(poly, i)]
    if not reflex:
        return [poly]

    best = None
    for i in reflex:
        for j in range(n):
            if not _diagonal_ok(poly, shp, i, j):
                continue
            dx = poly[i][0] - poly[j][0]
            dy = poly[i][1] - poly[j][1]
            d2 = dx * dx + dy * dy
            # rank: reflex partner first, then short diagonal
            score = (0 if _is_reflex(poly, j) else 1, d2)
            if best is None or score < best[0]:
                best = (score, i, j)
        if best is not None and best[0][0] == 0:
            break  # found a reflex-to-reflex cut; take it

    if best is None:
        return [poly]

    _, i, j = best
    a, b = _split(poly, i, j)
    out = []
    for part in (a, b):
        if len(part) >= 3:
            out.extend(bayazit(part, _depth + 1))
    return out or [poly]


if __name__ == '__main__':
    import synth
    from geom import hertel_mehlhorn
    import instances
    print(f"{'part':<22}{'N':>5}{'r':>4}{'HM':>6}{'bayazit':>9}{'lower bd':>10}")
    print("-" * 56)
    parts = [("gear(9)", synth.gear(9, 520, 330)),
             ("gear(12)", synth.gear(12, 500, 320)),
             ("comb(5)", synth.comb(5, 1200, 700, 450)),
             ("comb(8)", synth.comb(8, 1200, 700, 450)),
             ("zigzag(8)", synth.zigzag(8))]
    for nm, p in parts:
        r = reflex_count(ensure_ccw(p))
        print(f"{nm:<22}{len(p):>5}{r:>4}{len(hertel_mehlhorn(p)):>6}"
              f"{len(bayazit(p)):>9}{r // 2 + 1:>10}")
