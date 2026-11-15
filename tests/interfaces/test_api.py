from fastapi.testclient import TestClient
from asrs.interfaces.api import app, execution_lock
from asrs.simulation.independent import run_trial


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
