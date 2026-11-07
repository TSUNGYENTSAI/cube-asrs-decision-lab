from copy import deepcopy
from importlib.metadata import version
import platform
import random
import subprocess
import time
import uuid
import salabim as sim
from .domain import World, Rejected, POLICIES, SCHEMA, fixture, digest, ordered_candidates, path


class StopRun(Exception):
    def __init__(self, outcome, reason):
        self.outcome, self.reason = outcome, reason


def resolve_random(seed, draw_index=0):
    if not isinstance(draw_index, int) or not 0 <= draw_index <= 10000:
        raise Rejected('invalid_draw_index')
    rng = random.Random(seed)
    for _ in range(draw_index + 1):
        target = f'B{rng.randrange(27):02}'
    return {'seed': seed, 'draw_index': draw_index, 'generator': 'python-random-randrange-v1',
            'python': platform.python_version(), 'resolved_target': target}


def source_identity():
    try:
        return {'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True, stderr=subprocess.DEVNULL).strip(),
                'dirty': bool(subprocess.check_output(['git', 'status', '--porcelain'], text=True))}
    except (OSError, subprocess.CalledProcessError):
        return {'commit': 'unavailable', 'dirty': None}


def run_trial(target='B00', policy=POLICIES[0], *, config=None, horizon=600000,
              wall_budget=30, selection=None, proposal=None):
    config = deepcopy(fixture() if config is None else config)
    run_id = str(uuid.uuid4())
    started = time.monotonic()
    manifest = {'schema': SCHEMA, 'run_id': run_id, 'fixture': config, 'initial_hash': digest(config),
                'target': target, 'policy': policy, 'model': config.get('model'), 'source': None,
                'original_depth': None, 'selection': selection, 'stops': {'horizon_ms': horizon, 'wall_seconds': wall_budget},
                'units': {'time': 'simulation_ms', 'distance': 'cell_pitch'}, 'source_identity': source_identity(),
                'dependencies': {'python': platform.python_version(), 'salabim': version('salabim')}}
    records, intervals = [], []
    world = None
    env = None

    def now():
        return int(env.now()) if env else 0

    def record(kind, pre=None, **fields):
        snapshot = world.snapshot() if world else None
        entry = {'run_id': run_id, 'seq': len(records), 't': now(), 'kind': kind,
                 'cause_seq': len(records)-1 if records else None,
                 'pre_revision': pre if pre is not None else (world.revision if world else None),
                 'post_revision': world.revision if world else None,
                 'snapshot': snapshot, 'snapshot_hash': digest(snapshot), **deepcopy(fields)}
        records.append(entry)
        return entry['seq']

    outcome, reason = 'stalled', 'queue_drained'
    try:
        if policy not in POLICIES or not isinstance(horizon, int) or isinstance(horizon, bool) or horizon < 0 or wall_budget <= 0:
            raise Rejected('invalid_policy_or_stop')
        if selection and selection['resolved_target'] != target:
            raise Rejected('selection_target_mismatch')
        try:
            world = World(config)
        except (KeyError, TypeError, ValueError) as error:
            raise Rejected(f'malformed_fixture: {error}') from error
        if target not in world.bin_ids:
            raise Rejected('unknown_target')
        source = next(s for s, bins in world.stacks.items() if target in bins)
        manifest.update(source=source, original_depth=len(world.stacks[source])-1-world.stacks[source].index(target))
        record('initial')
        env = sim.Environment(trace=False, yieldless=False, time_unit='milliseconds', random_seed=0)

        class Trial(sim.Component):
            def phase(self, phase, purpose, bin_id, op, dest, to_xy=None, to_z=None):
                if time.monotonic() - started >= wall_budget:
                    raise StopRun('timed_out', 'wall_budget')
                if now() >= horizon:
                    raise StopRun('censored', 'horizon')
                begin = {'xy': list(world.robot['xy']), 'grip_z': world.robot['grip_z']}
                end = {'xy': list(to_xy if to_xy is not None else begin['xy']), 'grip_z': to_z if to_z is not None else begin['grip_z']}
                loaded = world.robot['cargo'] is not None
                timing = config['timing']
                if phase == 'MoveXY':
                    duration = timing['loaded_xy' if loaded else 'empty_xy']
                elif phase in ('Grip', 'Release'):
                    duration = timing[phase.lower()]
                else:
                    duration = abs(end['grip_z']-begin['grip_z']) * timing['loaded_vertical' if loaded else 'empty_vertical']
                if duration <= 0:
                    raise Rejected('nonpositive_phase')
                interval = {'id': f'p{len(intervals)}', 'operation': op, 'phase': phase, 'purpose': purpose,
                            'bin': bin_id, 'source': source, 'destination': dest, 'loaded': loaded,
                            'attached_bin': world.robot['cargo'], 'start': now(), 'due': now()+duration,
                            'from': begin, 'to': end, 'actual_end': None, 'end_seq': None,
                            'bin_from': [*begin['xy'], begin['grip_z']-0.5] if loaded else None,
                            'bin_to': [*end['xy'], end['grip_z']-0.5] if loaded else None,
                            'start_seq': len(records)}
                pre = world.revision
                world.start(interval)
                intervals.append(interval)
                record('phase_start', pre, phase_id=interval['id'], operation=op)
                remaining = horizon-now()
                if duration > remaining:
                    yield self.hold(remaining)
                    raise StopRun('censored', 'horizon_mid_phase')
                yield self.hold(duration)
                pre = world.revision
                world.complete(interval['id'])
                interval['actual_end'] = now()
                interval['end_seq'] = len(records)
                record('phase_complete', pre, phase_id=interval['id'], operation=op)
                if time.monotonic() - started >= wall_budget and world.terminal != 'completed':
                    raise StopRun('timed_out', 'wall_budget')

            def move(self, xy, purpose, bin_id, op, dest):
                for node in path(world.robot['xy'], xy):
                    yield from self.phase('MoveXY', purpose, bin_id, op, dest, to_xy=node)

            def process(self):
                nonlocal outcome, reason
                try:
                    count = 0
                    while world.terminal is None:
                        bin_id = world.stacks[source][-1]
                        purpose = 'target' if bin_id == target else 'blocker'
                        op = f'o{count}'
                        dest = 'W0' if purpose == 'target' else None
                        yield from self.move(config['stacks'][source]['xy'], purpose, bin_id, op, dest)
                        if purpose == 'blocker':
                            candidates, excluded = world.candidates(source)
                            ordered = ordered_candidates(candidates, policy)
                            if not ordered:
                                record('decision', decision_id=f'd{count}', source=source, bin=bin_id, candidates=[], excluded=excluded, proposal=None, validation={'accepted': False, 'reason': 'no_legal_destination'})
                                raise StopRun('infeasible', 'no_legal_destination')
                            dest, rev = (proposal(world, ordered) if proposal else (ordered[0]['stack'], world.revision))
                            try:
                                world.validate_proposal(source, dest, rev)
                            except Rejected as error:
                                record('rejection', decision_id=f'd{count}', source=source, bin=bin_id, candidates=ordered, excluded=excluded, observation_revision=rev, proposal=dest, validation={'accepted': False, 'reason': str(error)})
                                raise StopRun('policy_error', str(error))
                            record('decision', decision_id=f'd{count}', source=source, bin=bin_id, candidates=ordered, excluded=excluded, observation_revision=rev, proposal=dest, validation={'accepted': True, 'reason': 'legal_candidate'}, explanation='ascending_policy_key')
                        pre = world.revision
                        world.reserve(op, source, dest)
                        record('claim', pre, operation=op, destination=dest)
                        h = len(world.stacks[source])
                        yield from self.phase('LowerEmptyGripper', purpose, bin_id, op, dest, to_z=h)
                        yield from self.phase('Grip', purpose, bin_id, op, dest)
                        yield from self.phase('RaiseLoaded', purpose, bin_id, op, dest, to_z=5)
                        dest_xy = config['ws'] if dest == 'W0' else config['stacks'][dest]['xy']
                        yield from self.move(dest_xy, purpose, bin_id, op, dest)
                        z = 1 if dest == 'W0' else len(world.stacks[dest])+1
                        yield from self.phase('LowerLoaded', purpose, bin_id, op, dest, to_z=z)
                        yield from self.phase('Release', purpose, bin_id, op, dest)
                        if purpose == 'target':
                            outcome, reason = 'completed', 'ws_release_complete'
                            break
                        yield from self.phase('RetractEmptyGripper', purpose, bin_id, op, dest, to_z=5)
                        count += 1
                except StopRun as stop:
                    outcome, reason = stop.outcome, stop.reason
                except Exception as error:
                    outcome, reason = 'model_error', f'{type(error).__name__}: {error}'

        Trial(env=env)
        env.run()
    except Rejected as error:
        outcome, reason = 'invalid_input', str(error)
    except Exception as error:
        outcome, reason = 'model_error', f'{type(error).__name__}: {error}'
    if world:
        pre = world.revision
        if world.terminal != outcome:
            world.terminal = outcome
            world.revision += 1
        record('terminal', pre, outcome=outcome, reason=reason)
    else:
        record('terminal', outcome=outcome, reason=reason)
    summary = metrics(records, intervals, outcome)
    summary.update(outcome=outcome, reason=reason, stop_t=now(), last_trustworthy_seq=len(records)-1,
                   pending_phase=deepcopy(world.active) if world else None, valid=outcome != 'model_error',
                   wall_seconds=time.monotonic()-started)
    artifact = {'manifest': manifest, 'records': records, 'intervals': intervals, 'summary': summary}
    artifact['evidence_digest'] = normalized_digest(artifact)
    artifact['artifact_digest'] = digest(artifact)
    return artifact


def metrics(records, intervals, outcome):
    complete = [i for i in intervals if i['actual_end'] is not None]
    groups = {'empty_xy': [], 'loaded_xy': [], 'empty_vertical': [], 'loaded_vertical': [], 'grip_release': []}
    for i in complete:
        if i['phase'] == 'MoveXY':
            key = 'loaded_xy' if i['loaded'] else 'empty_xy'
        elif i['phase'] in ('Grip', 'Release'):
            key = 'grip_release'
        else:
            key = 'loaded_vertical' if i['loaded'] else 'empty_vertical'
        groups[key].append(i)
    durations = {k: sum(i['actual_end']-i['start'] for i in v) for k,v in groups.items()}
    partial = next((i for i in intervals if i['actual_end'] is None), None)
    stop = records[-1]['t']
    return {'definition': 'm1-metrics-v1', 'completion_ms': stop if outcome == 'completed' else None,
            'blocker_transfers': sum(i['phase']=='Release' and i['purpose']=='blocker' for i in complete),
            'duration_ms': durations,
            'xy_distance': {k: len(groups[k]) for k in ('empty_xy','loaded_xy')},
            'observed_partial_xy': (stop-partial['start'])/(partial['due']-partial['start']) if partial and partial['phase']=='MoveXY' else 0,
            'metric_refs': {k: [i['end_seq'] for i in v] for k,v in groups.items()},
            'blocker_refs': [i['end_seq'] for i in complete if i['phase']=='Release' and i['purpose']=='blocker'],
            'completion_ref': records[-2]['seq'] if outcome == 'completed' else None}


def normalized_digest(artifact):
    m = artifact['manifest']
    manifest = {k:v for k,v in m.items() if k not in ('run_id','source_identity','dependencies')}
    records = [{k:v for k,v in r.items() if k != 'run_id'} for r in artifact['records']]
    summary = {k:v for k,v in artifact['summary'].items() if k != 'wall_seconds'}
    return digest({'manifest': manifest, 'records': records, 'intervals': artifact['intervals'], 'summary': summary})
