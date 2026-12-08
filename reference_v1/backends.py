"""
Phase 1: the NFPBackend interface + an INDEPENDENT correctness oracle.

Every arm of the project implements compute(A, B) -> shapely geometry, so
the FFT arm, libnfporb, CGAL and this decomposition arm are all measured
and validated the same way. Backends here:

  DecompClipper2   decomposition + Clipper2 batched union   <- production path
  DecompGeos       same, GEOS union                          <- cross-check
  TriangClipper2   TRIANGULATION only, no Hertel-Mehlhorn merging

TriangClipper2 exists to be a correctness oracle, not a competitor. It runs
a different decomposition through the same identity, so if HM merging ever
produces a bad piece the two disagree immediately. It is also a useful
upper bound on m*n.

SampleOracle is fully independent of the Minkowski identity: it tests
directly whether B translated by t overlaps A. Slow and low-resolution, but
it shares no code path with the thing it checks, which is the entire point.
"""

import time
import pyclipr
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

from geom import (hertel_mehlhorn, ear_clip, minkowski_convex, reflect,
                  dedupe, ensure_ccw)


def _to_shapely(paths):
    """Clipper2 path list -> shapely geometry, honouring holes by area sign."""
    polys = [Polygon(p) for p in paths if len(p) >= 3]
    polys = [p if p.is_valid else p.buffer(0) for p in polys]
    return unary_union(polys) if polys else Polygon()


def _clipper_union(sums):
    pc = pyclipr.Clipper()
    pc.scaleFactor = 1
    pc.addPaths([[list(v) for v in s] for s in sums], pyclipr.Subject)
    return pc.execute(pyclipr.Union, pyclipr.FillRule.NonZero)


def _geos_union(sums):
    gs = []
    for s in sums:
        if len(s) < 3:
            continue
        g = Polygon(s)
        if not g.is_valid:
            g = g.buffer(0)
        if not g.is_empty:
            gs.append(g)
    return unary_union(gs)


# ------------------------------------------------------------ backends

class NFPBackend:
    name = "abstract"

    def prepare(self, poly):
        """Per-part work that amortises across the P^2 x R matrix."""
        return poly

    def compute(self, prepA, prepB):
        raise NotImplementedError


class DecompBackend(NFPBackend):
    """NFP(A,B) = union_ij ( A_i (+) (-B_j) ).  Exact identity."""

    def __init__(self, decomposer, union_fn, name):
        self.decomposer = decomposer
        self.union_fn = union_fn
        self.name = name
        self.last = {}

    def prepare(self, poly, reflected=False):
        p = reflect(poly) if reflected else poly
        return self.decomposer(p)

    def compute(self, Ap, Bp):
        t0 = time.perf_counter()
        sums = []
        for a in Ap:
            for b in Bp:
                s = minkowski_convex(a, b)
                if len(s) >= 3:
                    sums.append(s)
        t_m = time.perf_counter() - t0

        t0 = time.perf_counter()
        raw = self.union_fn(sums)
        t_u = time.perf_counter() - t0

        self.last = dict(minkowski=t_m, union=t_u, pairs=len(sums),
                         edges=sum(len(s) for s in sums),
                         m=len(Ap), n=len(Bp))
        return _to_shapely(raw) if isinstance(raw, list) else raw


def _triangulate(poly):
    return [dedupe(t) for t in ear_clip(dedupe(ensure_ccw(poly)))
            if len(dedupe(t)) >= 3]


def make_backends():
    return [
        DecompBackend(hertel_mehlhorn, _clipper_union, "decomp+Clipper2"),
        DecompBackend(hertel_mehlhorn, _geos_union,    "decomp+GEOS"),
        DecompBackend(_triangulate,    _clipper_union, "triang+Clipper2"),
    ]


# ------------------------------------------------------------ oracle

def sample_oracle(A, B, res=90):
    """Independent ground truth by direct overlap testing.

    t is in the NFP  <=>  interior(A) intersects interior(B + t).
    Shares no code with the Minkowski path, so it catches identity bugs,
    decomposition bugs and union bugs alike. O(res^2) shapely ops -- slow,
    coarse, and only used as a gate.
    """
    ga, gb = Polygon(A), Polygon(B)
    axmin, aymin, axmax, aymax = ga.bounds
    bxmin, bymin, bxmax, bymax = gb.bounds
    lo_x, hi_x = axmin - (bxmax - bxmin), axmax
    lo_y, hi_y = aymin - (bymax - bymin), aymax
    lo_x -= bxmin; hi_x -= bxmin
    lo_y -= bymin; hi_y -= bymin

    from shapely.affinity import translate
    pts = []
    for i in range(res):
        for j in range(res):
            x = lo_x + (hi_x - lo_x) * i / (res - 1)
            y = lo_y + (hi_y - lo_y) * j / (res - 1)
            if ga.intersection(translate(gb, x, y)).area > 1e-9:
                pts.append((x, y))
    return pts, (lo_x, hi_x, lo_y, hi_y)


def oracle_agreement(nfp_geom, A, B, res=70, tol=1e-6):
    """Fraction of overlap-producing translations that the NFP contains.

    The NFP is the set of translations of B's reference point (here, B's own
    coordinate origin) that cause overlap with A, so an oracle sample t maps
    directly onto a point of the NFP. Should be 1.0. Points on the boundary
    are given a small tolerance since sampling lands on edges by chance.
    """
    from shapely.geometry import Point
    pts, _ = sample_oracle(A, B, res)
    if not pts:
        return 1.0, 0
    grown = nfp_geom.buffer(tol)
    hits = sum(1 for p in pts if grown.contains(Point(p)))
    return hits / len(pts), len(pts)


def oracle_false_positive(nfp_geom, A, B, res=70, tol=1e-6):
    """Fraction of NFP-interior samples that genuinely overlap.

    Catches the opposite error: an NFP that is too LARGE. This is the one
    that approximate convex decomposition would silently introduce, and the
    one that costs material utilisation in production.
    """
    from shapely.geometry import Point
    from shapely.affinity import translate
    ga, gb = Polygon(A), Polygon(B)
    if nfp_geom.is_empty:
        return 1.0, 0
    xmin, ymin, xmax, ymax = nfp_geom.bounds
    shrunk = nfp_geom.buffer(-tol)
    tested = good = 0
    for i in range(res):
        for j in range(res):
            x = xmin + (xmax - xmin) * i / (res - 1)
            y = ymin + (ymax - ymin) * j / (res - 1)
            if not shrunk.contains(Point(x, y)):
                continue
            tested += 1
            if ga.intersection(translate(gb, x, y)).area > 1e-9:
                good += 1
    return (good / tested if tested else 1.0), tested
