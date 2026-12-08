"""Matched 1.1 / 1.2 service benchmark; runs only when explicitly requested.

Default: 9 supplied pairs, one chosen decomposition and union mode, 3 repeats.
The optional full matrix/holdout switches are for development, not UI startup.
"""
import argparse
import json
import math
import platform
import random
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from benchmark_backend import compare_previous
import shapely


def radial(seed, n):
    rng=random.Random(seed)
    out=[]
    for i in range(n):
        r=rng.uniform(3,10)
        out.append([round(r*math.cos(2*math.pi*i/n),6),round(r*math.sin(2*math.pi*i/n),6)])
    return out


def holdout():
    cases=[]
    for i,n in enumerate((8,12,20,32,48,64)):
        cases.append({'name':f'holdout radial {n} x {n//2+3}',
                      'A':radial(84101+2*i,n),'B':radial(84102+2*i,n//2+3)})
    cases.append({'name':'holdout 128-vertex x rectangle','A':radial(84500,128),'B':[[0,0],[2,0],[2,3],[0,3]]})
    cases.append({'name':'holdout thin L x tiny rectangle',
                  'A':[[0,0],[1200,0],[1200,.02],[5,.02],[5,1],[0,1]],
                  'B':[[0,0],[.01,0],[.01,.05],[0,.05]]})
    d=json.loads((ROOT/'data/hole_regression.json').read_text())
    cases.append({**d,'name':'holdout output-hole regression'})
    d=cases[2]
    cases.append({'name':'holdout shifted radial pair',
                  'A':[[x+100000,y-50000] for x,y in d['A']],
                  'B':[[x-130000,y+240000] for x,y in d['B']]})
    return cases


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--decomposer',choices=('bayazit','hm','triangulate'),default='bayazit')
    p.add_argument('--union',choices=('geos','clipper2'),default='geos')
    p.add_argument('--union-mode',choices=('batch','tree','sequential'),default='batch')
    p.add_argument('--full-matrix',action='store_true')
    p.add_argument('--include-holdout',action='store_true')
    p.add_argument('--start',type=int,default=0,help='Start fixture index for a shorter explicit batch.')
    p.add_argument('--count',type=int,default=None,help='Number of fixtures in this explicit batch.')
    p.add_argument('--output',default='reports/backend-comparison.json')
    args=p.parse_args()
    if not 1<=args.repeats<=21:
        p.error('Use 1–21 repeats.')
    fixtures=json.loads((ROOT/'data/presets.json').read_text())
    if args.include_holdout:
        fixtures += holdout()
    if args.start<0 or (args.count is not None and args.count<1):
        p.error('start must be nonnegative; count must be positive.')
    fixtures=fixtures[args.start:None if args.count is None else args.start+args.count]
    if not fixtures:
        p.error('No fixtures selected.')
    rows=[];rejected=[]
    methods=('bayazit','hm','triangulate') if args.full_matrix else (args.decomposer,)
    modes=('batch','tree','sequential') if args.full_matrix else (args.union_mode,)
    for fixture in fixtures:
        for method in methods:
            for mode in modes:
                for prepared in (False,True):
                    request={**fixture,'union':args.union,'union_mode':mode,
                             'decomposer':method,'reuse_preparation':prepared,
                             'reuse_result':False,'dedup':False,'prune':False,'preview_sums':False}
                    try:
                        r=compare_previous(request,args.repeats)
                    except ValueError as exc:
                        if type(exc).__name__ != 'WorkLimit':
                            raise
                        rejected.append({'fixture':fixture['name'],'method':method,'union_mode':mode,
                                         'prepared':prepared,'reason':str(exc)})
                        continue
                    if not r['agrees']:
                        raise RuntimeError(f"GEOMETRY DISAGREEMENT: {fixture['name']}, {method}, {mode}")
                    r['fixture']=fixture['name']
                    r['source']='holdout/custom' if fixture['name'].startswith('holdout') else 'supplied synthetic preset'
                    rows.append(r)
                    print(f"{fixture['name']:40} {method:11} {mode:10} {r['mode']:8} "
                          f"{r['previous_ms']:9.3f} -> {r['enhanced_ms']:9.3f} ms {r['speedup']:5.2f}x",flush=True)
    ratios=[r['speedup'] for r in rows]
    report={'recorded_utc':datetime.now(timezone.utc).isoformat(),
            'platform':platform.platform(),'python':platform.python_version(),
            'shapely':shapely.__version__,'geos':shapely.geos_version_string,
            'repeats':args.repeats,'rows':rows,'work_limit_rejections':rejected,
            'summary':{'comparisons':len(rows),'geometry_agreement':sum(r['agrees'] for r in rows),
                       'observed_faster':sum(r['speedup']>1 for r in rows),
                       'min_ratio':min(ratios),'max_ratio':max(ratios),'median_ratio':statistics.median(ratios)},
            'interpretation':'Paired full service calls in the same process. Both use the same selected algorithms, grid, union strategy, filter settings and preparation policy. Result caches OFF; no result memoization counted as fresh calculation. Prepared mode excludes one warm-up per engine. No browser/HTTP JSON cost included.',
            'scope':'Supplied synthetic presets and deterministic held-out custom shapes. Not ESICUP or production data; not Windows hardware; not a universal-fastest claim.'}
    dest=ROOT/args.output;dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report['summary'],indent=2))


if __name__=='__main__':
    main()
