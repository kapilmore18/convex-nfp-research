"""
NFP prototype server.

    python3 server.py    ->  http://localhost:5000

Exposes the convex-decomposition engine over HTTP so the UI can draw
polygons, compute NFPs live, and see the per-stage timing breakdown and
piece decomposition that the benchmark reports numerically.
"""

import json
import time
from flask import Flask, request, jsonify, send_from_directory
from shapely.geometry import Polygon, MultiPolygon

import instances
from nfp import NFPEngine, DECOMPOSERS
from geom import reflex_count, ensure_ccw, dedupe

app = Flask(__name__, static_folder='static')
SCALE = 10000  # fixed-point scale, matches instances.py


def to_int(pts):
    return dedupe(ensure_ccw([(int(round(x * SCALE)), int(round(y * SCALE)))
                              for x, y in pts]))


def rings(geom):
    if geom.is_empty:
        return []
    gg = geom if isinstance(geom, MultiPolygon) else MultiPolygon([geom])
    out = []
    for p in gg.geoms:
        out.append({
            'shell': [[x / SCALE, y / SCALE] for x, y in p.exterior.coords],
            'holes': [[[x / SCALE, y / SCALE] for x, y in r.coords]
                      for r in p.interiors]})
    return out


@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


@app.route('/api/instances')
def api_instances():
    out = []
    for name, A, B in instances.load_full():
        out.append({
            'name': name,
            'A': [[x / SCALE, y / SCALE] for x, y in A],
            'B': [[x / SCALE, y / SCALE] for x, y in B],
            'rA': reflex_count(A), 'rB': reflex_count(B)})
    return jsonify(out)


@app.route('/api/nfp', methods=['POST'])
def api_nfp():
    d = request.get_json(force=True)
    A = to_int(d['A'])
    B = to_int(d['B'])
    if len(A) < 3 or len(B) < 3:
        return jsonify({'error': 'each polygon needs at least 3 vertices'}), 400

    eng = NFPEngine(decomposer=d.get('decomposer', 'bayazit'),
                    union=d.get('union', 'clipper2'),
                    dedup=bool(d.get('dedup', False)),
                    prune=bool(d.get('prune', False)))
    rot = int(d.get('rotB', 0))

    t0 = time.perf_counter()
    pa, pb = eng.prepare(A), eng.prepare(B)
    t_prep = time.perf_counter() - t0

    best = None
    for _ in range(3):
        geom = eng.nfp(pa, pb, 0, rot)
        if best is None or eng.stats['t_total'] < best['t_total']:
            best = dict(eng.stats)

    piecesA = [[[x / SCALE, y / SCALE] for x, y in p] for p in pa.at_rotation(0)]
    piecesB = [[[x / SCALE, y / SCALE] for x, y in p]
               for p in pb.at_rotation(rot)]

    return jsonify({
        'nfp': rings(geom),
        'piecesA': piecesA, 'piecesB': piecesB,
        'stats': {
            'm': best['m'], 'n': best['n'],
            'raw_pairs': best['raw_pairs'], 'fed': best['fed'],
            'deduped': best['deduped'], 'pruned': best['pruned'],
            'edges': best['edges'],
            'rA': reflex_count(A), 'rB': reflex_count(B),
            'NA': len(A), 'NB': len(B),
            't_prepare_ms': t_prep * 1000,
            't_minkowski_ms': best['t_minkowski'] * 1000,
            't_filter_ms': best['t_filter'] * 1000,
            't_union_ms': best['t_union'] * 1000,
            't_amortised_ms': best['t_total'] * 1000,
            't_cold_ms': (t_prep + best['t_total']) * 1000,
        }})


if __name__ == '__main__':
    print("NFP prototype -> http://localhost:5000")
    app.run(debug=False, port=5000)
