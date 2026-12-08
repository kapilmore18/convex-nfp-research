"""
Phase 0 spike: core geometry primitives.

THROWAWAY CODE. Purpose is to measure the *ratio* of stage times, not
absolute performance. Python constant factors are irrelevant to that ratio
so long as every stage pays them equally -- see spike.py for the caveat.

All coordinates are integers (fixed-point). The convex-convex Minkowski sum
is therefore EXACT: integer + integer = integer, no rounding anywhere.
"""

Point = tuple  # (int, int)


# ---------------------------------------------------------------- basics

def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def signed_area2(poly):
    s = 0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s


def ensure_ccw(poly):
    return poly if signed_area2(poly) > 0 else poly[::-1]


def dedupe(poly):
    """Drop repeated points and collinear runs."""
    out = []
    for p in poly:
        if not out or out[-1] != p:
            out.append(p)
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()
    if len(out) < 3:
        return out
    res = []
    n = len(out)
    for i in range(n):
        a, b, c = out[i - 1], out[i], out[(i + 1) % n]
        if cross(a, b, c) != 0:
            res.append(b)
    return res if len(res) >= 3 else out


def is_convex(poly):
    n = len(poly)
    if n < 3:
        return False
    sign = 0
    for i in range(n):
        c = cross(poly[i - 1], poly[i], poly[(i + 1) % n])
        if c != 0:
            if sign == 0:
                sign = 1 if c > 0 else -1
            elif (c > 0) != (sign > 0):
                return False
    return True


def reflex_count(poly):
    """Number of reflex vertices (assumes CCW)."""
    n = len(poly)
    return sum(1 for i in range(n)
               if cross(poly[i - 1], poly[i], poly[(i + 1) % n]) < 0)


def reflect(poly):
    """-B.  NFP(A,B) = A (+) (-B).

    Negation about the origin is a 180-degree ROTATION, so it already
    preserves vertex orientation. Reversing as well would flip CCW to CW
    and silently corrupt every downstream Minkowski sum -- ensure_ccw is
    kept as a defensive net, not as the fix.
    """
    return ensure_ccw([(-x, -y) for x, y in poly])


# ---------------------------------------------------- ear clip triangulation

def _point_in_tri(p, a, b, c):
    d1 = cross(a, b, p)
    d2 = cross(b, c, p)
    d3 = cross(c, a, p)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    return not (has_neg and has_pos)


def ear_clip(poly):
    """O(n^2) ear clipping. Input: CCW simple polygon. Output: list of triangles."""
    verts = list(poly)
    tris = []
    guard = 0
    while len(verts) > 3:
        guard += 1
        if guard > 5 * len(poly) + 100:
            break  # degenerate input; bail rather than spin
        n = len(verts)
        clipped = False
        for i in range(n):
            a, b, c = verts[i - 1], verts[i], verts[(i + 1) % n]
            if cross(a, b, c) <= 0:
                continue  # reflex or collinear -> not an ear tip
            bad = False
            for j in range(n):
                if verts[j] in (a, b, c):
                    continue
                if _point_in_tri(verts[j], a, b, c):
                    bad = True
                    break
            if bad:
                continue
            tris.append([a, b, c])
            verts.pop(i)
            clipped = True
            break
        if not clipped:
            break
    if len(verts) == 3:
        tris.append(list(verts))
    return tris


# ------------------------------------------- Hertel-Mehlhorn convex decomp

def _shared_edge(P, Q):
    """Return (i, j) with P[i]->P[i+1] == Q[j+1]->Q[j], else None."""
    ep = {}
    for i in range(len(P)):
        ep[(P[i], P[(i + 1) % len(P)])] = i
    for j in range(len(Q)):
        key = (Q[(j + 1) % len(Q)], Q[j])
        if key in ep:
            return ep[key], j
    return None


def _merge_across(P, Q, i, j):
    """Merge P and Q across shared edge P[i]->P[i+1] == Q[j+1]->Q[j]."""
    lp, lq = len(P), len(Q)
    merged = [P[k % lp] for k in range(0, i + 1)]
    merged += [Q[(j + 2 + k) % lq] for k in range(lq - 2)]
    merged += [P[k % lp] for k in range(i + 1, lp)]
    return dedupe(merged)


def hertel_mehlhorn(poly):
    """Triangulate, then greedily merge adjacent pieces while they stay convex.

    Yields <= 4x the optimal number of convex pieces (Hertel & Mehlhorn 1983).
    Phase 2 replaces this with Keil-Snoeyink optimal DP -- see plan.
    """
    poly = dedupe(ensure_ccw(poly))
    if is_convex(poly):
        return [poly]
    pieces = [dedupe(t) for t in ear_clip(poly)]
    pieces = [p for p in pieces if len(p) >= 3]

    merged_any = True
    while merged_any:
        merged_any = False
        for a in range(len(pieces)):
            if pieces[a] is None:
                continue
            for b in range(a + 1, len(pieces)):
                if pieces[b] is None:
                    continue
                se = _shared_edge(pieces[a], pieces[b])
                if se is None:
                    continue
                cand = _merge_across(pieces[a], pieces[b], se[0], se[1])
                if len(cand) >= 3 and is_convex(cand):
                    pieces[a] = cand
                    pieces[b] = None
                    merged_any = True
                    break
            if merged_any:
                break
        pieces = [p for p in pieces if p is not None]
    return pieces


# ------------------------------------------- exact convex Minkowski sum

def minkowski_convex(P, Q):
    """Minkowski sum of two CCW convex polygons by angular edge merge.

    O(|P| + |Q|). No intersections computed, no clipping library, and on
    integer input the result is EXACT.
    """
    if len(P) < 3 or len(Q) < 3:
        return []
    # Orientation is a precondition, not an assumption. Enforcing it here
    # costs O(n) and closes an entire class of silent-corruption bugs.
    P = ensure_ccw(P)
    Q = ensure_ccw(Q)
    i0 = min(range(len(P)), key=lambda k: (P[k][1], P[k][0]))
    j0 = min(range(len(Q)), key=lambda k: (Q[k][1], Q[k][0]))
    A = P[i0:] + P[:i0]
    B = Q[j0:] + Q[:j0]
    A = A + [A[0], A[1]]
    B = B + [B[0], B[1]]

    res = []
    i = j = 0
    na, nb = len(P), len(Q)
    while i < na or j < nb:
        res.append((A[i][0] + B[j][0], A[i][1] + B[j][1]))
        # Exhausted-list cases MUST advance, or the merge spins forever
        # allocating: with i >= na and c > 0 neither index would move.
        if j >= nb:
            i += 1
            continue
        if i >= na:
            j += 1
            continue
        c = cross((0, 0),
                  (A[i + 1][0] - A[i][0], A[i + 1][1] - A[i][1]),
                  (B[j + 1][0] - B[j][0], B[j + 1][1] - B[j][1]))
        if c > 0:
            i += 1
        elif c < 0:
            j += 1
        else:
            i += 1
            j += 1
    return dedupe(res)


# ==================================================================
# Phase 2 additions: pruning support, rotation, near-optimal decomp
# ==================================================================

def bbox(poly):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def bbox_contains(outer, inner):
    return (outer[0] <= inner[0] and outer[1] <= inner[1]
            and outer[2] >= inner[2] and outer[3] >= inner[3])


def convex_contains(P, Q):
    """True if convex CCW polygon P contains convex polygon Q (inclusive)."""
    n = len(P)
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]
        for q in Q:
            if cross(a, b, q) < 0:
                return False
    return True


def canonical_key(poly):
    """Rotation-invariant key for exact duplicate detection."""
    n = len(poly)
    k = min(range(n), key=lambda i: poly[i])
    return tuple(poly[k:] + poly[:k])


def rotate90(poly, times=1):
    """Exact integer rotation by multiples of 90 degrees. No rounding."""
    out = list(poly)
    for _ in range(times % 4):
        out = [(-y, x) for x, y in out]
    return ensure_ccw(out)


def hm_best_of(poly, restarts=6):
    """Hertel-Mehlhorn with randomised merge ordering, best of k restarts.

    HM's piece count depends on the order diagonals are considered. Trying
    several orders and keeping the smallest result costs nothing at runtime
    (decomposition is amortised) and reliably lands at or near the optimum
    on the parts we test. This is a HEURISTIC stand-in for Keil-Snoeyink
    optimal DP -- it is not proven optimal, only measured better than plain
    HM. Labelled honestly for that reason.
    """
    import random
    poly = dedupe(ensure_ccw(poly))
    if is_convex(poly):
        return [poly]
    best = None
    for seed in range(restarts):
        rng = random.Random(seed)
        pieces = [dedupe(t) for t in ear_clip(poly)]
        pieces = [p for p in pieces if len(p) >= 3]
        changed = True
        while changed:
            changed = False
            idx = list(range(len(pieces)))
            rng.shuffle(idx)
            for a in idx:
                if pieces[a] is None:
                    continue
                for b in range(len(pieces)):
                    if b == a or pieces[b] is None:
                        continue
                    se = _shared_edge(pieces[a], pieces[b])
                    if se is None:
                        continue
                    cand = _merge_across(pieces[a], pieces[b], se[0], se[1])
                    if len(cand) >= 3 and is_convex(cand):
                        pieces[a] = cand
                        pieces[b] = None
                        changed = True
                        break
                if changed:
                    break
            pieces = [p for p in pieces if p is not None]
        if best is None or len(pieces) < len(best):
            best = pieces
    return best
