"""Regression evidence for the 1.2 acceleration paths (no new test packages)."""
import json
import math
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import shapely
from shapely.geometry import Polygon, MultiPoint
from shapely.affinity import affine_transform
from shapely.ops import unary_union

from geometry import (normalize, prepare_convex, minkowski_prepared, pair_sums,
                      partition_boundary_matches, checked_decomposition, convex,
                      GeometryError, canonical, ccw, bayazit, Budget)
from backends import make_polygons, paths_to_geometry, available
from nfp import NFPService, geometry_from_response, configuration
from previous_backend import previous_service
from benchmark_backend import compare_previous

ROOT = Path(__file__).resolve().parents[1]
PRESETS = json.loads((ROOT/'data/presets.json').read_text())
HOLE = json.loads((ROOT/'data/hole_regression.json').read_text())


def radial(seed, count):
    rng = random.Random(seed)
    return [[round((r := rng.uniform(3,10))*math.cos(2*math.pi*i/count),7),
             round(r*math.sin(2*math.pi*i/count),7)] for i in range(count)]


class AccelerationTests(unittest.TestCase):
    def test_01_boundary_certificate_accepts_collinear_subdivisions(self):
        p = [(0,0),(6,0),(6,4),(0,4)]
        pieces = [[(0,0),(3,0),(3,2),(3,4),(0,4)],[(3,0),(6,0),(6,4),(3,4)]]
        self.assertTrue(partition_boundary_matches(p,pieces))

    def test_02_certificate_rejects_equal_area_overlap_and_gap(self):
        p = [(0,0),(6,0),(6,4),(0,4)]
        bad = [[(0,0),(3,0),(3,4),(0,4)]]*2
        self.assertEqual(sum(Polygon(q).area for q in bad),Polygon(p).area)
        self.assertFalse(partition_boundary_matches(p,bad))

    def test_03_certificate_rejects_extra_component_and_wrong_orientation(self):
        p = [(0,0),(6,0),(6,4),(0,4)]
        self.assertFalse(partition_boundary_matches(p,[p,[(8,0),(9,0),(8,1)]]))
        self.assertFalse(partition_boundary_matches(p,[list(reversed(p))]))

    def test_04_convex_check_rejects_multiwinding_pentagram(self):
        points=[(round(100*math.cos(2*math.pi*i/5)),round(100*math.sin(2*math.pi*i/5))) for i in range(5)]
        star=[points[i] for i in (0,2,4,1,3)]
        self.assertFalse(convex(star))
        self.assertTrue(convex(points))

    def test_05_partitions_match_geos_on_seeded_shapes(self):
        for seed in range(36):
            raw = radial(173+seed,8+(seed%12)*2)
            p,_,_ = normalize(raw,10000,'A')
            for method in ('bayazit','hm','triangulate'):
                with self.subTest(seed=seed,method=method):
                    pieces = checked_decomposition(p,method)
                    reference = Polygon(p)
                    joined = unary_union([Polygon(r) for r in pieces])
                    self.assertTrue(joined.is_valid)
                    self.assertLessEqual(joined.symmetric_difference(reference).area,max(1e-6,reference.area*1e-12))
                    self.assertEqual(sum(Polygon(r).area for r in pieces),reference.area)

    def test_06_reflex_priority_keeps_previous_diagonal_selection(self):
        previous_service()
        previous = sys.modules['_nfp_previous_11_geometry']
        shapes=[v for d in PRESETS for v in (d['A'],d['B'])]
        shapes += [radial(1400+i,8+2*(i%14)) for i in range(42)]
        for i,raw in enumerate(shapes):
            p,_,_ = normalize(raw,10000,'A')
            old=previous.bayazit(p)
            new=bayazit(p)
            self.assertEqual(sorted(canonical(r) for r in new),sorted(canonical(r) for r in old),i)

    def test_07_templates_equal_full_independent_pair_enumeration(self):
        aa=[];bb=[]
        for i in range(12):
            aa.append(prepare_convex([(i*7,0),(i*7+5,0),(i*7+5,3),(i*7,3)]))
        for j in range(10):
            bb.append(prepare_convex([(0,j*9),(4,j*9),(2,j*9+2)]))
        sums,sweeps,reused=pair_sums(aa,bb,Budget())
        self.assertEqual(sums,[minkowski_prepared(a,b) for a in aa for b in bb])
        self.assertEqual(sweeps,1)
        self.assertEqual(reused,119)
        # Oracle does not share the edge-merge implementation.
        for (a,b),ring in zip(((a,b) for a in aa for b in bb),sums):
            oracle=MultiPoint([(x+u,y+v) for x,y in a.points for u,v in b.points]).convex_hull
            self.assertTrue(Polygon(ring).equals(oracle))

    def test_08_rectangle_fast_path_is_exact_at_large_coordinates(self):
        a=prepare_convex([(10**12,0),(10**12+20,0),(10**12+20,4),(10**12,4)])
        b=prepare_convex([(-9,-7),(-3,-7),(-3,1),(-9,1)])
        r=minkowski_prepared(a,b)
        self.assertEqual(Polygon(r).bounds,(10**12-9,-7,10**12+17,5))
        self.assertEqual(len(r),4)

    def test_09_bulk_polygon_creation_preserves_ragged_rings(self):
        paths=[]
        for seed in range(30):
            p=MultiPoint(radial(seed,8+seed%7)).convex_hull
            paths.append(list(p.exterior.coords)[:-1])
        geoms=make_polygons(paths)
        for raw,g in zip(paths,geoms):
            self.assertTrue(Polygon(raw).equals(g))

    def test_10_input_validation_reuse_is_explicit(self):
        service=NFPService()
        d=PRESETS[2]|{'union':'geos'}
        first=service.compute(d)
        second=service.compute(d)
        self.assertEqual(first['stats']['validation_hits'],0)
        self.assertEqual(second['stats']['validation_hits'],2)
        self.assertFalse(second['stats']['result_cache_hit'])
        self.assertGreater(second['stats']['kernel_evaluations'],0)
        uncached=service.compute(d|{'reuse_preparation':False})
        self.assertEqual(uncached['stats']['validation_hits'],0)
        self.assertEqual(uncached['stats']['preparation_hits'],0)

    def test_11_cached_input_does_not_accept_boolean_or_nonfinite_alias(self):
        service=NFPService()
        d={'A':[[0,0],[1,0],[1,1],[0,1]],'B':[[0,0],[3,0],[0,3]],'union':'geos'}
        service.compute(d)
        for bad in (True,float('nan'),float('inf'),'1'):
            changed=json.loads(json.dumps(d));changed['A'][1][0]=bad
            with self.subTest(value=bad),self.assertRaises(GeometryError):
                service.compute(changed)

    def test_12_cache_clear_removes_validation_and_preparation(self):
        service=NFPService();d=PRESETS[2]|{'union':'geos'}
        service.compute(d);service.clear()
        r=service.compute(d)
        self.assertEqual(r['stats']['validation_hits'],0)
        self.assertEqual(r['stats']['preparation_hits'],0)

    def test_13_swapped_result_cache_all_quarter_turns_and_preview(self):
        for q in range(4):
            service=NFPService()
            request=HOLE|{'union':'geos','rotB':q,'reuse_result':True,'preview_sums':True}
            first=service.compute(request)
            swapped={**request,'A':HOLE['B'],'B':HOLE['A'],'rotB':(-q)%4}
            hit=service.compute(swapped)
            fresh=NFPService().compute(swapped|{'reuse_result':False})
            self.assertEqual(hit['stats']['result_cache_mode'],'swapped-pair')
            self.assertTrue(hit['stats']['result_cache_hit'])
            self.assertTrue(geometry_from_response(hit).equals(geometry_from_response(fresh)))
            preview=unary_union([Polygon(p) for p in hit['pairSums']])
            self.assertTrue(preview.equals(geometry_from_response(hit)))
            self.assertEqual(service.compute(request)['nfp'],first['nfp'])

    def test_14_selected_union_and_decomposition_are_not_substituted(self):
        for method in ('bayazit','hm','triangulate'):
            for mode in ('batch','tree','sequential'):
                d=PRESETS[2]|{'union':'geos','decomposer':method,'union_mode':mode}
                r=NFPService().compute(d)
                self.assertEqual(r['config']['decomposer'],method)
                self.assertEqual(r['config']['union_mode'],mode)
                self.assertEqual(r['config']['union'],'geos')

    def test_15_all_filters_and_scales_retain_geometry(self):
        for grid in (100,1000,10000,100000,1000000):
            d=PRESETS[6]|{'union':'geos','scale':grid}
            base=geometry_from_response(NFPService().compute(d))
            for dedup,prune in ((True,False),(False,True),(True,True)):
                r=geometry_from_response(NFPService().compute(d|{'dedup':dedup,'prune':prune}))
                self.assertTrue(base.equals(r))

    def test_16_hole_conversion_rejects_outside_hole(self):
        shell=[(0,0),(4,0),(4,4),(0,4)]
        hole=[(8,8),(8,9),(9,9),(9,8)]
        with self.assertRaises(GeometryError):
            paths_to_geometry([shell,hole])

    def test_17_previous_snapshot_matches_delivered_hashes(self):
        import hashlib
        expected=json.loads((ROOT/'reference_previous/SHA256.json').read_text())
        for name,digest in expected.items():
            self.assertEqual(hashlib.sha256((ROOT/'reference_previous'/name).read_bytes()).hexdigest(),digest)

    def test_18_matched_benchmark_disables_results_and_alternates(self):
        r=compare_previous(PRESETS[2]|{'union':'geos','reuse_result':True,'decomposer':'hm'},3)
        self.assertTrue(r['agrees'])
        self.assertFalse(r['result_cache'])
        self.assertEqual(r['warmups_excluded'],2)
        for version in ('previous','enhanced'):
            self.assertEqual(len(r['samples_ms'][version]),3)
            self.assertFalse(r[version+'_stats']['result_cache_hit'])
        r=compare_previous(PRESETS[2]|{'union':'geos','reuse_preparation':False},1)
        self.assertEqual(r['mode'],'cold')
        self.assertEqual(r['warmups_excluded'],0)
        self.assertEqual(r['enhanced_stats']['preparation_hits'],0)

    def test_19_rectangles_report_real_shortcut(self):
        d={'A':[[0,0],[8,0],[8,9],[0,9]],'B':[[0,0],[2,0],[2,3],[0,3]],'union':'geos'}
        r=NFPService().compute(d)
        self.assertTrue(r['stats']['rectangle_pair_fast_path'])
        self.assertTrue(r['stats']['boolean_bypassed'])
        self.assertEqual(r['stats']['kernel_evaluations'],1)

    def test_20_bounded_input_cache(self):
        service=NFPService()
        for i in range(60):
            d={'A':[[0,0],[8+i,0],[8+i,9],[0,9]],'B':[[0,0],[2,0],[2,3],[0,3]],'union':'geos'}
            service.compute(d)
        self.assertLessEqual(len(service.inputs.data),32)
        self.assertLessEqual(service.inputs.weight,5000)

    def test_21_clipper_contour_orientation_at_large_coordinates(self):
        t=10**12
        outer=[(float(t+x),float(t+y)) for x,y in [(0,0),(10,0),(10,10),(0,10)]]
        hole=[(float(t+x),float(t+y)) for x,y in [(2,2),(2,3),(3,3),(3,2)]]
        geometry=paths_to_geometry([outer,hole])
        self.assertTrue(geometry.is_valid)
        self.assertEqual(geometry.area,99)
        self.assertEqual(len(geometry.interiors),1)

    def test_22_previous_ui_and_dependency_contract_is_preserved(self):
        import hashlib,re
        contract=json.loads((ROOT/'reference_previous/UI_CONTRACT.json').read_text())
        html=(ROOT/'static/index.html').read_text()
        style=html.split('<style>',1)[1].split('</style>',1)[0]
        self.assertEqual(hashlib.sha256(style.encode()).hexdigest(),contract['style_sha256'])
        for name,digest in contract['files'].items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest)
        for name,expected in contract['menus'].items():
            block=re.search(r'<select id="'+name+r'"[^>]*>(.*?)</select>',html,re.S).group(1)
            actual=re.findall(r'<option value="([^"]+)"[^>]*>(.*?)</option>',block,re.S)
            self.assertEqual([list(option) for option in actual],expected)


if __name__=='__main__':
    unittest.main(verbosity=2)
