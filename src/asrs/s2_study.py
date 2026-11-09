"""Paired persistent trajectories, measured budgets and descriptive analysis."""
from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import statistics
import time
import tracemalloc
import uuid
from .domain import POLICIES, canonical, digest
from .artifacts import ArtifactError, publish_json
from .s2 import make_spec, run_trajectory, save_result, read_result, validate_result


def paired_stats(values):
    return {'n': len(values), 'mean': statistics.mean(values) if values else None,
            'sd': statistics.stdev(values) if len(values) > 1 else None,
            'median': statistics.median(values) if values else None,
            'min': min(values) if values else None, 'max': max(values) if values else None}


def pair_controls(spec):
    return {k:v for k,v in spec.items() if k != 'policy'}


def validate_pair(left, right):
    validate_result(left); validate_result(right)
    if [left['specification']['policy'], right['specification']['policy']] != list(POLICIES) or left['run_id'] == right['run_id'] or pair_controls(left['specification']) != pair_controls(right['specification']):
        raise ArtifactError('s2_pair_controls_mismatch')


def profile_workload(tasks=100):
    measurements = []
    for policy in POLICIES:
        # Profiling bootstrap only. Study budgets below are derived from these
        # measurements, not inherited from M1 or treated as operating objectives.
        spec = make_spec(seed=0, tasks=tasks, policy=policy, horizon=100_000_000, wall_budget=600)
        start = time.monotonic()
        result = run_trajectory(spec)
        headless_wall = time.monotonic()-start
        if result['summary']['outcome'] != 'completed':
            raise ArtifactError('profiling_trajectory_not_completed')
        tracemalloc.start()
        start = time.monotonic()
        rerun, trace = run_trajectory(spec, trace=True)
        replay_wall = time.monotonic()-start
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        if result['digests'] != rerun['digests']:
            raise ArtifactError('profiling_determinism_mismatch')
        start = time.monotonic()
        boundaries = [r for r in trace['records'] if r['kind'] == 'task_started']
        # Backend lookup diagnostic; actual browser seek is measured separately.
        for r in boundaries:
            assert trace['records'][r['seq']]['t'] == r['t']
        seek_seconds = (time.monotonic()-start)/max(1,len(boundaries))
        measurements.append({'policy': policy, 'tasks': tasks, 'seed': 0,
                             'headless_wall_seconds': headless_wall, 'replay_wall_seconds': replay_wall,
                             'replay_peak_python_bytes': peak, 'trace_json_bytes': len(canonical(trace).encode()),
                             'headless_result_bytes': len(canonical(result).encode()),
                             'backend_task_lookup_seconds': seek_seconds,
                             'simulation_ms': result['summary']['stop_t'], 'digests_match': True})
    wall = max(5, math.ceil(max(m['replay_wall_seconds'] for m in measurements)*10))
    horizon = max(m['simulation_ms'] for m in measurements)*3
    return {'measurements': measurements, 'study_stops': {'horizon_ms': horizon, 'wall_seconds': wall},
            'budget_rationale': '3x maximum measured simulated time; 10x maximum traced replay wall time, minimum 5s safety guard. Same settings for every treatment/seed; limits are diagnostics, not research performance targets.'}


def evaluate_s2(root='artifacts', *, seeds=range(10), tasks=100, profiling=None,
                horizon=None, wall_budget=None, reverse=False, run_fn=run_trajectory, read_fn=read_result):
    seeds = list(seeds)
    if not seeds or len(set(seeds)) != len(seeds):
        raise ArtifactError('invalid_s2_seeds')
    if horizon is None or wall_budget is None:
        profiling = profile_workload(tasks) if profiling is None else profiling
        horizon = profiling['study_stops']['horizon_ms']
        wall_budget = profiling['study_stops']['wall_seconds']
    slots, results = [], {}
    requests = [(seed, policy) for seed in seeds for policy in POLICIES]
    if reverse:
        requests.reverse()
    seen = set()
    for seed, policy in requests:
        spec = make_spec(seed, policy, tasks=tasks, horizon=horizon, wall_budget=wall_budget)
        slot = {'seed': seed, 'policy': policy, 'run_id': None, 'outcome': 'model_error',
                'reason': None, 'eligible': False, 'available': False, 'result_digest': None, 'summary': None}
        try:
            result = run_fn(spec)
            validate_result(result)
            slot['run_id'] = result['run_id']
            if result['specification'] != spec or result['run_id'] in seen:
                raise ArtifactError('s2_slot_identity_mismatch')
            seen.add(result['run_id'])
            save_result(result, root)
            published = read_fn(result['run_id'], root)
            validate_result(published)
            if published['result_digest'] != result['result_digest']:
                raise ArtifactError('s2_publication_mismatch')
            slot.update(outcome=result['summary']['outcome'], reason=result['summary']['reason'], available=True,
                        eligible=result['summary']['outcome'] == 'completed',
                        result_digest=result['result_digest'], summary=result['summary'])
            results[(seed, policy)] = result
        except ArtifactError as error:
            slot.update(outcome='artifact_error', reason=str(error))
        except Exception as error:
            slot.update(outcome='model_error', reason=f'{type(error).__name__}: {error}')
        slots.append(slot)
    slots.sort(key=lambda s: (seeds.index(s['seed']), POLICIES.index(s['policy'])))
    pairs = []
    for seed in seeds:
        members = [next(s for s in slots if s['seed'] == seed and s['policy'] == p) for p in POLICIES]
        reasons = [f"{s['policy']}: {s['outcome']} ({s['reason']})" for s in members if not s['eligible']]
        if not reasons:
            try:
                validate_pair(*(results[(seed,p)] for p in POLICIES))
            except ArtifactError as error:
                reasons.append(str(error))
        eligible = not reasons
        left, right = (s['summary'] for s in members)
        pairs.append({'seed': seed, 'eligible': eligible, 'excluded_reasons': reasons,
                      'delta_ms': right['completion_ms']-left['completion_ms'] if eligible else None,
                      'delta_blockers': right['blocker_relocations']-left['blocker_relocations'] if eligible else None,
                      'slots': members})
    index = {'schema': 'asrs-s2-study-v1', 'experiment_id': str(uuid.uuid4()),
             'tasks_per_trajectory': tasks, 'seeds': seeds, 'policies': list(POLICIES),
             'stops': {'horizon_ms': horizon, 'wall_seconds': wall_budget}, 'profiling': profiling,
             'slots': slots, 'pairs': pairs,
             'summary': {'planned_trajectories': len(requests), 'planned_pairs': len(seeds),
                         'valid_pairs': sum(p['eligible'] for p in pairs),
                         'excluded_pairs': sum(not p['eligible'] for p in pairs),
                         'outcomes': dict(Counter(s['outcome'] for s in slots)),
                         'noncompleted_trajectories': sum(not s['eligible'] for s in slots),
                         'delta_ms': paired_stats([p['delta_ms'] for p in pairs if p['eligible']]),
                         'delta_blockers': paired_stats([p['delta_blockers'] for p in pairs if p['eligible']])}}
    index['artifact_digest'] = digest(index)
    publish_json(Path(root)/'s2-studies'/f"{index['experiment_id']}.json", index)
    return index


def read_study(experiment_id, root='artifacts'):
    import re
    if not re.fullmatch(r'[0-9a-f-]{36}', experiment_id):
        raise ArtifactError('invalid_s2_study_id')
    try:
        value = json.loads((Path(root)/'s2-studies'/f'{experiment_id}.json').read_text())
        if value['schema'] != 'asrs-s2-study-v1' or digest({k:v for k,v in value.items() if k != 'artifact_digest'}) != value['artifact_digest']:
            raise ArtifactError('s2_study_hash')
        return value
    except (OSError, KeyError, ValueError) as error:
        raise ArtifactError('unavailable_s2_study') from error
