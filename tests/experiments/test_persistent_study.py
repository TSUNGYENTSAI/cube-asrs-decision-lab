from copy import deepcopy
import pytest
from asrs.experiments.artifacts import ArtifactError
from asrs.simulation.domain import digest
from asrs.strategies.relocation import POLICIES
from asrs.simulation.persistent import make_spec, run_trajectory
from asrs.experiments.persistent import (
    evaluate_persistent,
    read_study,
    validate_pair,
    paired_stats,
)


def test_paired_study_reversed_and_analysis(tmp_path):
    kwargs = dict(seeds=[0, 1], tasks=3, horizon=1_000_000, wall_budget=10)
    a = evaluate_persistent(tmp_path / "a", **kwargs)
    b = evaluate_persistent(tmp_path / "b", reverse=True, **kwargs)
    assert a["summary"] == b["summary"]
    assert (
        a["summary"]["planned_trajectories"] == 4 and a["summary"]["valid_pairs"] == 2
    )
    assert a["summary"]["delta_ms"]["n"] == 2
    assert read_study(a["experiment_id"], tmp_path / "a") == a
    for pair in a["pairs"]:
        l, r = pair["slots"]
        assert (
            pair["delta_ms"]
            == r["summary"]["completion_ms"] - l["summary"]["completion_ms"]
        )
    assert paired_stats([2, 4]) == {
        "n": 2,
        "mean": 3,
        "sd": pytest.approx(2**0.5),
        "median": 3,
        "min": 2,
        "max": 4,
    }


def test_failure_and_artifact_denominators(tmp_path):
    a = evaluate_persistent(
        tmp_path, seeds=[0, 1], tasks=3, horizon=3500, wall_budget=10
    )
    assert a["summary"]["valid_pairs"] == 0
    assert a["summary"]["excluded_pairs"] == 2
    assert a["summary"]["noncompleted_trajectories"] == 4

    def broken_read(run_id, root):
        raise ArtifactError("injected_publication_unavailable")

    b = evaluate_persistent(
        tmp_path / "unavailable",
        seeds=[0],
        tasks=2,
        horizon=1_000_000,
        wall_budget=10,
        read_fn=broken_read,
    )
    assert b["summary"]["outcomes"] == {"artifact_error": 2}
    assert b["summary"]["delta_ms"]["mean"] is None
    assert b["pairs"][0]["excluded_reasons"]


def test_pair_control_mismatch_and_source_divergence():
    left = run_trajectory(make_spec(workload=["B00", "B03"], policy=POLICIES[0]))
    right = run_trajectory(make_spec(workload=["B00", "B03"], policy=POLICIES[1]))
    assert left["tasks"][1]["source"] != right["tasks"][1]["source"]
    validate_pair(left, right)
    altered = run_trajectory(
        make_spec(workload=["B00", "B03"], policy=POLICIES[1], horizon=500000)
    )
    with pytest.raises(ArtifactError, match="controls_mismatch"):
        validate_pair(left, altered)


def test_persistent_api_compact_replay_and_busy(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from asrs.interfaces.api import app, execution_lock

    monkeypatch.setenv("ASRS_ARTIFACT_ROOT", str(tmp_path))
    client = TestClient(app)
    response = client.post("/api/persistent/trajectories", json={"seed": 0, "tasks": 3})
    assert response.status_code == 200
    result = response.json()
    assert "records" not in result
    check = client.post("/api/persistent/runs/" + result["run_id"] + "/replay").json()
    assert check["status"] == "verified"
    assert check["trace"]["manifest"]["schema"] == "asrs-persistent-trace-v1"
    assert client.get("/api/persistent/runs/" + result["run_id"]).json() == result
    assert (
        client.post("/api/persistent/trajectories", json={"tasks": 0}).status_code
        == 422
    )
    comparison = client.post(
        "/api/persistent/comparisons", json={"seeds": [7], "tasks": 3}
    )
    assert comparison.status_code == 200
    pair = comparison.json()["pairs"][0]
    assert pair["seed"] == 7 and pair["eligible"]
    assert len(comparison.json()["pairs"]) == 1 and len(pair["slots"]) == 2
    results = [
        client.get("/api/persistent/runs/" + slot["run_id"]).json()
        for slot in pair["slots"]
    ]
    assert (
        results[0]["specification"]["workload"]
        == results[1]["specification"]["workload"]
    )
    assert all(len(run["tasks"]) == 3 for run in results)
    assert (
        client.post("/api/persistent/comparisons", json={"tasks": 501}).status_code
        == 422
    )
    multi = client.post(
        "/api/persistent/comparisons", json={"seeds": [3, 4], "tasks": 2}
    )
    assert multi.status_code == 200 and multi.json()["seeds"] == [3, 4]
    assert multi.json()["summary"]["valid_pairs"] == 2
    for invalid in ([], [1, 1], list(range(11))):
        assert (
            client.post(
                "/api/persistent/comparisons", json={"seeds": invalid, "tasks": 2}
            ).status_code
            == 422
        )
    assert client.get("/api/persistent/runs/nope").status_code == 404
    execution_lock.acquire()
    try:
        assert (
            client.post(
                "/api/persistent/runs/" + result["run_id"] + "/replay"
            ).status_code
            == 409
        )
        assert (
            client.post("/api/persistent/comparisons", json={"tasks": 3}).status_code
            == 409
        )
    finally:
        execution_lock.release()
