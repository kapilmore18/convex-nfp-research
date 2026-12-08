"""GEOS and optional Clipper2 unions, preserving shells AND holes."""
from __future__ import annotations

import math
import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
from geometry import GeometryError, WorkLimit, area2, bounds

try:
    import pyclipr
except (ImportError, OSError):
    pyclipr = None


def available():
    return {'geos': True, 'clipper2': pyclipr is not None}


def polygons(geom):
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    raise GeometryError("Union returned non-polygonal geometry.")


def signed_path_area(path):
    """Preserve winding at large integer coordinates returned by Clipper2.

    scaleFactor=1 returns integer-grid values in float containers. Summing their
    unshifted float products can cancel away a small ring's signed area.
    """
    if not all(math.isfinite(x) and math.isfinite(y) for x,y in path):
        raise GeometryError("Union returned non-finite contour coordinates.")
    if all(float(x).is_integer() and float(y).is_integer() for x,y in path):
        return area2([(int(x),int(y)) for x,y in path])
    # Public adapter calls may supply non-grid contours. Exact binary-rational
    # arithmetic for orientation avoids silently truncating those coordinates.
    from fractions import Fraction
    return area2([(Fraction(x),Fraction(y)) for x,y in path])


def paths_to_geometry(paths):
    """Clipper CCW shells/CW holes; avoid geometry objects used only for lookup.

    One-shell output has an unambiguous parent. For multiple shells a whole-hole
    covers test (not just a point test) chooses the smallest covering shell.
    """
    shells, holes = [], []
    for path in paths:
        p = [tuple(map(float,xy[:2])) for xy in path]
        signed = signed_path_area(p) if len(p) >= 3 else 0
        if signed > 0:
            shells.append(p)
        elif signed < 0:
            holes.append(p)
    if not shells:
        if holes:
            raise GeometryError("Clipper2 returned a hole without a containing shell.")
        return Polygon()
    if not holes:
        result = Polygon(shells[0]) if len(shells) == 1 else MultiPolygon([Polygon(p) for p in shells])
    elif len(shells) == 1:
        result = Polygon(shells[0], holes)
    else:
        owners = [[p,Polygon(p),[]] for p in shells]
        for ring in holes:
            hole = Polygon(ring)
            matches = [item for item in owners if item[1].covers(hole)]
            if not matches:
                raise GeometryError("Clipper2 returned a hole without a containing shell.")
            min(matches,key=lambda item:item[1].area)[2].append(ring)
        result = MultiPolygon([Polygon(p,inner) for p,_,inner in owners])
    if not result.is_valid:
        raise GeometryError("Clipper2 returned invalid shell/hole topology.")
    return result


def make_polygons(paths):
    """Bulk conversion of integer rings through Shapely's compiled array API.

    Ragged rings use flat coordinates plus increasing indices; no padding or
    geometric simplification. NumPy is already a Shapely runtime dependency.
    """
    if len(paths) < 4:
        return np.asarray([Polygon(p) for p in paths], dtype=object)
    lengths = np.fromiter((len(p) for p in paths), dtype=np.intp, count=len(paths))
    if np.all(lengths == lengths[0]):
        return shapely.polygons(np.asarray(paths, dtype=np.float64))
    coordinates = np.asarray([xy for p in paths for xy in p], dtype=np.float64)
    indices = np.repeat(np.arange(len(paths)), lengths)
    return shapely.polygons(shapely.linearrings(coordinates, indices=indices))


def _clipper(paths):
    pc = pyclipr.Clipper()
    pc.scaleFactor = 1
    pc.addPaths(paths,pyclipr.Subject)
    return pc.execute(pyclipr.Union,pyclipr.FillRule.NonZero)


def _spatial_key(paths):
    bb = bounds([xy for p in paths for xy in p])
    return (bb[0]+bb[2],bb[1]+bb[3])


def union_regions(sums, backend, mode='batch', budget=None):
    if backend not in available() or not available()[backend]:
        raise GeometryError(f"{backend} is unavailable. Run SETUP_WINDOWS.bat for Clipper2, or select GEOS.")
    if not sums:
        raise GeometryError("No convex sums were generated.")
    if mode not in ('batch','tree','sequential'):
        raise GeometryError("Unknown union strategy.")
    if mode == 'sequential' and len(sums)>256:
        raise WorkLimit("Sequential union is a reference mode limited to 256 sums. Choose batch or tree.")
    # Convex-pair fast path: do not invoke either Boolean engine.
    if len(sums)==1:
        return shapely.polygons(sums[0])
    if backend == 'geos':
        geoms = make_polygons(sums)
        if mode == 'batch':
            result = shapely.union_all(geoms)
        elif mode == 'tree':
            boxes = shapely.bounds(geoms)
            order = np.lexsort((boxes[:,1]+boxes[:,3], boxes[:,0]+boxes[:,2]))
            geoms = geoms[order]
            while len(geoms)>1:
                if budget:
                    budget.check()
                # Preserve V1's spatial order and groups of eight; dispatch an
                # entire level through one array call rather than Python calls.
                groups = np.empty(((len(geoms)+7)//8, 8), dtype=object)
                groups.fill(None)
                groups.flat[:len(geoms)] = geoms
                geoms = shapely.union_all(groups, axis=1)
            result = geoms[0]
        else:
            result = geoms[0]
            for g in geoms[1:]:
                if budget:
                    budget.check()
                result = result.union(g)
    else:
        if mode == 'batch':
            paths = _clipper(sums)
        elif mode == 'tree':
            groups = [[p] for p in sums]
            groups.sort(key=_spatial_key)
            while len(groups)>1:
                if budget:
                    budget.check()
                groups = [_clipper([p for g in groups[k:k+8] for p in g]) for k in range(0,len(groups),8)]
            paths = groups[0]
        else:
            paths = [sums[0]]
            for p in sums[1:]:
                if budget:
                    budget.check()
                paths = _clipper([*paths,p])
        # Conversion is INSIDE the union timing, unlike the V1 server.
        result = paths_to_geometry(paths)
    if budget:
        budget.check()
    if result.is_empty or not result.is_valid:
        raise GeometryError("Union produced invalid or empty geometry. No automatic repair was applied.")
    return result


def rings(geom, scale=1, offset=(0,0)):
    def convert(ring):
        points = shapely.get_coordinates(ring)
        points += offset
        points /= scale
        return points.tolist()
    return [{'shell':convert(p.exterior),'holes':[convert(r) for r in p.interiors]}
            for p in polygons(geom)]
