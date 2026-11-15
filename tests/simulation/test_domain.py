from copy import deepcopy
import pytest
from asrs.simulation.domain import World, Rejected, fixture, digest, path
from asrs.strategies.relocation import POLICIES
from asrs.simulation.independent import run_trial, resolve_random
from asrs.experiments.artifacts import (
    validate_artifact,
    save_run,
    read_run,
    ArtifactError,
)


@pytest.mark.parametrize(
    "policy,expected,seconds",
    [(POLICIES[0], ["S4", "S6", "S6"], 55), (POLICIES[1], ["S8", "S6", "S7"], 67)],
)
def test_trace_and_timing(policy, expected, seconds):
    a = validate_artifact(run_trial("B00", policy))
    assert a["summary"]["outcome"] == "completed", a["summary"]
    decisions = [r for r in a["records"] if r["kind"] == "decision"]
    assert [r["bin"] for r in decisions] == ["B03", "B02", "B01"]
    assert [r["proposal"] for r in decisions] == expected
    assert a["summary"]["completion_ms"] == seconds * 1000
    assert sum(a["summary"]["duration_ms"].values()) == seconds * 1000
    final = a["records"][-1]["snapshot"]
    assert sum(map(len, final["stacks"].values())) == 26
    assert (
        final["ws"] == "B00"
        and final["robot"]["cargo"] is None
        and not final["claims"]
        and not final["locks"]
        and final["active"] is None
    )
    last = a["intervals"][-1]
    assert last["phase"] == "Release" and last["destination"] == "W0"
    assert a["records"][last["start_seq"]]["snapshot"]["ws"] is None
    assert a["records"][last["end_seq"]]["snapshot"]["ws"] == "B00"


def test_top_target():
    a, b = [run_trial("B03", p) for p in POLICIES]
    assert a["summary"]["completion_ms"] == b["summary"]["completion_ms"] == 11000
    assert a["summary"]["blocker_transfers"] == 0
    assert a["intervals"] == b["intervals"]


@pytest.mark.parametrize(
    "heights,outcome",
    [
        ((4, 4, 4, 4, 4, 4, 3, 3, 3), "completed"),
        ((4, 4, 4, 4, 4, 4, 4, 3, 3), "infeasible"),
    ],
)
def test_capacity(heights, outcome):
    a = validate_artifact(run_trial("B00", config=fixture(heights)))
    assert a["summary"]["outcome"] == outcome
    for r in a["records"]:
        s = r["snapshot"]
        assert all(
            len(bins) + sum(c["destination"] == stack for c in s["claims"].values())
            <= 4
            for stack, bins in s["stacks"].items()
        )
    if outcome == "infeasible":
        assert a["records"][-2]["candidates"] == []
        assert a["summary"]["completion_ms"] is None


@pytest.mark.parametrize(
    "destination,revision,reason",
    [
        ("S4", -1, "stale_revision"),
        ("S0", None, "noncandidate"),
        ("S1", None, "noncandidate"),
    ],
)
def test_invalid_proposal_is_atomic(destination, revision, reason):
    a = run_trial(
        "B00",
        proposal=lambda w: (destination, w.revision if revision is None else revision),
    )
    rejection = next(r for r in a["records"] if r["kind"] == "rejection")
    assert (
        a["summary"]["outcome"] == "policy_error"
        and rejection["validation"]["reason"] == reason
    )
    assert rejection["pre_revision"] == rejection["post_revision"]
    assert rejection["snapshot"]["stacks"] == {
        k: v["bins"] for k, v in fixture()["stacks"].items()
    }


def test_ties_and_updated_capacity():
    a = run_trial("B00")
    ds = [r for r in a["records"] if r["kind"] == "decision"]
    assert [d["proposal"] for d in ds] == ["S4", "S6", "S6"]
    assert "S4" not in [c["stack"] for c in ds[1]["candidates"]]
    chosen = next(c for c in ds[2]["candidates"] if c["stack"] == "S6")
    assert chosen["free"] == 1
    e = run_trial("B00", POLICIES[1])
    ds = [r for r in e["records"] if r["kind"] == "decision"]
    assert [d["proposal"] for d in ds] == ["S8", "S6", "S7"]


def test_every_boundary_exactly_one_custody():
    a = run_trial("B00")
    for r in a["records"]:
        s = r["snapshot"]
        ids = [b for bins in s["stacks"].values() for b in bins] + [
            b for b in [s["robot"]["cargo"], s["ws"]] if b
        ]
        assert sorted(ids) == [f"B{i:02}" for i in range(27)]
    grip = next(i for i in a["intervals"] if i["phase"] == "Grip")
    before = a["records"][grip["start_seq"]]["snapshot"]
    after = a["records"][grip["end_seq"]]["snapshot"]
    assert before["stacks"]["S0"][-1] == "B03" and before["robot"]["cargo"] is None
    assert after["stacks"]["S0"][-1] == "B02" and after["robot"]["cargo"] == "B03"


@pytest.mark.parametrize(
    "horizon,outcome",
    [(54999, "censored"), (55000, "completed"), (55001, "completed"), (0, "censored")],
)
def test_horizon_order(horizon, outcome):
    a = validate_artifact(run_trial("B00", horizon=horizon))
    assert a["summary"]["outcome"] == outcome
    if horizon == 54999:
        assert a["summary"]["pending_phase"]["phase"] == "Release"
        assert a["records"][-1]["snapshot"]["robot"]["cargo"] == "B00"
        assert a["records"][-1]["snapshot"]["ws"] is None


def test_stop_mid_raise_retains_cargo():
    a = validate_artifact(run_trial("B00", horizon=3500))
    assert a["summary"]["outcome"] == "censored"
    assert a["summary"]["pending_phase"]["phase"] == "RaiseLoaded"
    assert a["records"][-1]["snapshot"]["robot"]["cargo"] == "B03"
    assert a["summary"]["stop_t"] == 3500


def test_last_slot_claim_independent_of_robot_busy():
    w = World(fixture())
    w.reserve("a", "S0", "S4")
    assert w.active is None
    before = w.snapshot()
    with pytest.raises(Rejected, match="destination_full"):
        w.reserve("b", "S1", "S4")
    assert w.snapshot() == before


def grip_interval(w, bin_id="B03"):
    w.robot.update(xy=[0, 0], grip_z=4)
    return {
        "id": "p0",
        "operation": "a",
        "phase": "Grip",
        "purpose": "blocker",
        "bin": bin_id,
        "source": "S0",
        "destination": "S4",
        "from": {"xy": w.robot["xy"], "grip_z": w.robot["grip_z"]},
        "to": {"xy": w.robot["xy"], "grip_z": w.robot["grip_z"]},
    }


def test_non_top_and_repeated_completion():
    w = World(fixture())
    w.reserve("a", "S0", "S4")
    w.robot.update(xy=[0, 0], grip_z=4)
    before = w.snapshot()
    with pytest.raises(Rejected, match="non_top"):
        w.start(grip_interval(w, "B00"))
    assert w.snapshot() == before
    w.start(grip_interval(w))
    w.complete("p0")
    before = w.snapshot()
    with pytest.raises(Rejected, match="repeated"):
        w.complete("p0")
    assert w.snapshot() == before


def test_full_release_atomic():
    w = World(fixture())
    w.reserve("a", "S0", "S4")
    w.start(grip_interval(w))
    w.complete("p0")
    # Simulate a corrupt capacity boundary, then ensure validation precedes mutation.
    w.stacks["S4"].append("synthetic-extra")
    w.robot.update(xy=[1, 1], grip_z=5)
    interval = {
        "id": "p1",
        "operation": "a",
        "phase": "Release",
        "bin": "B03",
        "source": "S0",
        "destination": "S4",
        "from": {"xy": [1, 1], "grip_z": 5},
        "to": {"xy": [1, 1], "grip_z": 5},
    }
    before = w.snapshot()
    with pytest.raises(Rejected, match="destination_full"):
        w.start(interval)
    assert w.snapshot() == before


def test_reset_random_reproducibility_and_immutability(tmp_path):
    a = run_trial()
    b = run_trial()
    assert (
        a["evidence_digest"] == b["evidence_digest"]
        and a["manifest"]["run_id"] != b["manifest"]["run_id"]
    )
    assert resolve_random(42, 3) == resolve_random(42, 3)
    p = save_run(a, tmp_path)
    content = p.read_bytes()
    assert read_run(a["manifest"]["run_id"], tmp_path) == a
    with pytest.raises(ArtifactError):
        save_run(a, tmp_path)
    assert p.read_bytes() == content


@pytest.mark.parametrize("change", ["schema", "hash", "seq", "pose"])
def test_corrupt_artifact_rejected(change):
    a = run_trial()
    if change == "schema":
        a["manifest"]["schema"] = "future"
    if change == "hash":
        a["records"][0]["snapshot"]["ws"] = "B00"
    if change == "seq":
        a["records"][1]["seq"] = 9
    if change == "pose":
        a["intervals"][1]["from"]["grip_z"] = 99
    with pytest.raises(ArtifactError):
        validate_artifact(a)


@pytest.mark.parametrize(
    "change",
    [
        lambda c: c["stacks"]["S0"]["bins"].append("B00"),
        lambda c: c["timing"].update(grip=0),
        lambda c: c.update(robot_start=[9, 9]),
    ],
)
def test_invalid_fixture(change):
    c = fixture()
    change(c)
    a = run_trial(config=c)
    assert a["summary"]["outcome"] == "invalid_input"
    assert a["summary"]["completion_ms"] is None


def test_invalid_target_and_wall_budget():
    assert run_trial("B99")["summary"]["outcome"] == "invalid_input"
    assert run_trial(wall_budget=1e-12)["summary"]["outcome"] == "timed_out"


def test_dock_route_only_via_access_edge():
    assert path([2, 2], [1, -1]) == [[1, 2], [1, 1], [1, 0], [1, -1]]
    a = run_trial("B26")
    for i in a["intervals"]:
        if i["phase"] == "MoveXY":
            assert sum(abs(x - y) for x, y in zip(i["from"]["xy"], i["to"]["xy"])) == 1
            if i["to"]["xy"] == [1, -1]:
                assert i["from"]["xy"] == [1, 0]


def test_malformed_fixture_is_invalid_input_not_default_or_model_error():
    assert run_trial(config={})["summary"]["outcome"] == "invalid_input"
    c = fixture()
    del c["timing"]["grip"]
    assert run_trial(config=c)["summary"]["outcome"] == "invalid_input"


def test_rehashed_broken_phase_evidence_is_rejected():
    from asrs.simulation.independent import normalized_digest

    a = run_trial()
    a["intervals"][1]["from"]["grip_z"] = 99
    a["evidence_digest"] = normalized_digest(a)
    a["artifact_digest"] = digest(
        {k: v for k, v in a.items() if k != "artifact_digest"}
    )
    with pytest.raises(ArtifactError, match="pose_continuity"):
        validate_artifact(a)


def test_live_state_digest_preserves_detached_snapshots():
    world = World(fixture())
    initial = world.snapshot()
    initial_digest = world.state_digest()
    assert initial_digest == digest(initial)
    interval = run_trial()["intervals"][0]
    world.start(interval)
    active = world.snapshot()
    assert world.state_digest() == digest(active) != initial_digest
    world.complete(interval["id"])
    world.reserve("claim-test", "S0", "S4")
    saved = world.snapshot()
    saved_digest = world.state_digest()
    assert saved_digest == digest(saved)
    saved["stacks"]["S0"].clear()
    saved["robot"]["xy"][0] = 99
    saved["claims"]["claim-test"]["destination"] = "S8"
    active["active"]["to"]["xy"][0] = 99
    assert world.state_digest() == saved_digest
    assert digest(initial) == initial_digest
