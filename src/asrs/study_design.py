"""Finite synthetic factor definitions; resolved inputs are independent of policy."""
from bisect import bisect_right
import platform
import random
from .domain import fixture, digest, World, POLICIES
from .artifacts import ArtifactError

CASES = {
    'O50': ((2,)*9, 'uniform', 100),
    'Reference': ((3,)*9, 'uniform', 100),
    'O86': ((4,3,4,3,3,3,4,3,4), 'uniform', 100),
    'Skew': ((3,)*9, 'hotspot', 100),
    'H500': ((3,)*9, 'uniform', 500),
}
HOT = ('B00','B08','B13','B18','B23','B25')


def resolve_case(case_id, seed, tasks=None):
    if case_id not in CASES:
        raise ArtifactError('unknown_study_case')
    heights, demand, default_tasks = CASES[case_id]
    tasks = default_tasks if tasks is None else tasks
    if not isinstance(tasks, int) or isinstance(tasks, bool) or not 1 <= tasks <= 500:
        raise ArtifactError('invalid_study_tasks')
    scene = fixture(heights)
    scene['id'] = f's25-balanced-{sum(heights)}-v1'
    bins = World(scene).bin_ids
    rng = random.Random(seed)
    draws = [rng.random() for _ in range(500)]
    weights = [(.8/len(HOT) if b in HOT else .2/(len(bins)-len(HOT))) if demand == 'hotspot' else 1/len(bins) for b in bins]
    if demand == 'uniform':
        requests = [bins[int(u*len(bins))] for u in draws]
    else:
        cdf, total = [], 0
        for w in weights:
            total += w
            cdf.append(total)
        cdf[-1] = 1
        requests = [bins[bisect_right(cdf, u)] for u in draws]
    provenance = {'schema':'asrs-resolved-design-v1', 'case_id':case_id,
                  'factors':{'bins':len(bins), 'capacity':36, 'occupancy':len(bins)/36,
                             'demand':demand, 'tasks':tasks},
                  'scenario_hash':digest(scene), 'generator':'python-random-common-uniform500-v1',
                  'mapping':'floor-u-times-N-v1' if demand == 'uniform' else 'fixed-bin-weighted-cdf-v1',
                  'seed':seed, 'python':platform.python_version(),
                  'draw_encoding':'integer-numerator-over-2pow53-v1',
                  'draw_denominator':2**53, 'draws':[int(u*2**53) for u in draws],
                  'draws_hash':digest([int(u*2**53) for u in draws]), 'bin_ids':bins, 'weights':weights,
                  'hot_bins':list(HOT) if demand == 'hotspot' else [],
                  'resolved_workload_hash':digest(requests[:tasks])}
    return {'scenario':scene, 'workload':requests[:tasks], 'provenance':provenance}


def validate_design(scenario, workloads, provenance, seeds, tasks):
    if set(workloads) != set(seeds) or set(provenance) != set(seeds):
        raise ArtifactError('study_seed_inputs_mismatch')
    bins = World(scenario).bin_ids
    for seed in seeds:
        p = provenance[seed]
        if len(workloads[seed]) != tasks or any(b not in bins for b in workloads[seed]):
            raise ArtifactError('invalid_study_workload')
        if p.get('schema') == 'asrs-resolved-design-v1':
            expected = resolve_case(p.get('case_id'), seed, tasks)
            if p != expected['provenance'] or scenario != expected['scenario'] or workloads[seed] != expected['workload']:
                raise ArtifactError('study_factor_identity_mismatch')
        if p.get('scenario_hash') != digest(scenario) or p.get('resolved_workload_hash') != digest(workloads[seed]) or p.get('seed') != seed:
            raise ArtifactError('study_provenance_mismatch')


def comparison_plan():
    return {'id':'s25-five-controlled-cells-v1', 'cases':list(CASES), 'seeds':list(range(10)),
            'treatments':list(POLICIES), 'reference':'Reference', 'bootstrap_seed':20261109,
            'bootstrap_resamples':20000, 'estimand':'Emptiest minus Nearest; seed is the replicate',
            'limitations':'Fixed layout family, inventory regime at fixed requests; no factorial interaction or steady-state claim.'}
