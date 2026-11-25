from copy import deepcopy
from dataclasses import FrozenInstanceError
import pytest

from asrs.simulation.domain import World, Rejected, digest, fixture
from asrs.strategies.relocation import POLICIES
from asrs.strategies.contracts import ACTIONS
from asrs.strategies.relocation import create_strategy, Nearest
from asrs.training.environment import (
    RelocationEnvironment,
    replay_actions,
    run_baseline,
)
from asrs.simulation.persistent import make_spec, run_trajectory
from asrs.scenarios.controlled import resolve_case


@pytest.mark.parametrize("case", ["Reference", "O50", "Skew"])
@pytest.mark.parametrize("seed", [0])
@pytest.mark.parametrize("policy", POLICIES)
def test_100_task_exact_parity(case, seed, policy):
    resolved = resolve_case(case, seed)
    assert_parity(resolved["scenario"], resolved["workload"], policy)


def assert_parity(scenario, workload, policy):
    canonical, trace = run_trajectory(
        make_spec(scenario=scenario, workload=workload, policy=policy), trace=True
    )
    decisions = [r for r in trace["records"] if r["kind"] == "decision"]
    adapter = create_strategy(policy)
    env = RelocationEnvironment(adapter.id)
    t = env.reset(scenario, workload)
    count = 0
    while t.context is not None:
        c = t.context
        world = World(scenario)
        world.stacks = {s: list(b) for s, b in c.state["stacks"].items()}
        world.robot = dict(c.state["robot"])
        world.claims = dict(c.state["claims"])
        legal = {x["stack"] for x in world.candidates(c.source)[0]}
        assert set(c.legal_candidates) == legal
        sx, sy = c.stack_positions[c.source]
        assert set(c.stack_distances) == set(ACTIONS)
        for stack, (x, y) in c.stack_positions.items():
            assert c.stack_distances[stack] == abs(x - sx) + abs(y - sy)
        for candidate in c.candidates:
            assert candidate.distance == c.stack_distances[candidate.stack]
        assert c.action_ids == ACTIONS
        assert c.legal_mask == tuple(s in legal for s in ACTIONS)
        destination = adapter(c)
        decision = decisions[count]
        assert (destination, c.revision, c.time_ms) == (
            decision["proposal"],
            decision["observation_revision"],
            decision["t"],
        )
        t = env.step(destination)
        count += 1
    result = env.result
    assert t.outcome == "completed"
    assert count == len(decisions)
    assert result["summary"] == canonical["summary"]
    assert result["tasks"] == canonical["tasks"]
    assert result["digests"] == canonical["digests"]
    assert result["final_state"] == trace["records"][-1]["snapshot"]
    ledger = result["ledger"]
    assert (
        ledger["prefix_ms"]
        + sum(ledger["decision_interval_ms"])
        + ledger["terminal_tail_ms"]
        == canonical["summary"]["completion_ms"]
    )
    assert replay_actions(result)["digests"] == result["digests"]
    return result


@pytest.mark.parametrize("policy", POLICIES)
def test_ledger_zero_prefix_intervals_and_tail(policy):
    result = assert_parity(fixture(), ["B03"], policy)
    assert result["actions"] == []
    assert result["ledger"] == {
        "prefix_ms": 0,
        "decision_interval_ms": [],
        "terminal_tail_ms": 21000,
    }
    result = assert_parity(fixture(), ["B03", "B00"], policy)
    assert result["ledger"]["prefix_ms"] == 21000
    assert len(result["actions"]) == 3
    assert len(result["ledger"]["decision_interval_ms"]) == 2
    assert result["ledger"]["terminal_tail_ms"] > 0


def test_immutable_private_context_and_atomic_invalid_action():
    adapter = create_strategy(POLICIES[0])
    env = RelocationEnvironment(adapter.id)
    t = env.reset(fixture(), ["B00", "B26"])
    c = t.context
    with pytest.raises(FrozenInstanceError):
        c.target = "B99"
    # Snapshots are plain data, detached from the simulation.
    before_state = env._world.snapshot()
    c.state["robot"]["xy"][0] = 100
    c.state["stacks"]["S0"].clear()
    assert env._world.snapshot() == before_state
    before = env._world.snapshot()
    now = env._env.now()
    for action in ["S0", "W0", "S99", None, 0, []]:
        rejected = env.step(action)
        assert rejected.outcome == "illegal_action" and rejected.elapsed_ms == 0
        assert rejected.context is c
        assert env._world.snapshot() == before and env._env.now() == now
    # The same pending decision remains usable; no phantom action is recorded.
    env.step(adapter(c))
    assert len(env._actions) == 1


def test_custom_identity_and_recorded_action_replay():
    baseline = create_strategy(POLICIES[0])
    policy_id = "custom-demo-v1"
    env = RelocationEnvironment(policy_id)
    t = env.reset(fixture(), ["B03", "B00"])
    while t.context:
        t = env.step(baseline(t.context))
    result = env.result
    assert result["schema"] == "asrs-destination-episode-v1"
    assert result["policy_id"] == "custom-demo-v1"
    assert "specification" not in result
    assert replay_actions(result)["policy_id"] == result["policy_id"]
    bad = deepcopy(result)
    bad["actions"].pop()
    bad["episode_digest"] = digest(
        {k: v for k, v in bad.items() if k != "episode_digest"}
    )
    with pytest.raises(Rejected, match="exhausted"):
        replay_actions(bad)
    bad = deepcopy(result)
    bad["actions"][0]["destination"] = "S0"
    with pytest.raises(Rejected, match="hash"):
        replay_actions(bad)


def test_independent_interleaved_environments():
    baseline = create_strategy(POLICIES[0])
    envs = [RelocationEnvironment(baseline.id) for _ in range(2)]
    transitions = [e.reset(fixture(), ["B00", "B03", "B26"]) for e in envs]
    while any(t.context for t in transitions):
        for i, e in enumerate(envs):
            if transitions[i].context:
                transitions[i] = e.step(baseline(transitions[i].context))
    assert envs[0].result["digests"] == envs[1].result["digests"]
    assert envs[0].result["final_state"] == envs[1].result["final_state"]
    assert (
        envs[0].result["digests"]
        == run_baseline(fixture(), ["B00", "B03", "B26"])["digests"]
    )


@pytest.mark.parametrize(
    "scenario,workload,horizon,outcome",
    [
        (fixture((4,) * 9), ["B00"], 10_000_000, "no_legal_move"),
        (fixture(), ["B03", "B00"], 11500, "simulated_horizon"),
        (fixture(), ["B00"], 500, "simulated_horizon"),
    ],
)
def test_raw_outcomes(scenario, workload, horizon, outcome):
    baseline = create_strategy(POLICIES[0])
    env = RelocationEnvironment(baseline.id, horizon_ms=horizon)
    t = env.reset(scenario, workload)
    while t.context:
        t = env.step(baseline(t.context))
    assert t.outcome == outcome
    assert (
        env.result["digests"]
        == run_trajectory(
            make_spec(scenario=scenario, workload=workload, horizon=horizon)
        )["digests"]
    )


def test_invalid_inputs_and_wall_interruption():
    env = RelocationEnvironment(create_strategy(POLICIES[0]).id, wall_seconds=1e-12)
    with pytest.raises(Rejected):
        env.reset(fixture(), ["B99"])
    t = env.reset(fixture(), ["B00"])
    assert t.outcome == "wall_time_interruption"
    assert replay_actions(env.result)["digests"] == env.result["digests"]
    with pytest.raises(RuntimeError):
        env.step("S4")


def test_model_failure_is_not_policy_failure(monkeypatch):
    import asrs.simulation.executor as runtime

    def fail(*args):
        raise RuntimeError("synthetic_failure")

    env = RelocationEnvironment(create_strategy(POLICIES[0]).id)
    monkeypatch.setattr(runtime.Executor, "move", fail)
    t = env.reset(fixture(), ["B00"])
    assert t.outcome == "model_error"
    assert "synthetic_failure" in t.reason


def test_replay_never_calls_policy(monkeypatch):
    result = run_baseline(fixture(), ["B00"])

    def forbidden(*args):
        raise AssertionError("replay must consume actions")

    monkeypatch.setattr(Nearest, "__call__", forbidden)
    assert replay_actions(result)["digests"] == result["digests"]


def test_saved_context_and_detached_inputs_do_not_follow_world_mutation():
    scenario, requests = fixture(), ["B00", "B03"]
    adapter = create_strategy(POLICIES[0])
    env = RelocationEnvironment(adapter.id)
    t = env.reset(scenario, requests)
    c = t.context
    stacks = c.state["stacks"]
    frozen_before = tuple(stacks.items())
    scenario["stacks"]["S0"]["bins"].clear()
    requests.clear()
    t = env.step(adapter(c))
    assert tuple(stacks.items()) == frozen_before
    while t.context:
        t = env.step(adapter(t.context))
    assert env.result["summary"]["completed"] == 2


def test_wall_interruption_after_a_recorded_decision_replays_logical_cutoff(
    monkeypatch,
):
    import asrs.simulation.persistent as persistent

    clock = [0.0]
    adapter = create_strategy(POLICIES[0])
    env = RelocationEnvironment(adapter.id, wall_seconds=1)
    with monkeypatch.context() as m:
        m.setattr(persistent.time, "monotonic", lambda: clock[0])
        t = env.reset(fixture(), ["B00"])
        assert t.context is not None
        clock[0] = 2.0
        t = env.step(adapter(t.context))
    assert t.outcome == "wall_time_interruption"
    assert len(env.result["actions"]) == 1
    assert replay_actions(env.result)["digests"] == env.result["digests"]


def test_custom_actions_drive_authoritative_physics_without_baseline_selection():
    policy_id = "last-legal-stack-v1"
    env = RelocationEnvironment(policy_id)
    t = env.reset(fixture(), ["B00", "B03", "B26"])
    while t.context:
        t = env.step(max(t.context.legal_candidates))
    episode = env.result
    canonical, trace = run_trajectory(
        make_spec(workload=["B00", "B03", "B26"]),
        trace=True,
        proposal=lambda o: (max(o.legal_candidates), o.revision),
    )
    assert episode["tasks"] == canonical["tasks"]
    assert episode["summary"] == canonical["summary"]
    assert episode["final_state"] == trace["records"][-1]["snapshot"]
    assert episode["digests"]["state"] == canonical["digests"]["state"]
    assert episode["digests"]["metrics"] == canonical["digests"]["metrics"]
    assert (
        episode["digests"]["events"] != canonical["digests"]["events"]
    )  # custom provenance
    assert (
        episode["actions"] != run_baseline(fixture(), ["B00", "B03", "B26"])["actions"]
    )
    assert replay_actions(episode)["digests"] == episode["digests"]


def test_environment_accepts_legal_action_under_caller_supplied_policy_id():
    env = RelocationEnvironment("my-experiment")
    context = env.reset(fixture(), ["B00"]).context
    destination = context.legal_candidates[-1]
    env.step(destination)
    assert env._actions[0]["destination"] == destination


def test_context_positions_cover_all_actions_and_match_candidate_distances():
    adapter = Nearest()
    env = RelocationEnvironment(adapter.id)
    context = env.reset(fixture(), ["B00"]).context

    assert set(context.stack_positions) == set(context.action_ids)
    assert context.source == "S0"
    sx, sy = context.stack_positions[context.source]
    distances = tuple(
        abs(x - sx) + abs(y - sy)
        for x, y in (context.stack_positions[stack] for stack in context.action_ids)
    )
    assert distances == (0, 1, 2, 1, 2, 3, 2, 3, 4)
    assert tuple(context.stack_distances[stack] for stack in context.action_ids) == distances
    assert not context.legal_mask[0]  # Source still has geometry, but is illegal.
    assert not context.legal_mask[1]  # Full S1 still has geometry too.
    for candidate in context.candidates:
        assert candidate.distance == distances[context.action_ids.index(candidate.stack)]


def test_context_position_edits_do_not_change_geometry_or_later_contexts():
    scenario = fixture()
    expected = {
        stack: tuple(data["xy"]) for stack, data in scenario["stacks"].items()
    }
    adapter = Nearest()
    env = RelocationEnvironment(adapter.id)
    context = env.reset(scenario, ["B00"]).context
    destination = adapter(context)
    context.stack_positions["S0"] = (100, 100)
    context.stack_positions.pop("S8")

    next_context = env.step(destination).context
    assert next_context is not None
    assert next_context.stack_positions == expected
    assert {
        stack: tuple(data["xy"]) for stack, data in env._world.config["stacks"].items()
    } == expected
    assert {
        stack: tuple(data["xy"]) for stack, data in scenario["stacks"].items()
    } == expected
    scenario["stacks"]["S0"]["xy"][0] = 99
    assert next_context.stack_positions == expected


def test_context_distance_edits_do_not_change_simulation_or_later_contexts():
    adapter = Nearest()
    env = RelocationEnvironment(adapter.id)
    context = env.reset(fixture(), ["B00"]).context
    destination = adapter(context)
    expected = dict(context.stack_distances)
    context.stack_distances[context.source] = 100
    context.stack_distances.pop(destination)
    assert env._world.stack_distances(context.source) == expected
    assert adapter(context) == destination

    next_context = env.step(destination).context
    assert next_context is not None
    assert next_context.stack_distances == expected
