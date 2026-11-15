"""Model-agnostic destination decisions over the authoritative persistent S2 process.

Contexts contain current observables only. Time is raw milliseconds, with no RL
reward/termination mapping. Saved environment episodes are not native S2 results.
"""
from copy import deepcopy
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from .domain import POLICIES, S2_POLICIES, RANDOM_POLICY, Rejected, digest, ordered_candidates
from .policies import observe, select_policy
from .s2 import _start_trajectory, implementation_identity, make_spec

ACTIONS = tuple(f'S{i}' for i in range(9))
SCHEMA = 'asrs-destination-episode-v1'


def freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    return value


@dataclass(frozen=True)
class PolicyIdentity:
    id: str
    implementation: str
    # Reserved provenance hook for later frozen models; no inference is performed.
    checkpoint_digest: str | None = None
    selection_seed: int | None = None

    def __post_init__(self):
        if not isinstance(self.id, str) or not isinstance(self.implementation, str) or not self.id or not self.implementation:
            raise ValueError('policy_identity_required')
        if self.checkpoint_digest is not None and (not isinstance(self.checkpoint_digest, str) or len(self.checkpoint_digest) != 64 or
                any(c not in '0123456789abcdef' for c in self.checkpoint_digest)):
            raise ValueError('invalid_checkpoint_digest')


@dataclass(frozen=True)
class DecisionContext:
    revision: int
    time_ms: int
    target: str
    blocker: str
    source: str
    state: object
    legal_candidates: tuple[str, ...]
    action_ids: tuple[str, ...]
    legal_mask: tuple[bool, ...]


@dataclass(frozen=True)
class Transition:
    context: DecisionContext | None
    elapsed_ms: int
    outcome: str
    reason: str | None = None


class BaselinePolicy:
    """Delegate ranking and selection to the existing Domain/policies functions."""
    def __init__(self, policy=POLICIES[0], *, policy_seed=0):
        if policy not in S2_POLICIES:
            raise Rejected('unknown_policy')
        if not isinstance(policy_seed, int) or isinstance(policy_seed, bool) or policy_seed < 0:
            raise Rejected('invalid_policy_seed')
        self.policy = policy
        self.policy_seed = policy_seed
        files = ('domain.py', 'policies.py', 'environment.py')
        self.identity = PolicyIdentity(policy, digest({
            p: sha256(Path(__file__).with_name(p).read_bytes()).hexdigest() for p in files}), selection_seed=policy_seed if policy == RANDOM_POLICY else None)

    def __call__(self, context):
        sx, sy = context.state['robot']['xy']
        candidates = []
        for name in context.legal_candidates:
            rank = ACTIONS.index(name)
            candidates.append({'stack': name, 'rank': rank,
                               'free': 4-len(context.state['stacks'][name]),
                               'distance': abs(sx-rank % 3)+abs(sy-rank // 3)})
        return select_policy(observe(context.revision, ordered_candidates(candidates, self.policy)),
                             self.policy, self.policy_seed)[0]


class RelocationEnvironment:
    def __init__(self, identity: PolicyIdentity, *, horizon_ms=10_000_000, wall_seconds=60):
        if not isinstance(identity, PolicyIdentity):
            raise TypeError('PolicyIdentity required')
        if identity.id in S2_POLICIES and identity != BaselinePolicy(identity.id, policy_seed=identity.selection_seed if identity.selection_seed is not None else 0).identity:
            raise Rejected('reserved_baseline_identity_mismatch')
        self._identity = identity
        self._horizon, self._wall = horizon_ms, wall_seconds
        self._ready = False
        self._observed_stop = None

    def reset(self, resolved_scenario, workload):
        # Baseline ordering preserves the historical event serialization exactly.
        # Custom policies use stable Nearest ordering solely in private event data;
        # their artifacts always carry the supplied custom identity and own schema.
        ordering = self._identity.id if self._identity.id in S2_POLICIES else POLICIES[0]
        self._spec = make_spec(scenario=resolved_scenario, workload=workload, policy=ordering,
                               horizon=self._horizon, wall_budget=self._wall,
                               policy_seed=self._identity.selection_seed or 0)
        self._context = None
        self._actions = []
        self._intervals = []
        self._prefix = 0
        self._tail = 0
        self._result = None
        self._env, self._world, self._executor, self._advance, self._finish = _start_trajectory(
            self._spec, decision=self._pause, observed_stop=self._observed_stop,
            decision_identity=asdict(self._identity) if self._identity.id not in S2_POLICIES else None)
        self._ready = True
        self._advance()
        elapsed = int(self._env.now())
        if self._context is not None:
            self._prefix = elapsed
            return Transition(self._context, elapsed, 'decision')
        self._tail = elapsed
        return self._complete(elapsed)

    def _pause(self, executor, target, source, blocker):
        candidates = {c['stack'] for c in self._world.candidates(source)[0]}
        legal = tuple(s for s in ACTIONS if s in candidates)
        self._context = DecisionContext(self._world.revision, int(self._env.now()), target,
            blocker, source, freeze(self._world.snapshot()), legal, ACTIONS,
            tuple(s in legal for s in ACTIONS))
        yield executor.passivate()
        return self._destination, self._context_revision

    def step(self, destination_stack_id):
        if not self._ready or self._context is None or self._result is not None:
            raise RuntimeError('no_pending_decision')
        context = self._context
        # Validate before scheduling, event recording, clock advance or mutation.
        if not isinstance(destination_stack_id, str) or destination_stack_id not in context.legal_candidates:
            return Transition(context, 0, 'illegal_action', 'noncandidate')
        self._world.validate_proposal(context.source, destination_stack_id, context.revision)
        if self._identity.id in S2_POLICIES:
            candidates = ordered_candidates(self._world.candidates(context.source)[0], self._identity.id)
            expected, _ = select_policy(observe(context.revision, candidates), self._identity.id,
                                        self._identity.selection_seed or 0)
            if destination_stack_id != expected:
                return Transition(context, 0, 'policy_mismatch', 'reserved_policy_action_mismatch')
        self._actions.append({'time_ms': context.time_ms, 'revision': context.revision,
                              'destination': destination_stack_id})
        self._destination, self._context_revision = destination_stack_id, context.revision
        self._context = None
        self._executor.activate()
        self._advance()
        elapsed = int(self._env.now())-context.time_ms
        if self._context is not None:
            self._intervals.append(elapsed)
            return Transition(self._context, elapsed, 'decision')
        self._tail = elapsed
        return self._complete(elapsed)

    def _complete(self, elapsed):
        result = self._finish()
        summary = result['summary']
        ledger = {'prefix_ms': self._prefix, 'decision_interval_ms': self._intervals,
                  'terminal_tail_ms': self._tail}
        assert self._prefix+sum(self._intervals)+self._tail == summary['stop_t']
        self._result = {'schema': SCHEMA, 'policy': asdict(self._identity),
            'implementation': implementation_identity(),
            'inputs': {'scenario': deepcopy(self._spec['scenario']),
                       'workload': list(self._spec['workload']),
                       'scenario_hash': self._spec['initial_hash'],
                       'workload_hash': self._spec['workload_hash'],
                       'stops': deepcopy(self._spec['stops'])},
            'actions': self._actions, 'ledger': ledger,
            'tasks': result['tasks'], 'summary': summary, 'digests': result['digests'],
            'final_state': self._world.snapshot(), 'observed_stop': result['observed_stop']}
        self._result['episode_digest'] = digest(self._result)
        outcome = {'infeasible': 'no_legal_move', 'censored': 'simulated_horizon',
                   'timed_out': 'wall_time_interruption'}.get(summary['outcome'], summary['outcome'])
        return Transition(None, elapsed, outcome, summary['reason'])

    @property
    def result(self):
        if self._result is None:
            raise RuntimeError('episode_not_finished')
        return deepcopy(self._result)


def run_baseline(scenario, workload, policy=POLICIES[0], *, policy_seed=0):
    adapter = BaselinePolicy(policy, policy_seed=policy_seed)
    env = RelocationEnvironment(adapter.identity)
    transition = env.reset(scenario, workload)
    while transition.context is not None:
        transition = env.step(adapter(transition.context))
    return env.result


def replay_actions(episode):
    """Consume recorded destinations, never call or reconstruct a policy/model."""
    if episode.get('schema') != SCHEMA or digest({k:v for k,v in episode.items() if k != 'episode_digest'}) != episode.get('episode_digest'):
        raise Rejected('episode_hash_or_schema')
    inputs = episode['inputs']
    if digest(inputs['scenario']) != inputs['scenario_hash'] or digest(inputs['workload']) != inputs['workload_hash']:
        raise Rejected('episode_input_hash')
    actual = implementation_identity()
    if any(episode['implementation'][k] != actual[k] for k in ('source_digest', 'python', 'salabim', 'lock_digest')):
        raise Rejected('implementation_or_dependencies_unavailable')
    env = RelocationEnvironment(PolicyIdentity(**episode['policy']),
        horizon_ms=inputs['stops']['horizon_ms'], wall_seconds=inputs['stops']['wall_seconds'])
    if episode['summary']['outcome'] == 'timed_out':
        env._observed_stop = episode['observed_stop']
    transition = env.reset(inputs['scenario'], inputs['workload'])
    for action in episode['actions']:
        c = transition.context
        if c is None or c.time_ms != action['time_ms'] or c.revision != action['revision']:
            raise Rejected('recorded_action_context_mismatch')
        transition = env.step(action['destination'])
        if transition.outcome in ('illegal_action', 'policy_mismatch'):
            raise Rejected('recorded_'+transition.outcome)
    if transition.context is not None:
        raise Rejected('recorded_actions_exhausted')
    result = env.result
    if any(result[k] != episode[k] for k in ('digests', 'tasks', 'summary', 'final_state', 'ledger', 'actions')):
        raise Rejected('recorded_action_result_mismatch')
    return result
