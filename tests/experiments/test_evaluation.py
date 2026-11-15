from copy import deepcopy
from collections import Counter
import pytest
from fastapi.testclient import TestClient
from asrs.simulation.domain import digest
from asrs.strategies.relocation import POLICIES
from asrs.simulation.independent import run_trial
from asrs.experiments.independent import evaluate, validate_pair, read_experiment
from asrs.experiments.artifacts import read_run, ArtifactError
from asrs.interfaces.api import app, execution_lock


def test_all_slots_isolation_reverse_repeat(tmp_path):
    e = evaluate(tmp_path / "forward")
    reverse = evaluate(tmp_path / "reverse", reverse=True)
    repeat = evaluate(tmp_path / "repeat")
    assert (
        len(e["slots"]) == 54
        and len(e["pairs"]) == 27
        and e["summary"]["valid_pairs"] == 27
    )
    assert len({s["run_id"] for s in e["slots"]}) == 54
    assert [e["depth_groups"][str(d)]["targets"] for d in range(4)] == [9, 8, 6, 4]
    for policy in POLICIES:
        assert e["summary"]["policies"][policy]["blocker_transfers"] == 32
        assert Counter(s["depth"] for s in e["slots"] if s["policy"] == policy) == {
            0: 9,
            1: 8,
            2: 6,
            3: 4,
        }
    for other in [reverse, repeat]:
        assert (
            e["summary"] == other["summary"]
            and e["depth_groups"] == other["depth_groups"]
        )
        assert [s["evidence_digest"] for s in e["slots"]] == [
            s["evidence_digest"] for s in other["slots"]
        ]
        assert not set(s["run_id"] for s in e["slots"]) & set(
            s["run_id"] for s in other["slots"]
        )
    for s in e["slots"]:
        a = read_run(s["run_id"], tmp_path / "forward")
        assert a["manifest"]["initial_hash"] == e["initial_hash"]
        assert a["records"][0]["t"] == 0 and a["records"][0]["snapshot"]["ws"] is None
        assert s["metrics"] == a["summary"]
    assert read_experiment(e["experiment_id"], tmp_path / "forward") == e


def test_failure_unavailable_and_continue(tmp_path):
    calls = []
    reads = 0

    def trial(target, policy):
        calls.append((target, policy))
        if len(calls) == 1:
            return run_trial(target, policy, horizon=3500)
        return run_trial(target, policy)

    def reader(run_id, root):
        nonlocal reads
        reads += 1
        if reads == 2:
            raise ArtifactError("injected_unavailable_artifact")
        return read_run(run_id, root)

    e = evaluate(tmp_path, trial_fn=trial, read_fn=reader)
    assert (
        len(calls) == 54 and len(e["slots"]) == 54 and e["summary"]["valid_pairs"] == 26
    )
    partial, missing = e["slots"][:2]
    assert partial["outcome"] == "censored" and partial["replayable"]
    assert (
        read_run(partial["run_id"], tmp_path)["records"][-1]["snapshot"]["robot"][
            "cargo"
        ]
        == "B03"
    )
    assert missing["outcome"] == "artifact_error" and not missing["replayable"]
    assert (
        e["pairs"][0]["delta_ms"] is None
        and len(e["pairs"][0]["excluded_reasons"]) == 2
    )
    assert all(p["valid"] for p in e["pairs"][1:])
    for policy in POLICIES:
        assert e["summary"]["policies"][policy]["paired_completion_ms"]["n"] == 26


def test_invalid_artifact_is_retained_slot(tmp_path):
    calls = 0

    def trial(t, p):
        nonlocal calls
        calls += 1
        a = run_trial(t, p)
        if calls == 1:
            a["records"][0]["snapshot_hash"] = "bad"
        return a

    e = evaluate(tmp_path, trial_fn=trial)
    assert calls == 54 and e["slots"][0]["outcome"] == "artifact_error"
    assert e["summary"]["valid_pairs"] == 26 and e["pairs"][0]["delta_ms"] is None


@pytest.mark.parametrize(
    "field", ["initial_hash", "target", "model", "stops", "source", "policy", "run_id"]
)
def test_pair_rejects_mismatched_conditions(field):
    a = run_trial("B00")
    b = run_trial("B00", POLICIES[1])
    if field == "stops":
        b["manifest"][field]["horizon_ms"] += 1
    elif field == "run_id":
        b["manifest"][field] = a["manifest"][field]
    else:
        b["manifest"][field] = "wrong"
    # Even a rehashed artifact must not silently make a valid pair.
    from asrs.simulation.independent import normalized_digest

    if field == "run_id":
        for r in b["records"]:
            r["run_id"] = a["manifest"]["run_id"]
    b["evidence_digest"] = normalized_digest(b)
    b["artifact_digest"] = digest(
        {k: v for k, v in b.items() if k != "artifact_digest"}
    )
    with pytest.raises(ArtifactError):
        validate_pair(a, b, "B00")


def test_evaluation_http_same_runner_and_busy(tmp_path, monkeypatch):
    monkeypatch.setenv("ASRS_ARTIFACT_ROOT", str(tmp_path))
    with TestClient(app) as c:
        response = c.post("/api/evaluations")
        assert response.status_code == 200
        e = response.json()
        assert e["summary"]["valid_pairs"] == 27
        assert c.get("/api/evaluations/" + e["experiment_id"]).json() == e
        s = e["slots"][0]
        a = c.get("/api/runs/" + s["run_id"]).json()
        assert a["evidence_digest"] == run_trial()["evidence_digest"]
        execution_lock.acquire()
        try:
            assert c.post("/api/evaluations").status_code == 409
        finally:
            execution_lock.release()
