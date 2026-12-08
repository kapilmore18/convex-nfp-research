"""Standard-library tests; no pytest installation required."""
import json
import math
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from shapely.geometry import Polygon, MultiPoint, Point
from shapely.ops import unary_union
from shapely.affinity import translate, scale as affine_scale

from geometry import (GeometryError,WorkLimit,normalize,ccw,clean,area2,convex,
                      checked_decomposition,prepare_convex,minkowski_prepared,
                      DECOMPOSERS,rotate)
from nfp import NFPService,geometry_from_response,features,MAX_PAIRS,configuration,LRU
from backends import available,paths_to_geometry,union_regions

ROOT=Path(__file__).resolve().parents[1]
PRESETS=json.loads((ROOT/'data/presets.json').read_text())
HOLE=json.loads((ROOT/'data/hole_regression.json').read_text())


def radial(seed,n=14):
    rng=random.Random(seed)
    return [[round((5+rng.random()*5)*math.cos(2*math.pi*i/n),4),
             round((5+rng.random()*5)*math.sin(2*math.pi*i/n),4)] for i in range(n)]


class GeometryTests(unittest.TestCase):
    def compute(self,d,**kwargs):
        return NFPService().compute({'union':'geos',**d,**kwargs})

    def assertEquivalent(self,a,b,relative=1e-10):
        self.assertLessEqual(a.symmetric_difference(b).area,max(1e-7,b.area*relative))

    def test_01_rectangle_known_answer(self):
        d={'A':[[0,0],[10,0],[10,8],[0,8]],'B':[[0,0],[3,0],[3,2],[0,2]]}
        r=self.compute(d)
        self.assertEqual(geometry_from_response(r).bounds,(-3,-2,10,8))
        self.assertEqual(r['stats']['area'],130)
        self.assertTrue(r['stats']['boolean_bypassed'])

    def test_02_partition_all_original_fixtures(self):
        for d in PRESETS:
            for name in DECOMPOSERS:
                for key in ('A','B'):
                    with self.subTest(fixture=d['name'],method=name,part=key):
                        p,_,_=normalize(d[key],10000,key)
                        pieces=checked_decomposition(p,name)
                        self.assertTrue(all(convex(piece) for piece in pieces))
                        self.assertEqual(sum(area2(piece) for piece in pieces),area2(p))
                        self.assertEquivalent(unary_union([Polygon(piece) for piece in pieces]),Polygon(p))

    def test_03_convex_primitive_independent_hull(self):
        rng=random.Random(173)
        for case in range(120):
            p=ccw([tuple(map(int,v)) for v in list(MultiPoint([(rng.randrange(-200,200),rng.randrange(-200,200)) for _ in range(12)]).convex_hull.exterior.coords)[:-1]])
            q=ccw([tuple(map(int,v)) for v in list(MultiPoint([(rng.randrange(-200,200),rng.randrange(-200,200)) for _ in range(12)]).convex_hull.exterior.coords)[:-1]])
            result=Polygon(minkowski_prepared(prepare_convex(p),prepare_convex(q)))
            reference=MultiPoint([(a[0]+b[0],a[1]+b[1]) for a in p for b in q]).convex_hull
            self.assertTrue(result.equals(reference),case)

    def test_04_all_decomposers_and_union_strategies(self):
        for d in PRESETS:
            reference=geometry_from_response(self.compute(d,decomposer='triangulate'))
            for name in DECOMPOSERS:
                for mode in ('batch','tree'):
                    with self.subTest(fixture=d['name'],method=name,mode=mode):
                        self.assertEquivalent(geometry_from_response(self.compute(d,decomposer=name,union_mode=mode)),reference)
        d=PRESETS[2]
        self.assertEquivalent(geometry_from_response(self.compute(d,union_mode='sequential')),geometry_from_response(self.compute(d)))

    def test_05_output_hole_regression(self):
        for backend,enabled in available().items():
            if not enabled:
                continue
            for name in DECOMPOSERS:
                for mode in ('batch','tree','sequential'):
                    r=self.compute(HOLE,decomposer=name,union=backend,union_mode=mode)
                    self.assertEqual(r['stats']['holes'],1)
                    self.assertAlmostEqual(r['stats']['area'],576,places=5)

    def test_06_reconstruct_nested_signed_rings(self):
        # The centre of the hole is in an island. A point-only owner test fails.
        shell=[(0,0),(20,0),(20,20),(0,20)]
        hole=list(reversed([(2,2),(18,2),(18,18),(2,18)]))
        island=[(8,8),(12,8),(12,12),(8,12)]
        g=paths_to_geometry([hole,island,shell])
        self.assertEqual(g.area,160)
        self.assertTrue(g.is_valid)
        self.assertFalse(g.contains(Point(3,3)))
        self.assertTrue(g.contains(Point(10,10)))

    def test_07_all_quarter_turns(self):
        for d in PRESETS[:5]:
            for q in range(4):
                a=self.compute(d,rotB=q)
                b=self.compute({**d,'B':rotate(d['B'],q)},rotB=0)
                self.assertEquivalent(geometry_from_response(a),geometry_from_response(b))
                expected=Polygon(rotate(d['B'],q))
                pieces=unary_union([Polygon(p) for p in a['piecesB']])
                self.assertEquivalent(pieces,expected,relative=1e-4)

    def test_08_reject_invalid_input(self):
        bad=[[],[[0,0],[1,0]],[[0,0],[1,1],[0,1],[1,0]],[[0,0],[1,0],[2,0]],
             [[0,0],[1,float('nan')],[0,1]],[[0,0],[True,1],[0,1]],[[0,0],[1,float('inf')],[0,1]],
             [[0,0],[1e14,0],[0,1]],{'shell':[[0,0],[1,0],[0,1]]}]
        for p in bad:
            with self.subTest(polygon=p),self.assertRaises(GeometryError):
                self.compute({**PRESETS[0],'A':p})

    def test_09_reject_unknown_configuration(self):
        for key,value in [('decomposer','optimal'),('union','fake'),('union_mode','bad'),('rotB',45),('rotB',True),
                          ('scale',1),('scale',1.5),('prune','yes'),('decomposer',[]),('union',{}),('union_mode',[])]:
            with self.subTest(key=key,value=value),self.assertRaises(GeometryError):
                self.compute({**PRESETS[0],key:value})
        with self.assertRaises(GeometryError): configuration([])

    def test_10_no_silent_unavailable_backend(self):
        with patch('nfp.available',return_value={'geos':True,'clipper2':False}):
            with self.assertRaises(GeometryError):
                self.compute(PRESETS[0],union='clipper2')

    def test_11_closed_reversed_collinear_input(self):
        d=PRESETS[2]
        a=list(reversed(d['A']))
        a=[a[0],[(a[0][0]+a[1][0])/2,(a[0][1]+a[1][1])/2]]+a[1:]+[a[0]]
        self.assertEquivalent(geometry_from_response(self.compute({**d,'A':a})),geometry_from_response(self.compute(d)))

    def test_12_real_filter_ablations(self):
        d=PRESETS[6]
        reference=geometry_from_response(self.compute(d))
        for dedup in (False,True):
            for prune in (False,True):
                self.assertEquivalent(geometry_from_response(self.compute(d,dedup=dedup,prune=prune)),reference)

    def test_13_preparation_cache_translation_reuse(self):
        d={**PRESETS[2],'union':'geos'}
        service=NFPService()
        first=service.compute(d)
        second=service.compute(d)
        self.assertEqual(second['stats']['preparation_hits'],2)
        self.assertFalse(second['stats']['result_cache_hit'])
        shifted={**d,'A':[[x+100,y-27] for x,y in d['A']]}
        r=service.compute(shifted)
        self.assertEqual(r['stats']['preparation_hits'],2)
        self.assertEquivalent(geometry_from_response(r),translate(geometry_from_response(first),100,-27))

    def test_14_result_cache_translation_and_rotation(self):
        service=NFPService()
        d={**PRESETS[2],'union':'geos','rotB':1,'reuse_result':True}
        first=service.compute(d)
        second=service.compute(d)
        self.assertTrue(second['stats']['result_cache_hit'])
        self.assertEqual(second['stats']['t_union_ms'],0)
        self.assertIsNone(second['stats']['t_cold_ms'])
        changed={**d,'B':[[x+7,y+2] for x,y in d['B']]}
        result=service.compute(changed)
        self.assertTrue(result['stats']['result_cache_hit'])
        self.assertEquivalent(geometry_from_response(result),translate(geometry_from_response(first),2,-7))
        service.clear()
        self.assertFalse(service.compute(d)['stats']['result_cache_hit'])

    def test_15_cache_is_bounded(self):
        cache=LRU(2,3)
        for i in range(10):cache.put(i,str(i),2)
        self.assertLessEqual(len(cache.data),2)
        self.assertLessEqual(cache.weight,3)
        self.assertEqual(cache.get(9),'9')
        self.assertIsNone(cache.get(0))

    def test_16_preview_is_bounded(self):
        r=self.compute(PRESETS[-1],decomposer='triangulate',preview_sums=True)
        self.assertEqual(len(r['pairSums']),120)
        self.assertGreater(r['stats']['preview_total'],120)

    def test_17_resource_limits(self):
        with self.assertRaises(WorkLimit),patch('nfp.MAX_PAIRS',1):
            self.compute(PRESETS[2])
        with self.assertRaises(WorkLimit):
            union_regions([[(0,0),(1,0),(0,1)]]*257,'geos','sequential')

    def test_18_random_partition_and_nfp(self):
        for seed in range(16):
            a=radial(2*seed,12+(seed%5)*2)
            b=radial(2*seed+1,10+(seed%3)*2)
            if not Polygon(a).is_valid or not Polygon(b).is_valid:
                continue
            d={'A':a,'B':b}
            reference=geometry_from_response(self.compute(d,decomposer='triangulate'))
            for method in ('bayazit','hm'):
                self.assertEquivalent(geometry_from_response(self.compute(d,decomposer=method)),reference)

    def test_19_overlap_oracle(self):
        rng=random.Random(99)
        for d in [PRESETS[1],PRESETS[2],PRESETS[4],HOLE]:
            result=self.compute(d)
            geom=geometry_from_response(result)
            a,b=Polygon(result['displayA']),Polygon(result['displayB'])
            xmin,ymin,xmax,ymax=geom.bounds
            for _ in range(120):
                x=rng.uniform(xmin-1,xmax+1);y=rng.uniform(ymin-1,ymax+1)
                point=Point(x,y)
                if geom.boundary.distance(point)<1e-5:
                    continue
                overlap=a.intersection(translate(b,x,y)).area>1e-9
                self.assertEqual(geom.contains(point),overlap,(d.get('name'),x,y))

    def test_20_swap_identity(self):
        for d in PRESETS[:5]:
            normal=geometry_from_response(self.compute(d))
            swapped=geometry_from_response(self.compute({'A':d['B'],'B':d['A']}))
            self.assertEquivalent(swapped,affine_scale(normal,-1,-1,origin=(0,0)))

    def test_21_comparison_and_timing(self):
        d={**PRESETS[2],'union':'geos'}
        comparison=NFPService().compare(d)
        self.assertEqual(len(comparison['rows']),3)
        self.assertTrue(all(row['agrees'] for row in comparison['rows']))
        for row in comparison['rows']:
            self.assertEqual(row['preparation_hits'],0)
            self.assertFalse(row['result_cache_hit'])
        r=self.compute(d)['stats']
        stages=sum(r[k] for k in ('t_validate_ms','t_prepare_ms','t_minkowski_ms','t_filter_ms','t_union_ms','t_output_ms'))
        self.assertGreaterEqual(r['t_request_ms'],stages-1e-7)

    @unittest.skipUnless(available()['clipper2'],'Clipper2 wheel not installed; this is not a full two-engine pass.')
    def test_22_clipper2_against_geos(self):
        for d in PRESETS:
            reference=geometry_from_response(self.compute(d))
            for method in DECOMPOSERS:
                for mode in ('batch','tree'):
                    r=self.compute(d,union='clipper2',decomposer=method,union_mode=mode)
                    g=geometry_from_response(r)
                    self.assertLess(g.symmetric_difference(reference).area,reference.length*.002)
                    self.assertLess(g.boundary.hausdorff_distance(reference.boundary),.002)

    def test_23_original_style_block_is_preserved(self):
        def style(path):
            text=path.read_text()
            return text.split('<style>',1)[1].split('</style>',1)[0]
        self.assertEqual(style(ROOT/'static/index.html'),style(ROOT/'reference_v1/static/index.html'))

    def test_24_quantization_collapse_rejected(self):
        tiny=[[0,0],[.000001,0],[0,.000001]]
        with self.assertRaises(GeometryError):
            self.compute({**PRESETS[0],'A':tiny},scale=100)


if __name__=='__main__':
    unittest.main(verbosity=2)
