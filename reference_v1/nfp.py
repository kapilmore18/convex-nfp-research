"""
NFP ENGINE -- convex-decomposition arm, production path.

    NFP(A, B) = union over i,j of ( A_i (+) (-B_j) )

Exact identity. The engine's job is to feed the union stage as few and as
small polygons as possible, because Phase 0 measured the union at ~96% of
amortised time.

Optimisation ladder, all toggleable for ablation:

  L1  batched union      all m*n sums in ONE Clipper2 call, never accumulated
                         pairwise. Non-negotiable; sequential union is
                         asymptotically worse.
  L2  piece-pair pruning drop any sum wholly contained in another. Cannot
                         change the union by definition of union.
  L4  dedup              identical sums collapse. Sheet-metal parts repeat
                         slots and tabs constantly, so this fires often.
  L5  rotation reuse     decompose once, rotate the PIECES. Shared vertices
                         round identically, so the partition stays exact.
  L6  piece-sum cache    convex sums keyed by piece identity, reused across
                         every part pair in the matrix regime.

Correctness note on L2: containment pruning is safe for the OUTER boundary
and for holes alike, because dropping a subset of a union never changes the
union. It is not the same as the (unproven, not implemented) visibility
pruning discussed in the plan.
"""

import time
import pyclipr
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

from geom import (minkowski_convex, reflect, rotate90, bbox, bbox_contains,
                  convex_contains, canonical_key, hertel_mehlhorn, ear_clip,
                  dedupe, ensure_ccw, is_convex)
from decomp import bayazit

DECOMPOSERS = {
    'triangulate': lambda p: [d for t in ear_clip(dedupe(ensure_ccw(p)))
                              if len(d := dedupe(t)) >= 3],
    'hm':          hertel_mehlhorn,
    'bayazit':     bayazit,
}


class Part:
    """A decomposed part. Decomposition is paid ONCE and reused for every
    pair and every rotation it appears in."""

    __slots__ = ('poly', 'pieces', '_rot', 'pid')
    _next = [0]

    def __init__(self, poly, decomposer='bayazit'):
        self.poly = dedupe(ensure_ccw(poly))
        self.pieces = DECOMPOSERS[decomposer](self.poly)
        self._rot = {0: self.pieces}
        self.pid = Part._next[0]
        Part._next[0] += 1

    def at_rotation(self, quarter_turns):
        """L5: rotate the pieces, not the part. Exact for multiples of 90.

        Vertices shared between adjacent pieces have identical coordinates,
        so they transform identically and the partition stays an exact
        cover with no slivers. Convexity is re-verified rather than assumed.
        """
        q = quarter_turns % 4
        if q in self._rot:
            return self._rot[q]
        rot = [ensure_ccw(rotate90(p, q)) for p in self.pieces]
        if not all(is_convex(p) for p in rot):
            rot = DECOMPOSERS['bayazit'](rotate90(self.poly, q))
        self._rot[q] = rot
        return rot


def _prune_contained(sums):
    """L2. Sort by area descending, keep a sum only if no already-kept sum
    contains it. Bounding boxes prefilter the expensive test."""
    if len(sums) < 2:
        return sums, 0
    ann = []
    for s in sums:
        bb = bbox(s)
        ann.append((abs(_area2(s)), bb, s))
    ann.sort(key=lambda t: -t[0])
    kept = []
    for a, bb, s in ann:
        covered = False
        for ka, kbb, ks in kept:
            if ka < a:
                break
            if bbox_contains(kbb, bb) and convex_contains(ks, s):
                covered = True
                break
        if not covered:
            kept.append((a, bb, s))
    return [k[2] for k in kept], len(sums) - len(kept)


def _area2(poly):
    s = 0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s


def _union_clipper(sums):
    if not sums:
        return []
    pc = pyclipr.Clipper()
    pc.scaleFactor = 1
    pc.addPaths([[list(v) for v in s] for s in sums], pyclipr.Subject)
    return pc.execute(pyclipr.Union, pyclipr.FillRule.NonZero)


def _union_geos(sums):
    gs = []
    for s in sums:
        if len(s) < 3:
            continue
        g = Polygon(s)
        if not g.is_valid:
            g = g.buffer(0)
        if not g.is_empty:
            gs.append(g)
    return unary_union(gs) if gs else Polygon()


def _to_shapely(raw):
    if not isinstance(raw, list):
        return raw
    ps = [Polygon(p) for p in raw if len(p) >= 3]
    ps = [p if p.is_valid else p.buffer(0) for p in ps]
    return unary_union(ps) if ps else Polygon()


class NFPEngine:
    def __init__(self, decomposer='bayazit', union='clipper2',
                 dedup=False, prune=False, cache=False):
        # Defaults are the MEASURED-BEST configuration, not the most
        # featureful one. dedup and prune are off by default because on this
        # instance set their Python-side cost exceeds the union time they
        # save -- see bench.py section 2. Both are kept and both are
        # correctness-neutral; they become candidates again in C++, where
        # the union stage stops being 40x cheaper than the filter that
        # feeds it. Turning a measured loss on by default would be
        # optimising for the appearance of optimisation.
        self.decomposer = decomposer
        self.union_fn = _union_clipper if union == 'clipper2' else _union_geos
        self.union_name = union
        self.dedup = dedup
        self.prune = prune
        self.cache = cache
        self._sum_cache = {}
        self.stats = {}

    # -------------------------------------------------- amortised stage
    def prepare(self, poly):
        return Part(poly, self.decomposer)

    # -------------------------------------------------- hot path
    def nfp(self, partA, partB, rotA=0, rotB=0):
        t0 = time.perf_counter()
        Ap = partA.at_rotation(rotA)
        Bp = [reflect(p) for p in partB.at_rotation(rotB)]

        sums, hits = [], 0
        for ia, a in enumerate(Ap):
            for ib, b in enumerate(Bp):
                key = (partA.pid, rotA, ia, partB.pid, rotB, ib)
                if self.cache and key in self._sum_cache:
                    s = self._sum_cache[key]
                    hits += 1
                else:
                    s = minkowski_convex(a, b)
                    if self.cache:
                        self._sum_cache[key] = s
                if len(s) >= 3:
                    sums.append(s)
        raw_pairs = len(sums)
        t_mink = time.perf_counter() - t0

        t0 = time.perf_counter()
        n_dedup = 0
        if self.dedup:
            seen, out = set(), []
            for s in sums:
                k = canonical_key(s)
                if k not in seen:
                    seen.add(k)
                    out.append(s)
            n_dedup = len(sums) - len(out)
            sums = out
        n_pruned = 0
        if self.prune:
            sums, n_pruned = _prune_contained(sums)
        t_filter = time.perf_counter() - t0

        t0 = time.perf_counter()
        raw = self.union_fn(sums)
        t_union = time.perf_counter() - t0

        self.stats = dict(
            m=len(Ap), n=len(Bp), raw_pairs=raw_pairs,
            fed=len(sums), deduped=n_dedup, pruned=n_pruned,
            cache_hits=hits,
            edges=sum(len(s) for s in sums),
            t_minkowski=t_mink, t_filter=t_filter, t_union=t_union,
            t_total=t_mink + t_filter + t_union)
        return _to_shapely(raw)

    def reset_cache(self):
        self._sum_cache.clear()
