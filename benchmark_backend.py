"""Matched previous/current service comparison. Never run automatically."""
from time import perf_counter
import statistics

from geometry import GeometryError, Budget
from nfp import NFPService, configuration, geometry_from_response
from previous_backend import previous_service


def compare_previous(data, repeats=3):
    if type(repeats) is not int or not 1 <= repeats <= 21:
        raise GeometryError('Choose 1–21 benchmark repetitions.')
    cfg = configuration(data)
    request = {**data, **cfg, 'reuse_result': False}
    # Use precisely the same geometry, algorithm, strategy, filtering, precision,
    # preview and preparation policy. No per-case configuration winner selection.
    engines = {'previous': previous_service()(), 'enhanced': NFPService()}
    samples = {name: [] for name in engines}
    responses = {}
    warmups = 0
    deadline = Budget(20.0)
    if cfg['reuse_preparation']:
        for name, service in engines.items():
            responses[name] = service.compute(request)
            warmups += 1
    for repeat in range(repeats):
        order = ('previous', 'enhanced') if repeat % 2 == 0 else ('enhanced', 'previous')
        for name in order:
            deadline.check()
            start = perf_counter()
            responses[name] = engines[name].compute(request)
            samples[name].append((perf_counter()-start)*1000)
    previous = geometry_from_response(responses['previous'])
    enhanced = geometry_from_response(responses['enhanced'])
    area_error = previous.symmetric_difference(enhanced).area
    boundary_error = previous.boundary.hausdorff_distance(enhanced.boundary)
    boundary_limit = 4/cfg['scale']
    area_limit = max(previous.area*1e-10, previous.length*boundary_limit)
    topology_agrees = all(responses['previous']['stats'][k] == responses['enhanced']['stats'][k]
                          for k in ('holes','regions'))
    medians = {name: statistics.median(values) for name, values in samples.items()}
    return {
        'previous_version': '1.1', 'enhanced_version': '1.2',
        'config': request | {'A': None, 'B': None},
        'mode': 'prepared' if cfg['reuse_preparation'] else 'cold',
        'repeats': repeats, 'warmups_excluded': warmups, 'result_cache': False,
        'previous_ms': medians['previous'], 'enhanced_ms': medians['enhanced'],
        'speedup': medians['previous']/medians['enhanced'],
        'samples_ms': samples,
        'area_error': area_error, 'boundary_error': boundary_error,
        'area_limit': area_limit, 'boundary_limit': boundary_limit,
        'agrees': bool(previous.is_valid and enhanced.is_valid and topology_agrees and area_error <= area_limit and boundary_error <= boundary_limit),
        'topology_agrees': topology_agrees,
        'previous_stats': responses['previous']['stats'],
        'enhanced_stats': responses['enhanced']['stats'],
        'note': ('Alternating full service calls; result caches OFF. Prepared mode excludes one warm-up per engine. '
                 'A few samples are a presentation check, not a universal performance guarantee. '
                 'Geometry agreement is an empirical gate, not a proof for all inputs.')
    }
