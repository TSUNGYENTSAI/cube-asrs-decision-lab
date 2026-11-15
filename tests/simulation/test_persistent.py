from copy import deepcopy
import pytest
from asrs.simulation.domain import digest, fixture, Rejected
from asrs.strategies.relocation import POLICIES
from asrs.simulation.persistent import (
    make_spec,
    run_trajectory,
    replay,
    save_result,
    read_result,
    validate_result,
)
from asrs.experiments.artifacts import ArtifactError


def test_persistent_tasks_and_source_change():
    result, trace = run_trajectory(
        make_spec(workload=["B00", "B03", "B03"]), trace=True
    )
    tasks = result["tasks"]
    assert tasks[0]["source"] == "S0" and tasks[1]["source"] == "S4"
    assert tasks[1]["depth"] == 0 and tasks[2]["source"] == tasks[1]["source"]
    assert tasks[1]["start_t"] == tasks[0]["end_t"]
    for record in trace["records"]:
        s = record["snapshot"]
        bins = [b for stack in s["stacks"].values() for b in stack] + [
            b for b in [s["ws"], s["robot"]["cargo"]] if b
        ]
        assert len(bins) == len(set(bins)) == 27
        if record["kind"] == "task_completed":
            assert sum(map(len, s["stacks"].values())) == 27
            assert not s["claims"] and not s["locks"] and not s["active"]
            assert s["ws"] is None and s["robot"]["grip_z"] == 5
    assert len({i["id"] for i in trace["intervals"]}) == len(trace["intervals"])
    assert replay(result)["status"] == "verified"


@pytest.mark.parametrize("policy", POLICIES)
def test_top_cycle_oracle_and_independent_prefix(policy):
    from asrs.simulation.independent import run_trial

    result, trace = run_trajectory(
        make_spec(policy=policy, workload=["B03"]), trace=True
    )
    assert result["tasks"][0]["retrieval_ms"] == 11000
    assert result["summary"]["completion_ms"] == 21000
    assert result["tasks"][0]["return_ms"] == 10000
    independent = run_trial("B03", policy)
    # Task ledger offsets differ, physical movement/custody/timing must not.
    fields = (
        "phase",
        "source",
        "destination",
        "start",
        "due",
        "from",
        "to",
        "attached_bin",
    )
    prefix = [i for i in trace["intervals"] if i["purpose"] != "return"]
    assert [{k: i[k] for k in fields} for i in prefix] == [
        {k: i[k] for k in fields} for i in independent["intervals"]
    ]


@pytest.mark.parametrize(
    "horizon,cargo,ws",
    [
        (11500, None, "B03"),
        (12000, "B03", None),
        (15000, "B03", None),
        (20500, None, None),
    ],
)
def test_partial_ws_grip_and_return_replay(horizon, cargo, ws):
    r, t = run_trajectory(
        make_spec(workload=["B03", "B00"], horizon=horizon), trace=True
    )
    assert r["summary"]["outcome"] == "censored"
    assert r["summary"]["delivered"] == 1 and r["summary"]["completed"] == 0
    assert r["summary"]["not_started"] == 1
    assert t["records"][-1]["snapshot"]["robot"]["cargo"] == cargo
    assert t["records"][-1]["snapshot"]["ws"] == ws
    assert replay(r)["status"] == "verified"


def test_exact_horizon_and_partial_denominators():
    r = run_trajectory(make_spec(workload=["B03"], horizon=21000))
    assert r["summary"]["outcome"] == "completed"
    r = run_trajectory(make_spec(workload=["B03", "B03"], horizon=21000))
    assert r["summary"]["outcome"] == "censored"
    assert r["summary"]["completed"] == 1 and r["summary"]["not_started"] == 1
    assert r["summary"]["completion_ms"] is None


def test_repeated_and_reversed_treatment_determinism():
    specs = [make_spec(seed=2, tasks=5, policy=p) for p in POLICIES]
    first = [run_trajectory(s) for s in specs]
    second = [run_trajectory(s) for s in reversed(specs)][::-1]
    assert [r["digests"] for r in first] == [r["digests"] for r in second]
    assert (
        first[0]["specification"]["workload"] == first[1]["specification"]["workload"]
    )
    assert "records" not in first[0] and "intervals" not in first[0]


def rehash(r):
    r["result_digest"] = digest({k: v for k, v in r.items() if k != "result_digest"})


def test_replay_mismatch_never_returns_trace():
    r = run_trajectory(make_spec(workload=["B03"]))
    bad = deepcopy(r)
    bad["digests"]["events"] = "0" * 64
    rehash(bad)
    check = replay(bad)
    assert check["status"] == "not_verified" and check["trace"] is None


def test_compact_publication_corruption_and_no_overwrite(tmp_path):
    r = run_trajectory(make_spec(workload=["B03"]))
    path = save_result(r, tmp_path)
    assert read_result(r["run_id"], tmp_path) == r
    with pytest.raises(ArtifactError):
        save_result(r, tmp_path)
    bad = deepcopy(r)
    bad["summary"]["planned"] += 1
    rehash(bad)
    with pytest.raises(ArtifactError):
        validate_result(bad)
    path.write_text("{}")
    with pytest.raises(ArtifactError):
        read_result(r["run_id"], tmp_path)


def test_policy_error_atomic_and_invalid_workload():
    r, t = run_trajectory(
        make_spec(workload=["B00"]), trace=True, proposal=lambda o: ("S0", o.revision)
    )
    assert r["summary"]["outcome"] == "policy_error"
    assert t["records"][-1]["snapshot"]["stacks"] == {
        k: v["bins"] for k, v in fixture()["stacks"].items()
    }
    with pytest.raises(Rejected):
        make_spec(workload=["B99"])
    with pytest.raises(Rejected):
        make_spec(tasks=0)


@pytest.mark.parametrize(
    "reason", ["custody_invariant", "capacity_invariant", "grip_pose"]
)
def test_unexpected_domain_rejection_is_model_error(monkeypatch, reason):
    from asrs.simulation.domain import World

    original_check = World.check
    ready_checks = 0

    def fail_task_boundary(world):
        nonlocal ready_checks
        original_check(world)
        # First ready check is physical Retract completion; the next is the
        # lifecycle invariant check, before the task can be counted complete.
        if world.revision and not (
            world.active
            or world.ws
            or world.robot["cargo"]
            or world.claims
            or world.locks
        ):
            ready_checks += 1
            if ready_checks == 2:
                raise Rejected(reason)

    monkeypatch.setattr(World, "check", fail_task_boundary)
    result, trace = run_trajectory(make_spec(workload=["B03", "B00"]), trace=True)
    assert result["summary"]["outcome"] == "model_error"
    assert result["summary"]["reason"] == f"Rejected: {reason}"
    assert result["summary"]["started"] == 1
    assert result["summary"]["completed"] == 0
    assert result["summary"]["interrupted"] == 1
    assert result["summary"]["not_started"] == 1
    assert result["tasks"][0]["outcome"] == "model_error"
    assert trace["summary"]["valid"] is False
    final = trace["records"][-1]["snapshot"]
    assert final["stacks"]["S0"][-1] == "B03"
    assert sum(map(len, final["stacks"].values())) == 27
    assert final["robot"]["cargo"] is None and final["ws"] is None
    assert not any(r["kind"] == "task_completed" for r in trace["records"])


def test_wall_timeout_observed_prefix_replay(monkeypatch):
    import asrs.simulation.persistent as persistent

    r = run_trajectory(make_spec(workload=["B00"], wall_budget=1e-12))
    assert r["summary"]["outcome"] == "timed_out"
    assert replay(r)["status"] == "verified"
    # Use a deterministic wall clock only for injecting interruption during a task.
    spec = make_spec(workload=["B03", "B00"], wall_budget=0.5)
    real = persistent.time.monotonic
    tick = iter([0, 0, 0, 0, 0, 0, 0, 0, 0, 1] + [1] * 1000)
    with monkeypatch.context() as m:
        m.setattr(persistent.time, "monotonic", lambda: next(tick))
        r = run_trajectory(spec)
    assert r["summary"]["outcome"] == "timed_out"
    assert replay(r)["status"] == "verified"
