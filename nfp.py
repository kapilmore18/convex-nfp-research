"""The V1 decomposition → convex pair sums → union pipeline, with reuse.

No training, remote API, GPU or custom C++ compilation is required by this UI.
The Python preparation/sweep code calls compiled GEOS/Clipper2 for union.
"""
from __future__ import annotations

from collections import OrderedDict
from time import perf_counter
import importlib.metadata
import math
import platform

from shapely.geometry import Polygon, MultiPolygon
from geometry import (GeometryError,WorkLimit,Budget,DECOMPOSERS,normalize,
                      checked_decomposition,prepare_convex,minkowski_prepared,parse_points,pair_sums,
                      rotate,rotate_point,canonical,area2,bounds,contains_convex,
                      reflex_count)
from backends import available,union_regions,rings,polygons

MAX_VERTICES = 128
MAX_PAIRS = 4096
MAX_EDGES = 60000
MAX_PREVIEW = 120
SCALES = (100,1000,10000,100000,1000000)


class LRU:
    def __init__(self,capacity,weight_limit):
        self.capacity,self.weight_limit = capacity,weight_limit
        self.data = OrderedDict()
        self.weight = 0

    def get(self,key):
        if key not in self.data:
            return None
        value,weight = self.data.pop(key)
        self.data[key] = (value,weight)
        return value

    def put(self,key,value,weight=1):
        if weight>self.weight_limit:
            return
        if key in self.data:
            self.weight -= self.data.pop(key)[1]
        self.data[key] = (value,weight)
        self.weight += weight
        while len(self.data)>self.capacity or self.weight>self.weight_limit:
            _,(_,w) = self.data.popitem(last=False)
            self.weight -= w

    def clear(self):
        self.data.clear()
        self.weight = 0


class Part:
    def __init__(self,poly,decomposer,budget):
        self.poly = poly
        self.reflex = reflex_count(poly)
        self.pieces = checked_decomposition(poly,decomposer,budget)
        self.rotations = {}
        self.prepared = {}

    def at(self,q):
        q %= 4
        if q not in self.rotations:
            self.rotations[q] = tuple(tuple(rotate(p,q)) for p in self.pieces)
        return self.rotations[q]

    def edges(self,q):
        q %= 4
        if q not in self.prepared:
            self.prepared[q] = tuple(prepare_convex(p) for p in self.at(q))
        return self.prepared[q]


def _boolean(d,key,default):
    value = d.get(key,default)
    if not isinstance(value,bool):
        raise GeometryError(f"{key} must be true or false.")
    return value


def configuration(d):
    if not isinstance(d,dict):
        raise GeometryError("Request must be a JSON object containing A and B.")
    cfg = {
        'decomposer':d.get('decomposer','bayazit'),
        'union':d.get('union','clipper2' if available()['clipper2'] else 'geos'),
        'union_mode':d.get('union_mode','batch'),
        'rotB':d.get('rotB',0),'scale':d.get('scale',10000),
    }
    if not isinstance(cfg['decomposer'],str) or cfg['decomposer'] not in DECOMPOSERS:
        raise GeometryError("Unknown decomposition algorithm.")
    if not isinstance(cfg['union'],str) or cfg['union'] not in available() or not available()[cfg['union']]:
        raise GeometryError(f"Union engine {cfg['union']} is unavailable; select an enabled engine.")
    if not isinstance(cfg['union_mode'],str) or cfg['union_mode'] not in ('batch','tree','sequential'):
        raise GeometryError("Unknown union strategy.")
    if isinstance(cfg['rotB'],bool) or not isinstance(cfg['rotB'],int) or cfg['rotB'] not in range(4):
        raise GeometryError("rotB must be 0, 1, 2 or 3 quarter-turns.")
    if isinstance(cfg['scale'],bool) or not isinstance(cfg['scale'],int) or cfg['scale'] not in SCALES:
        raise GeometryError(f"Choose a grid scale from {SCALES}.")
    for key,default in [('dedup',False),('prune',False),('reuse_preparation',True),('reuse_result',False),('preview_sums',False)]:
        cfg[key] = _boolean(d,key,default)
    return cfg


def _prune(sums,budget):
    annotated = [(area2(s),bounds(s),s) for s in sums]
    annotated.sort(key=lambda x:-x[0])
    kept, work, limited = [],0,False
    for index,(area,box,s) in enumerate(annotated):
        budget.check()
        covered = False
        for _,bb,k,planes in kept:
            work += 1
            if work>20000:
                limited = True
                break
            if bb[0]<=box[0] and bb[1]<=box[1] and bb[2]>=box[2] and bb[3]>=box[3]:
                # Precomputed half-planes; still arbitrary-precision integer
                # arithmetic, not int64/float vector predicates that overflow.
                if all(nx*x+ny*y>=rhs for nx,ny,rhs in planes for x,y in s):
                    covered = True
                    break
        if not covered:
            planes=[]
            for i,a in enumerate(s):
                b=s[(i+1)%len(s)]
                nx,ny=a[1]-b[1],b[0]-a[0]
                planes.append((nx,ny,nx*a[0]+ny*a[1]))
            kept.append((area,box,s,planes))
        if limited:
            return [item[2] for item in kept]+[item[2] for item in annotated[index+1:]],True
    return [item[2] for item in kept],False


class NFPService:
    """Called serially by the server's compute lock; not a global thread pool."""
    def __init__(self):
        self.inputs = LRU(32,5000)
        self.parts = LRU(32,20000)
        self.results = LRU(8,40000)

    def clear(self):
        self.inputs.clear()
        self.parts.clear()
        self.results.clear()

    def _normalize(self, raw, scale, label, reuse):
        # Parse on EVERY request: bools, non-finite values, overlong rings and
        # unsupported coordinate types never inherit a cached valid answer.
        parsed = parse_points(raw, scale, label, MAX_VERTICES)
        key = (scale, parsed)
        cached = self.inputs.get(key) if reuse else None
        if cached is not None:
            return (*cached, True)
        value = normalize(raw, scale, label, MAX_VERTICES, parsed=parsed)
        if reuse:
            self.inputs.put(key, value, len(parsed)+len(value[0]))
        return (*value, False)

    def _part(self,poly,name,reuse,budget):
        key = (name,poly)
        part = self.parts.get(key) if reuse else None
        hit = part is not None
        if part is None:
            part = Part(poly,name,budget)
            if reuse:
                self.parts.put(key,part,len(poly)+sum(len(p) for p in part.pieces))
        return part,hit

    def compute(self,d):
        start = perf_counter()
        budget = Budget()
        cfg = configuration(d)
        s = cfg['scale']
        a,anchor_a,qa,valid_a = self._normalize(d.get('A'),s,'A',cfg['reuse_preparation'])
        b,anchor_b,qb,valid_b = self._normalize(d.get('B'),s,'B',cfg['reuse_preparation'])
        t_validate = perf_counter()-start
        q = cfg['rotB']
        rotated_anchor_b = rotate_point(anchor_b,q)
        offset = (anchor_a[0]-rotated_anchor_b[0],anchor_a[1]-rotated_anchor_b[1])
        before = perf_counter()
        pa,hit_a = self._part(a,cfg['decomposer'],cfg['reuse_preparation'],budget)
        pb,hit_b = self._part(b,cfg['decomposer'],cfg['reuse_preparation'],budget)
        aa,bb = pa.edges(0),pb.edges(q+2)  # Reflection is rotation by 180°, not reversal.
        t_prepare = perf_counter()-before
        raw_pairs = len(aa)*len(bb)
        if raw_pairs>MAX_PAIRS:
            raise WorkLimit(f"This decomposition needs {raw_pairs:,} sums (demo limit {MAX_PAIRS:,}). Choose HM/reflex or reduce vertices.")
        potential_edges = len(bb)*sum(len(p.edges) for p in aa)+len(aa)*sum(len(p.edges) for p in bb)
        if potential_edges>MAX_EDGES:
            raise WorkLimit("Too many pairwise edges for the low-load demo. Reduce complexity.")
        key = (a,b,q,cfg['decomposer'],cfg['union'],cfg['union_mode'],cfg['dedup'],cfg['prune'])
        cached = self.results.get(key) if cfg['reuse_result'] else None
        cache_mode = 'direct' if cached is not None else 'none'
        if cached is None and cfg['reuse_result']:
            reverse = (b,a,(-q)%4,*key[3:])
            cached = self.results.get(reverse)
            if cached is not None:
                cache_mode = 'swapped-pair'
        cache_hit = cached is not None
        template_reuse = kernels = 0
        if cache_hit:
            geom,sums,counts = cached
            if cache_mode == 'swapped-pair':
                # A - Rq B = -Rq (B - R(-q) A), with exact quarter-turn matrices.
                from shapely.affinity import affine_transform
                # Matrix arguments: a,b,d,e,xoff,yoff (six coefficients).
                matrices=((1,0,0,1,0,0),(0,-1,1,0,0,0),(-1,0,0,-1,0,0),(0,1,-1,0,0,0))
                geom=affine_transform(geom,matrices[(q+2)%4])
                sums=[rotate(p,q+2) for p in sums]
            tm=tf=tu=0.0
        else:
            before = perf_counter()
            sums,kernels,template_reuse = pair_sums(aa,bb,budget)
            tm=perf_counter()-before
            before=perf_counter()
            nd=0
            if cfg['dedup']:
                unique = {}
                for p in sums:
                    # Every sweep starts at the bottom-left support vertex.
                    unique.setdefault(tuple(p),p)
                nd=len(sums)-len(unique)
                sums=list(unique.values())
            np=0; prune_limited=False
            if cfg['prune']:
                old=len(sums)
                sums,prune_limited = _prune(sums,budget)
                np=old-len(sums)
            tf=perf_counter()-before
            before=perf_counter()
            geom=union_regions(sums,cfg['union'],cfg['union_mode'],budget)
            tu=perf_counter()-before
            counts={'fed':len(sums),'edges':sum(len(p) for p in sums),'deduped':nd,'pruned':np,'prune_limited':prune_limited}
            if cfg['reuse_result']:
                weight=sum(len(p.exterior.coords)+sum(len(h.coords) for h in p.interiors) for p in polygons(geom))+counts['edges']
                self.results.put(key,(geom,sums,counts),weight)
        before=perf_counter()
        def coords(p,off):
            return [[(x+off[0])/s,(y+off[1])/s] for x,y in p]
        pieces_a=[coords(p,anchor_a) for p in pa.at(0)]
        pieces_b=[coords(p,rotated_anchor_b) for p in pb.at(q)]
        display_a=coords(a,anchor_a)
        display_b=coords(rotate(b,q),rotated_anchor_b)
        preview=[coords(p,offset) for p in sums[:MAX_PREVIEW]] if cfg['preview_sums'] else []
        output=rings(geom,s,offset)
        t_output=perf_counter()-before
        elapsed=perf_counter()-start
        components=polygons(geom)
        stats={
            'NA':len(a),'NB':len(b),'rA':pa.reflex,'rB':pb.reflex,
            'm':len(aa),'n':len(bb),'raw_pairs':raw_pairs,**counts,
            'holes':sum(len(p.interiors) for p in components),
            'regions':len(components),'area':geom.area/(s*s),
            't_validate_ms':t_validate*1000,'t_prepare_ms':t_prepare*1000,
            't_minkowski_ms':tm*1000,'t_filter_ms':tf*1000,'t_union_ms':tu*1000,
            't_output_ms':t_output*1000,'t_amortised_ms':(tm+tf+tu)*1000,
            't_request_ms':elapsed*1000,
            't_cold_ms':elapsed*1000 if not hit_a and not hit_b and not cache_hit else None,
            'preparation_hits':int(hit_a)+int(hit_b),'result_cache_hit':cache_hit,
            'validation_hits':int(valid_a)+int(valid_b),'result_cache_mode':cache_mode,
            'kernel_evaluations':kernels,'template_reuse':template_reuse,
            'partition_check':'exact oriented-boundary certificate',
            'bulk_union_input':cfg['union']=='geos' and len(sums)>=4 and not cache_hit,
            'rectangle_pair_fast_path':raw_pairs==1 and aa[0].rectangle is not None and bb[0].rectangle is not None and not cache_hit,
            'backend_version':'1.2',
            'quantization_shift_max':max(qa,qb),
            'preview_shown':len(preview),'preview_total':len(sums),
            'boolean_bypassed':len(sums)==1,
            'cache_parts':len(self.parts.data),'cache_results':len(self.results.data),'cache_inputs':len(self.inputs.data),
        }
        result = {'nfp':output,'piecesA':pieces_a,'piecesB':pieces_b,
                'displayA':display_a,'displayB':display_b,'pairSums':preview,
                'stats':stats,'config':cfg,'reference':'translation t of B; NFP = A + (-rotated B)',
                'notes':['Simple input polygons; output holes preserved.','One measured request, not best-of-three.',
                         'Grid and Boolean operations have finite precision.',
                         'Chosen decomposition and union strategy are never silently replaced.']}
        # Include diagnostics assembly in the measured service call. HTTP JSON
        # encoding and browser rendering are included only in the round trip.
        stats['t_request_ms']=(perf_counter()-start)*1000
        stats['t_cold_ms']=stats['t_request_ms'] if not hit_a and not hit_b and not cache_hit and not valid_a and not valid_b else None
        return result

    def compare(self,d):
        """Three decomposition choices, once each. Never an automatic tuner."""
        cfg=configuration(d)
        base={**d,**cfg,'reuse_preparation':False,'reuse_result':False,'preview_sums':False}
        rows=[]
        reference=NFPService().compute({**base,'decomposer':'triangulate','union':'geos','union_mode':'batch'})
        ref=geometry_from_response(reference)
        # Grid-scale-aware *empirical comparison*, not a mathematical bound.
        boundary_limit=4/cfg['scale']
        area_limit=max(ref.area*1e-10,ref.length*boundary_limit)
        for name in DECOMPOSERS:
            try:
                response=NFPService().compute({**base,'decomposer':name})
                g=geometry_from_response(response)
                area_error=g.symmetric_difference(ref).area
                boundary_error=g.boundary.hausdorff_distance(ref.boundary)
                rows.append({'decomposer':name,**response['stats'],'area_error':area_error,
                             'boundary_error':boundary_error,'agrees':area_error<=area_limit and boundary_error<=boundary_limit})
            except GeometryError as exc:
                rows.append({'decomposer':name,'error':str(exc),'agrees':False})
        return {'rows':rows,'reference':'triangulation + GEOS batch','repeats':1,
                'area_limit':area_limit,'boundary_limit':boundary_limit,
                'note':'Cold, uncached runs. One repetition is for demonstration, not a stable speed ranking.'}


def geometry_from_response(r):
    regions=[Polygon(p['shell'],p['holes']) for p in r['nfp']]
    return regions[0] if len(regions)==1 else MultiPolygon(regions)


def features():
    def version(name):
        try:
            return importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return None
    return {'version':'V1 Enhanced 1.2','engines':available(),'decomposers':list(DECOMPOSERS),
            'union_modes':['batch','tree','sequential'],'scales':list(SCALES),
            'limits':{'vertices_per_polygon':MAX_VERTICES,'pair_sums':MAX_PAIRS,'preview_sums':MAX_PREVIEW,
                      'concurrent_calculations':1},
            'versions':{'python':platform.python_version(),'shapely':version('shapely'),'pyclipr':version('pyclipr')},
            'compiler_required':False,'automatic_benchmarks':False,
            'acceleration':['exact partition certificate','prioritized reflex search','bulk GEOS input',
                            'exact translated templates','validated input reuse'],
            'baseline_available':True}
