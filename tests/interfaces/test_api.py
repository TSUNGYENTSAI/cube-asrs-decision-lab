import json

from fastapi.testclient import TestClient

from asrs.interfaces.api import app, execution_lock
from asrs.scenarios.orders import batch_orders
from asrs.simulation.domain import fixture
from asrs.simulation.independent import run_trial
from asrs.simulation.operations import run_operation
from asrs.strategies.operations import RulePolicy


def test_http_headless_same_evidence_and_readonly(tmp_path, monkeypatch):
    monkeypatch.setenv("ASRS_ARTIFACT_ROOT", str(tmp_path))
    with TestClient(app) as client:
        response = client.post(
            "/api/trials", json={"target": "B00", "policy": "nearest_stack_v1"}
        )
        assert response.status_code == 200, response.text
        a = response.json()
        assert a["evidence_digest"] == run_trial()["evidence_digest"]
        assert client.get("/api/runs/" + a["manifest"]["run_id"]).json() == a
        assert client.post("/api/trials", json={"target": "B27"}).status_code == 422
        assert client.post("/api/trials", json={"fixture": "fake"}).status_code == 422
        assert (
            client.post(
                "/api/trials", json={"target": "B00", "policy": "fake"}
            ).status_code
            == 422
        )
        assert client.post("/api/trials", json={"stacks": {}}).status_code == 422
        execution_lock.acquire()
        try:
            assert client.post("/api/trials", json={}).status_code == 409
        finally:
            execution_lock.release()


def test_random_provenance_and_write_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("ASRS_ARTIFACT_ROOT", str(tmp_path))
    with TestClient(app) as c:
        selection = c.get("/api/random-target?seed=42&draw_index=2").json()
        a = c.post(
            "/api/trials",
            json={"target": selection["resolved_target"], "seed": 42, "draw_index": 2},
        ).json()
        assert a["manifest"]["selection"] == selection
        assert (
            c.post(
                "/api/trials", json={"target": "B26", "seed": 42, "draw_index": 2}
            ).status_code
            == 422
        )
        assert c.get("/api/random-target?draw_index=-1").status_code == 422
        assert c.get("/api/runs/bogus").status_code == 404
        monkeypatch.setenv("ASRS_ARTIFACT_ROOT", "/dev/null/not-a-directory")
        response = c.post("/api/trials", json={})
        assert (
            response.status_code == 500
            and response.json()["detail"]["outcome"] == "artifact_error"
        )


def test_operation_traces_are_checked_and_served_by_name_only(tmp_path, monkeypatch):
    monkeypatch.setenv("ASRS_ARTIFACT_ROOT", str(tmp_path))
    folder = tmp_path / "operations" / "traces" / "day"
    folder.mkdir(parents=True)
    index = {"days": [{"file": "day/slow.json"}, {"file": "day/fast+rule.json"}]}
    (folder / "index.json").write_text(json.dumps(index))
    policy = RulePolicy("fifo", "nearest", "source")
    result, trace = run_operation(
        fixture(), batch_orders(["B00", "B10"]), policy, trace=True
    )
    run = {**result, **trace}
    (folder / "slow.json").write_text(json.dumps(run))
    changed = {**run, "completion_ms": run["completion_ms"] + 1000}
    (folder / "fast+rule.json").write_text(json.dumps(changed))
    (tmp_path / "secret.json").write_text("{}")
    with TestClient(app) as client:
        assert client.get("/api/operations/traces").json() == [
            {"name": "day", "index": index, "runs": ["slow", "fast+rule"]}
        ]
        served = client.get("/api/operations/traces/day/slow").json()
        custody = served.pop("custody")
        assert served == json.loads(json.dumps(run))
        assert custody[-1]["stacks"] == run["final_stacks"]
        assert client.get("/api/operations/traces/day/fast%2Brule").status_code == 422
        for path in ("day/index", "day/missing", "none/slow", "..%2F..%2F/secret"):
            assert client.get("/api/operations/traces/" + path).status_code == 404
