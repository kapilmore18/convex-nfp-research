"""On-demand local comparison. GEOS only; this is NOT an industrial benchmark.

The original V1 imports pyclipr eagerly even for GEOS. Where unavailable, an
import-only stub allows loading the unchanged source; Clipper2 is never called
or benchmarked through that stub. Geometry results are checked against V1 GEOS.
"""
import argparse
import importlib.util
import json
import statistics
import sys
import time
import types
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from nfp import NFPService,geometry_from_response
from backends import rings


def load_original():
    sys.path.insert(0,str(ROOT/'reference_v1'))
    stub=False
    if importlib.util.find_spec('pyclipr') is None:
        sys.modules['pyclipr']=types.ModuleType('pyclipr')
        stub=True
    spec=importlib.util.spec_from_file_location('original_v1_engine',ROOT/'reference_v1/nfp.py')
    module=importlib.util.module_from_spec(spec)
    try:spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
        if stub:del sys.modules['pyclipr']
    return module


def median_call(fn,n):
    samples=[]
    for _ in range(n):
        t=time.perf_counter();fn();samples.append((time.perf_counter()-t)*1000)
    return {'median_ms':statistics.median(samples),'samples_ms':samples}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--output',default='reports/v1-comparison.json')
    args=p.parse_args()
    if not 1<=args.repeats<=21:p.error('Choose 1–21 repetitions.')
    old=load_original()
    fixtures=json.loads((ROOT/'data/presets.json').read_text())
    rows=[]
    for d in fixtures:
        a=[(round(x*10000),round(y*10000)) for x,y in d['A']]
        b=[(round(x*10000),round(y*10000)) for x,y in d['B']]
        eng=old.NFPEngine(decomposer='bayazit',union='geos',cache=False)
        pa,pb=eng.prepare(a),eng.prepare(b)
        ref=eng.nfp(pa,pb)
        baseline=median_call(lambda:rings(eng.nfp(pa,pb),10000),args.repeats)
        row={'fixture':d['name'],'v1_bayazit_prepared':baseline,'improved':{}}
        for method in ('bayazit','hm'):
            service=NFPService()
            request={**d,'union':'geos','decomposer':method,'reuse_result':False}
            answer=service.compute(request)
            candidate=geometry_from_response(answer)
            from shapely.affinity import scale
            reference=scale(ref,1/10000,1/10000,origin=(0,0))
            error=candidate.symmetric_difference(reference).area
            if error>max(1e-7,reference.area*1e-10):raise RuntimeError(f'Geometry mismatch for {d["name"]}: {error}')
            # Deliberately includes per-request input checks and full output
            # conversion in the new implementation, not just its geometry call.
            result=median_call(lambda:service.compute(request),args.repeats)
            result.update({'pieces':[answer['stats']['m'],answer['stats']['n']],
                           'area_difference_from_v1_geos':error,
                           'observed_ratio':baseline['median_ms']/result['median_ms']})
            row['improved'][method]=result
        rows.append(row)
        print(d['name'],f"V1 {baseline['median_ms']:.3f} ms",*[f"{m} {v['median_ms']:.3f} ms ({v['observed_ratio']:.2f}x)" for m,v in row['improved'].items()])
    output={'backend':'GEOS','repeats':args.repeats,'rows':rows,
            'scope':'Supplied synthetic fixtures, Python runtime, prepared shapes, result cache OFF.',
            'caveat':'V1 measurement includes NFP + contour conversion; improved measurement additionally includes input validation, preparation-cache lookup, display pieces and statistics. Not like-for-like kernel timing and not Windows hardware.',
            'claim':'No global-fastest, ESICUP, libnfporb, CGAL or industrial conclusion follows from these samples.'}
    dest=ROOT/args.output;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(output,indent=2))

if __name__=='__main__':main()
