from copy import deepcopy
from dataclasses import FrozenInstanceError, fields
import pytest

from asrs.domain import POLICIES, World, Rejected, digest, fixture
from asrs.environment import (ACTIONS, BaselinePolicy, DecisionContext, PolicyIdentity,
                              RelocationEnvironment, replay_actions, run_baseline)
from asrs.s2 import make_spec, run_trajectory
from asrs.study_design import resolve_case


@pytest.mark.parametrize('case', ['Reference', 'O50', 'Skew'])
@pytest.mark.parametrize('seed', [0, 1, 7])
@pytest.mark.parametrize('policy', POLICIES)
def test_100_task_exact_parity(case, seed, policy):
    resolved = resolve_case(case, seed)
    assert_parity(resolved['scenario'], resolved['workload'], policy)


def assert_parity(scenario, workload, policy):
    canonical, trace = run_trajectory(make_spec(scenario=scenario, workload=workload, policy=policy), trace=True)
    decisions = [r for r in trace['records'] if r['kind'] == 'decision']
    adapter = BaselinePolicy(policy)
    env = RelocationEnvironment(adapter.identity)
    t = env.reset(scenario, workload)
    count = 0
    while t.context is not None:
        c = t.context
        world = World(scenario)
        world.stacks = {s:list(b) for s,b in c.state['stacks'].items()}
        world.robot = dict(c.state['robot'])
        world.claims = dict(c.state['claims'])
        legal = {x['stack'] for x in world.candidates(c.source)[0]}
        assert set(c.legal_candidates) == legal
        assert c.action_ids == ACTIONS
        assert c.legal_mask == tuple(s in legal for s in ACTIONS)
        destination = adapter(c)
        decision = decisions[count]
        assert (destination, c.revision, c.time_ms) == (decision['proposal'], decision['observation_revision'], decision['t'])
        t = env.step(destination)
        count += 1
    result = env.result
    assert t.outcome == 'completed'
    assert count == len(decisions)
    assert result['summary'] == canonical['summary']
    assert result['tasks'] == canonical['tasks']
    assert result['digests'] == canonical['digests']
    assert result['final_state'] == trace['records'][-1]['snapshot']
    ledger = result['ledger']
    assert ledger['prefix_ms']+sum(ledger['decision_interval_ms'])+ledger['terminal_tail_ms'] == canonical['summary']['completion_ms']
    assert replay_actions(result)['digests'] == result['digests']
    return result


@pytest.mark.parametrize('policy', POLICIES)
def test_ledger_zero_prefix_intervals_and_tail(policy):
    result = assert_parity(fixture(), ['B03'], policy)
    assert result['actions'] == []
    assert result['ledger'] == {'prefix_ms':0, 'decision_interval_ms':[], 'terminal_tail_ms':21000}
    result = assert_parity(fixture(), ['B03','B00'], policy)
    assert result['ledger']['prefix_ms'] == 21000
    assert len(result['actions']) == 3
    assert len(result['ledger']['decision_interval_ms']) == 2
    assert result['ledger']['terminal_tail_ms'] > 0


def test_immutable_private_context_and_atomic_invalid_action():
    adapter = BaselinePolicy()
    env = RelocationEnvironment(adapter.identity)
    t = env.reset(fixture(), ['B00','B26'])
    c = t.context
    assert {f.name for f in fields(DecisionContext)} == {
        'revision','time_ms','target','blocker','source','state','legal_candidates','action_ids','legal_mask'}
    with pytest.raises(FrozenInstanceError): c.target = 'B99'
    with pytest.raises(TypeError): c.state['robot']['xy'][0] = 100
    with pytest.raises(TypeError): c.state['stacks']['S0'] = ()
    before = env._world.snapshot()
    now = env._env.now()
    for action in ['S0','W0','S99',None,0,[]]:
        rejected = env.step(action)
        assert rejected.outcome == 'illegal_action' and rejected.elapsed_ms == 0
        assert rejected.context is c
        assert env._world.snapshot() == before and env._env.now() == now
    # The same pending decision remains usable; no phantom action is recorded.
    env.step(adapter(c))
    assert len(env._actions) == 1


def test_custom_identity_and_recorded_action_replay():
    baseline = BaselinePolicy()
    identity = PolicyIdentity('custom-demo-v1','original-synthetic-policy-v1', 'a'*64)
    env = RelocationEnvironment(identity)
    t = env.reset(fixture(), ['B03','B00'])
    while t.context:
        t = env.step(baseline(t.context))
    result = env.result
    assert result['schema'] == 'asrs-destination-episode-v1'
    assert result['policy']['id'] == 'custom-demo-v1'
    assert 'specification' not in result
    assert replay_actions(result)['policy'] == result['policy']
    bad = deepcopy(result)
    bad['actions'].pop()
    bad['episode_digest'] = digest({k:v for k,v in bad.items() if k != 'episode_digest'})
    with pytest.raises(Rejected, match='exhausted'): replay_actions(bad)
    bad = deepcopy(result); bad['actions'][0]['destination'] = 'S0'
    with pytest.raises(Rejected, match='hash'): replay_actions(bad)


def test_independent_interleaved_environments():
    baseline = BaselinePolicy()
    envs = [RelocationEnvironment(baseline.identity) for _ in range(2)]
    transitions = [e.reset(fixture(), ['B00','B03','B26']) for e in envs]
    while any(t.context for t in transitions):
        for i,e in enumerate(envs):
            if transitions[i].context:
                transitions[i] = e.step(baseline(transitions[i].context))
    assert envs[0].result['digests'] == envs[1].result['digests']
    assert envs[0].result['final_state'] == envs[1].result['final_state']
    assert envs[0].result['digests'] == run_baseline(fixture(), ['B00','B03','B26'])['digests']


@pytest.mark.parametrize('scenario,workload,horizon,outcome', [
    (fixture((4,)*9), ['B00'],10_000_000,'no_legal_move'),
    (fixture(), ['B03','B00'],11500,'simulated_horizon'),
    (fixture(), ['B00'],500,'simulated_horizon'),
])
def test_raw_outcomes(scenario, workload, horizon, outcome):
    baseline = BaselinePolicy()
    env = RelocationEnvironment(baseline.identity, horizon_ms=horizon)
    t = env.reset(scenario,workload)
    while t.context:
        t = env.step(baseline(t.context))
    assert t.outcome == outcome
    assert env.result['digests'] == run_trajectory(make_spec(
        scenario=scenario,workload=workload,horizon=horizon))['digests']


def test_invalid_inputs_and_wall_interruption():
    env = RelocationEnvironment(BaselinePolicy().identity,wall_seconds=1e-12)
    with pytest.raises(Rejected): env.reset(fixture(), ['B99'])
    t = env.reset(fixture(), ['B00'])
    assert t.outcome == 'wall_time_interruption'
    assert replay_actions(env.result)['digests'] == env.result['digests']
    with pytest.raises(RuntimeError): env.step('S4')


def test_model_failure_is_not_policy_failure(monkeypatch):
    import asrs.runtime as runtime
    def fail(*args): raise RuntimeError('synthetic_failure')
    env = RelocationEnvironment(BaselinePolicy().identity)
    monkeypatch.setattr(runtime.Executor, 'move', fail)
    t = env.reset(fixture(), ['B00'])
    assert t.outcome == 'model_error'
    assert 'synthetic_failure' in t.reason


def test_reserved_baseline_identity_and_replay_never_calls_policy(monkeypatch):
    with pytest.raises(Rejected, match='reserved_baseline'):
        RelocationEnvironment(PolicyIdentity(POLICIES[0],'a-custom-policy'))
    result = run_baseline(fixture(), ['B00'])
    def forbidden(*args): raise AssertionError('replay must consume actions')
    monkeypatch.setattr(BaselinePolicy,'__call__',forbidden)
    assert replay_actions(result)['digests'] == result['digests']


def test_saved_context_and_detached_inputs_do_not_follow_world_mutation():
    scenario, requests = fixture(), ['B00','B03']
    adapter = BaselinePolicy()
    env = RelocationEnvironment(adapter.identity)
    t = env.reset(scenario,requests)
    c = t.context
    stacks = c.state['stacks']
    frozen_before = tuple(stacks.items())
    scenario['stacks']['S0']['bins'].clear()
    requests.clear()
    t = env.step(adapter(c))
    assert tuple(stacks.items()) == frozen_before
    while t.context:
        t = env.step(adapter(t.context))
    assert env.result['summary']['completed'] == 2


def test_wall_interruption_after_a_recorded_decision_replays_logical_cutoff(monkeypatch):
    import asrs.s2 as s2
    clock = [0.0]
    adapter = BaselinePolicy()
    env = RelocationEnvironment(adapter.identity,wall_seconds=1)
    with monkeypatch.context() as m:
        m.setattr(s2.time,'monotonic',lambda:clock[0])
        t = env.reset(fixture(), ['B00'])
        assert t.context is not None
        clock[0] = 2.0
        t = env.step(adapter(t.context))
    assert t.outcome == 'wall_time_interruption'
    assert len(env.result['actions']) == 1
    assert replay_actions(env.result)['digests'] == env.result['digests']


def test_custom_actions_drive_authoritative_physics_without_baseline_selection():
    identity = PolicyIdentity('last-legal-stack-v1','synthetic-test-policy-v1')
    env = RelocationEnvironment(identity)
    t = env.reset(fixture(), ['B00','B03','B26'])
    while t.context:
        t = env.step(max(t.context.legal_candidates))
    episode = env.result
    canonical,trace = run_trajectory(make_spec(workload=['B00','B03','B26']),trace=True,
        proposal=lambda o,c:(max(x['stack'] for x in c),o.revision))
    assert episode['tasks'] == canonical['tasks']
    assert episode['summary'] == canonical['summary']
    assert episode['final_state'] == trace['records'][-1]['snapshot']
    assert episode['digests']['state'] == canonical['digests']['state']
    assert episode['digests']['metrics'] == canonical['digests']['metrics']
    assert episode['digests']['events'] != canonical['digests']['events']  # custom provenance
    assert episode['actions'] != run_baseline(fixture(),['B00','B03','B26'])['actions']
    assert replay_actions(episode)['digests'] == episode['digests']


@pytest.mark.parametrize('policy', POLICIES)
def test_reserved_policy_rejects_legal_but_misattributed_action_atomically(policy):
    adapter = BaselinePolicy(policy)
    env = RelocationEnvironment(adapter.identity)
    t = env.reset(fixture(), ['B00'])
    c = t.context
    expected = adapter(c)
    wrong = next(s for s in c.legal_candidates if s != expected)
    snapshot, now, actions = env._world.snapshot(), env._env.now(), list(env._actions)
    rejected = env.step(wrong)
    assert rejected.outcome == 'policy_mismatch'
    assert rejected.reason == 'reserved_policy_action_mismatch'
    assert rejected.context is c and rejected.elapsed_ms == 0
    assert env._world.snapshot() == snapshot and env._env.now() == now
    assert env._actions == actions
    env.step(expected)
    assert env._actions[0]['destination'] == expected


def test_replay_rejects_rehashed_legal_action_under_reserved_policy_identity():
    adapter = BaselinePolicy()
    env = RelocationEnvironment(adapter.identity)
    c = env.reset(fixture(), ['B00']).context
    wrong = next(s for s in c.legal_candidates if s != adapter(c))
    result = run_baseline(fixture(), ['B00'])
    result['actions'][0]['destination'] = wrong
    result['episode_digest'] = digest({k:v for k,v in result.items() if k != 'episode_digest'})
    with pytest.raises(Rejected, match='recorded_policy_mismatch'):
        replay_actions(result)
