"""GEOS and optional Clipper2 unions, preserving shells AND holes."""
from __future__ import annotations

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


def paths_to_geometry(paths):
    """Clipper2 default: CCW shells, CW holes. Do not fill every ring.

    A hole is assigned to the smallest shell covering the WHOLE hole. A
    representative-point-only test could wrongly assign it to a nested island.
    """
    shells, holes = [], []
    for path in paths:
        p = [tuple(map(float,xy[:2])) for xy in path]
        if len(p) < 3 or area2(p) == 0:
            continue
        g = Polygon(p)
        if area2(p) > 0:
            shells.append([p,g,[]])
        else:
            holes.append((p,g))
    for ring, hole in holes:
        owners = [s for s in shells if s[1].covers(hole)]
        if not owners:
            raise GeometryError("Clipper2 returned a hole without a containing shell.")
        min(owners,key=lambda s:s[1].area)[2].append(ring)
    regions = [Polygon(shell,inner) for shell,_,inner in shells]
    if not regions:
        return Polygon()
    return regions[0] if len(regions)==1 else MultiPolygon(regions)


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
        return Polygon(sums[0])
    if backend == 'geos':
        geoms = [Polygon(p) for p in sums]
        if mode == 'batch':
            result = unary_union(geoms)
        elif mode == 'tree':
            geoms.sort(key=lambda g:(g.bounds[0]+g.bounds[2],g.bounds[1]+g.bounds[3]))
            while len(geoms)>1:
                if budget:
                    budget.check()
                geoms = [unary_union(geoms[k:k+8]) for k in range(0,len(geoms),8)]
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
    def convert(coords):
        return [[(x+offset[0])/scale,(y+offset[1])/scale] for x,y in coords]
    return [{'shell':convert(p.exterior.coords),'holes':[convert(r.coords) for r in p.interiors]} for p in polygons(geom)]
