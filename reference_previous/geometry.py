"""Integer predicates, checked partitions and prepared convex sums.

Based on the supplied V1 approach, with no geometry repair or raster approximation.
Python integers are arbitrary precision. GEOS is used only for validation/union.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from time import perf_counter

from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.validation import explain_validity


class GeometryError(ValueError):
    pass


class WorkLimit(GeometryError):
    pass


class Budget:
    """Cooperative limit, not an interrupt of a running native GEOS/Clipper call."""
    def __init__(self, seconds=6.0):
        self.deadline = perf_counter() + seconds

    def check(self):
        if perf_counter() > self.deadline:
            raise WorkLimit("This request exceeded the demo work budget. Reduce vertices or choose a simpler decomposition.")


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def area2(p):
    return sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(p, p[1:]+p[:1]))


def clean(p):
    """Remove only redundant points, never a collinear reversal/backtrack."""
    q = []
    for xy in p:
        xy = tuple(xy)
        if not q or xy != q[-1]:
            q.append(xy)
    if len(q) > 1 and q[-1] == q[0]:
        q.pop()
    while len(q) >= 3:
        out = []
        for i, b in enumerate(q):
            a, c = q[i-1], q[(i+1) % len(q)]
            between = (b[0]-a[0])*(b[0]-c[0]) + (b[1]-a[1])*(b[1]-c[1]) <= 0
            if cross(a, b, c) != 0 or not between:
                out.append(b)
        if len(out) == len(q):
            return q
        q = out
    return q


def ccw(p):
    return list(p) if area2(p) > 0 else list(reversed(p))


def convex(p):
    return len(p) >= 3 and area2(p) > 0 and all(cross(p[i-1],p[i],p[(i+1)%len(p)]) >= 0 for i in range(len(p)))


def reflex_count(p):
    return sum(cross(p[i-1],p[i],p[(i+1)%len(p)]) < 0 for i in range(len(p)))


def rotate_point(p, q):
    x, y = p
    return ((x,y),(-y,x),(-x,-y),(y,-x))[q % 4]


def rotate(p, q):
    return [rotate_point(v, q) for v in p]


def canonical(p):
    k = min(range(len(p)), key=p.__getitem__)
    return tuple(p[k:]+p[:k])


def normalize(raw, scale, label, max_vertices=128):
    if not isinstance(raw, list) or not 3 <= len(raw) <= max_vertices+1:
        raise GeometryError(f"{label}: supply a simple polygon with 3–{max_vertices} vertices.")
    pts = []
    for xy in raw:
        if not isinstance(xy, (list, tuple)) or len(xy) != 2:
            raise GeometryError(f"{label}: every vertex must be [x, y]; input holes are not supported.")
        if any(isinstance(v, bool) or not isinstance(v, (int,float)) for v in xy):
            raise GeometryError(f"{label}: coordinates must be finite numbers.")
        x, y = map(float, xy)
        if not math.isfinite(x) or not math.isfinite(y):
            raise GeometryError(f"{label}: coordinates must be finite numbers.")
        if max(abs(x),abs(y))*scale > 10**12:
            raise GeometryError(f"{label}: coordinates × grid scale must not exceed 10^12.")
        pts.append((x,y))
    if pts[0] == pts[-1]:
        pts.pop()
    if not 3 <= len(pts) <= max_vertices:
        raise GeometryError(f"{label}: supply 3–{max_vertices} vertices.")
    shape = Polygon(pts)
    if shape.is_empty or not shape.is_valid or shape.area <= 0:
        raise GeometryError(f"{label}: invalid polygon ({explain_validity(shape)}). Crossed edges are not repaired silently.")
    grid = [(round(x*scale),round(y*scale)) for x,y in pts]
    movement = max(math.hypot(x-ix/scale,y-iy/scale) for (x,y),(ix,iy) in zip(pts,grid))
    grid = ccw(clean(grid))
    if len(grid) < 3 or not area2(grid):
        raise GeometryError(f"{label}: the polygon collapsed on this grid. Increase grid scale.")
    g = Polygon(grid)
    if not g.is_valid:
        raise GeometryError(f"{label}: quantization makes this polygon invalid ({explain_validity(g)}). Increase grid scale.")
    ordered = canonical(grid)
    anchor = ordered[0]
    local = tuple((x-anchor[0],y-anchor[1]) for x,y in ordered)
    return local, anchor, movement


def point_in_triangle(p, a, b, c):
    return cross(a,b,p) >= 0 and cross(b,c,p) >= 0 and cross(c,a,p) >= 0


def triangulate(poly, budget=None):
    """Linked-ring ear clipping; only non-convex vertices can block an ear.

    Failure is explicit. It is never acceptable to return partial coverage.
    """
    p = list(poly)
    n = len(p)
    if n == 3:
        return [p]
    previous = [(i-1)%n for i in range(n)]
    following = [(i+1)%n for i in range(n)]
    active = set(range(n))
    blockers = set()

    def update(i):
        if cross(p[previous[i]],p[i],p[following[i]]) <= 0:
            blockers.add(i)
        else:
            blockers.discard(i)

    for i in range(n):
        update(i)
    out, remaining, cursor, skipped = [], n, 0, 0
    while remaining > 3:
        if budget:
            budget.check()
        left, right = previous[cursor], following[cursor]
        a,b,c = p[left],p[cursor],p[right]
        ok = cursor not in blockers
        if ok:
            xmin,xmax = min(a[0],b[0],c[0]),max(a[0],b[0],c[0])
            ymin,ymax = min(a[1],b[1],c[1]),max(a[1],b[1],c[1])
            for j in blockers:
                if j in (left,cursor,right):
                    continue
                q = p[j]
                if xmin <= q[0] <= xmax and ymin <= q[1] <= ymax and point_in_triangle(q,a,b,c):
                    ok = False
                    break
        if ok:
            out.append([a,b,c])
            active.remove(cursor)
            blockers.discard(cursor)
            following[left],previous[right] = right,left
            remaining -= 1
            update(left)
            update(right)
            skipped = 0
        else:
            skipped += 1
            if skipped >= remaining:
                raise GeometryError("Triangulation could not find a valid ear; no partial result was returned.")
        cursor = right
    last = [p[cursor],p[following[cursor]],p[following[following[cursor]]]]
    if area2(last) <= 0:
        raise GeometryError("Triangulation ended with a degenerate triangle.")
    out.append(last)
    if len(out) != n-2 or sum(area2(t) for t in out) != area2(p):
        raise GeometryError("Triangulation coverage check failed.")
    return out


def merge_boundary(p, q):
    """Cancel shared edges, retaining intermediate vertices for adjacency."""
    edges = {}
    for ring in (p,q):
        for a,b in zip(ring,ring[1:]+ring[:1]):
            if (b,a) in edges:
                del edges[(b,a)]
            else:
                edges[(a,b)] = True
    nxt = {}
    for a,b in edges:
        if a in nxt:
            return None
        nxt[a] = b
    if not nxt:
        return None
    start = min(nxt)
    v, out = start, []
    for _ in range(len(nxt)):
        out.append(v)
        v = nxt.get(v)
        if v is None:
            return None
        if v == start:
            break
    if v != start or len(out) != len(nxt) or not convex(out):
        return None
    if area2(out) != area2(p)+area2(q):
        return None
    return out


def hertel_mehlhorn(poly, budget=None):
    """HM-style greedy merging with an edge-adjacency queue (not CGAL)."""
    if convex(poly):
        return [list(poly)]
    parts = dict(enumerate(triangulate(poly,budget)))
    owner, queue = {}, deque()

    def add(pid):
        p = parts[pid]
        for a,b in zip(p,p[1:]+p[:1]):
            other = owner.get((b,a))
            if other is not None:
                queue.append((pid,other))
            owner[(a,b)] = pid

    def remove(pid):
        p = parts[pid]
        for a,b in zip(p,p[1:]+p[:1]):
            if owner.get((a,b)) == pid:
                del owner[(a,b)]

    for pid in list(parts):
        add(pid)
    next_id = len(parts)
    while queue:
        if budget:
            budget.check()
        a,b = queue.popleft()
        if a not in parts or b not in parts:
            continue
        merged = merge_boundary(parts[a],parts[b])
        if merged is None:
            continue
        remove(a)
        remove(b)
        del parts[a],parts[b]
        parts[next_id] = merged
        add(next_id)
        next_id += 1
    return [clean(p) for p in parts.values()]


def on_segment(a,b,p):
    return cross(a,b,p) == 0 and min(a[0],b[0]) <= p[0] <= max(a[0],b[0]) and min(a[1],b[1]) <= p[1] <= max(a[1],b[1])


def intersects(a,b,c,d):
    ab_c,ab_d,cd_a,cd_b = cross(a,b,c),cross(a,b,d),cross(c,d,a),cross(c,d,b)
    if (ab_c>0) != (ab_d>0) and ab_c and ab_d and (cd_a>0) != (cd_b>0) and cd_a and cd_b:
        return True
    return (ab_c==0 and on_segment(a,b,c)) or (ab_d==0 and on_segment(a,b,d)) or (cd_a==0 and on_segment(c,d,a)) or (cd_b==0 and on_segment(c,d,b))


def in_cone(p,i,j):
    a,b,c,d = p[i-1],p[i],p[(i+1)%len(p)],p[j]
    if cross(b,c,a) >= 0:
        return cross(b,d,a) > 0 and cross(d,b,c) > 0
    return not (cross(b,d,c) >= 0 and cross(d,b,a) >= 0)


def diagonal_clear(p,i,j):
    a,b = p[i],p[j]
    n = len(p)
    for k in range(n):
        end = (k+1)%n
        if k in (i,j) or end in (i,j):
            continue
        if intersects(a,b,p[k],p[end]):
            return False
    return True


def bayazit(poly, budget=None):
    """Checked reflex-split heuristic, preserving V1's algorithm family.

    Cheap exact cone tests rank candidate diagonals before expensive visibility.
    This is Bayazit-style, not a claim of implementing every Bayazit rule.
    """
    pending, out = [list(poly)], []
    while pending:
        if budget:
            budget.check()
        p = clean(pending.pop())
        if convex(p):
            out.append(p)
            continue
        n = len(p)
        reflex = [i for i in range(n) if cross(p[i-1],p[i],p[(i+1)%n]) < 0]
        candidates = []
        for i in reflex:
            if budget:
                budget.check()
            for j in range(n):
                if i == j or (i-j)%n in (1,n-1):
                    continue
                if not in_cone(p,i,j) or not in_cone(p,j,i):
                    continue
                fixes_i = cross(p[i-1],p[i],p[j]) >= 0 and cross(p[j],p[i],p[(i+1)%n]) >= 0
                fixes_j = j in reflex and cross(p[j-1],p[j],p[i]) >= 0 and cross(p[i],p[j],p[(j+1)%n]) >= 0
                distance = (p[i][0]-p[j][0])**2+(p[i][1]-p[j][1])**2
                candidates.append((-(int(fixes_i)+int(fixes_j)), distance, i,j))
        candidates.sort()
        chosen = None
        for _,__,i,j in candidates:
            if budget:
                budget.check()
            if diagonal_clear(p,i,j):
                chosen = sorted((i,j))
                break
        if chosen is None:
            # Explicit, checked triangulation is safe; returning p would not be.
            out.extend(triangulate(p,budget))
            continue
        i,j = chosen
        one,two = clean(p[i:j+1]),clean(p[j:]+p[:i+1])
        if len(one) < 3 or len(two) < 3 or area2(one)+area2(two) != area2(p):
            raise GeometryError("Reflex decomposition produced an invalid split.")
        pending.extend((two,one))
    return out


DECOMPOSERS = {'bayazit':bayazit,'hm':hertel_mehlhorn,'triangulate':triangulate}


def checked_decomposition(poly, name, budget=None):
    # Convex inputs bypass triangulation for all methods: no union is needed.
    pieces = [list(poly)] if convex(poly) else DECOMPOSERS[name](poly,budget)
    pieces = [clean(p) for p in pieces]
    if not pieces or not all(convex(p) for p in pieces):
        raise GeometryError("Decomposition did not produce only convex pieces.")
    if sum(area2(p) for p in pieces) != area2(poly):
        raise GeometryError("Exact integer partition-area check failed.")
    if len(pieces) > 1:
        original = Polygon(poly)
        joined = unary_union([Polygon(p) for p in pieces])
        tolerance = max(1e-6,original.area*1e-12)
        if not joined.is_valid or original.symmetric_difference(joined).area > tolerance:
            raise GeometryError("Decomposition coverage check failed.")
    if budget:
        budget.check()
    return tuple(tuple(p) for p in pieces)


@dataclass(frozen=True)
class ConvexEdges:
    start: tuple
    edges: tuple
    points: tuple


def prepare_convex(p):
    k = min(range(len(p)),key=lambda i:(p[i][1],p[i][0]))
    ring = tuple(p[k:]+p[:k])
    edges = []
    for a,b in zip(ring,ring[1:]+ring[:1]):
        dx,dy = b[0]-a[0],b[1]-a[1]
        half = 0 if dy>0 or (dy==0 and dx>=0) else 1
        edges.append((dx,dy,half))
    return ConvexEdges(ring[0],tuple(edges),ring)


def minkowski_prepared(a,b):
    """Linear edge merge. No per-pair reorientation, reflection or edge rebuild."""
    ea,eb = a.edges,b.edges
    na,nb = len(ea),len(eb)
    i=j=0
    x,y = a.start[0]+b.start[0],a.start[1]+b.start[1]
    out = []
    while i<na or j<nb:
        out.append((x,y))
        if i==na:
            dx,dy,_ = eb[j]; j+=1
        elif j==nb:
            dx,dy,_ = ea[i]; i+=1
        else:
            ax,ay,ah = ea[i]
            bx,by,bh = eb[j]
            c = ax*by-ay*bx
            if ah<bh or (ah==bh and c>0):
                dx,dy=ax,ay; i+=1
            elif bh<ah or (ah==bh and c<0):
                dx,dy=bx,by; j+=1
            else:
                dx,dy=ax+bx,ay+by; i+=1; j+=1
        x+=dx; y+=dy
    return out


def bounds(p):
    return min(x for x,y in p),min(y for x,y in p),max(x for x,y in p),max(y for x,y in p)


def contains_convex(outer,inner):
    return all(cross(a,b,p)>=0 for a,b in zip(outer,outer[1:]+outer[:1]) for p in inner)
