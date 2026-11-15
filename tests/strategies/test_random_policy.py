import pytest
from fastapi.testclient import TestClient
from asrs.interfaces.api import app
from asrs.simulation.domain import fixture
from asrs.strategies.relocation import POLICIES, RANDOM_POLICY, PERSISTENT_POLICIES
from asrs.strategies.relocation import create_strategy
from asrs.training.environment import (
    RelocationEnvironment,
    run_baseline,
    replay_actions,
)
from asrs.simulation.persistent import make_spec, run_trajectory, replay, read_result
from asrs.experiments.persistent import evaluate_persistent
from asrs.experiments.scenarios import resolve_scenario


@pytest.mark.parametrize(
    "inventory_seed,demand_seed,policy_seed", [(0, 0, 0), (1, 7, 5), (7, 1, 19)]
)
def test_random_100_task_parity_and_reproducibility(
    inventory_seed, demand_seed, policy_seed
):
    r = resolve_scenario(inventory_seed=inventory_seed, demand_seed=demand_seed)
    episode = run_baseline(
        r["scenario"], r["workload"], RANDOM_POLICY, policy_seed=policy_seed
    )
    canonical, trace = run_trajectory(
        make_spec(
            scenario=r["scenario"],
            workload=r["workload"],
            policy=RANDOM_POLICY,
            policy_seed=policy_seed,
        ),
        trace=True,
    )
    assert episode["summary"]["completed"] == 100
    assert episode["digests"] == canonical["digests"]
    assert episode["tasks"] == canonical["tasks"]
    assert episode["final_state"] == trace["records"][-1]["snapshot"]
    assert replay_actions(episode)["digests"] == canonical["digests"]
    assert replay(canonical)["status"] == "verified"
    for decision in (x for x in trace["records"] if x["kind"] == "decision"):
        assert decision["proposal"] in {c["stack"] for c in decision["candidates"]}
        assert decision["explanation"] == "uniform_legal_random"


def test_policy_seed_changes_only_selection():
    inputs = dict(scenario=fixture(), workload=["B00", "B04", "B08", "B00"])
    a = run_baseline(
        inputs["scenario"], inputs["workload"], RANDOM_POLICY, policy_seed=0
    )
    b = run_baseline(
        inputs["scenario"], inputs["workload"], RANDOM_POLICY, policy_seed=1
    )
    assert a["inputs"] == b["inputs"]
    assert a["actions"] != b["actions"]
    assert a["policy_seed"] == 0 and b["policy_seed"] == 1


def test_three_policy_comparison_is_paired_and_random_failure_is_separate(tmp_path):
    kwargs = dict(
        seeds=[0, 1],
        tasks=4,
        policies=PERSISTENT_POLICIES,
        policy_seed=5,
        horizon=1_000_000,
        wall_budget=60,
    )
    a = evaluate_persistent(tmp_path / "a", **kwargs)
    b = evaluate_persistent(tmp_path / "b", reverse=True, **kwargs)
    assert a["summary"] == b["summary"]
    assert a["summary"]["planned_trajectories"] == 6
    assert a["summary"]["contrasts"][RANDOM_POLICY]["n"] == 2
    for pair in a["pairs"]:
        runs = [read_result(s["run_id"], tmp_path / "a") for s in pair["slots"]]
        assert all(
            r["specification"]["workload"] == runs[0]["specification"]["workload"]
            for r in runs
        )
        assert (
            pair["contrasts"][0]["delta_ms"]
            == runs[2]["summary"]["completion_ms"] - runs[0]["summary"]["completion_ms"]
        )

    def fail_random(spec):
        if spec["policy"] == RANDOM_POLICY:
            raise RuntimeError("injected_random_failure")
        return run_trajectory(spec)

    failed = evaluate_persistent(tmp_path / "failed", run_fn=fail_random, **kwargs)
    assert (
        failed["summary"]["valid_pairs"] == 2
    )  # Original Nearest/Emptiest comparison survives.
    assert failed["summary"]["contrasts"][RANDOM_POLICY]["n"] == 0
    assert all(
        not p["contrasts"][0]["eligible"] and p["contrasts"][0]["delta_ms"] is None
        for p in failed["pairs"]
    )


def test_api_exposes_seeded_three_policy_comparison(tmp_path, monkeypatch):
    monkeypatch.setenv("ASRS_ARTIFACT_ROOT", str(tmp_path))
    client = TestClient(app)
    response = client.post(
        "/api/persistent/comparisons",
        json={"tasks": 3, "seeds": [0], "include_random": True, "policy_seed": 8},
    )
    assert response.status_code == 200
    index = response.json()
    assert index["policies"] == list(PERSISTENT_POLICIES)
    assert len(index["pairs"][0]["slots"]) == 3
    run = client.get(
        "/api/persistent/runs/" + index["pairs"][0]["slots"][2]["run_id"]
    ).json()
    assert run["specification"]["policy_seed"] == 8
    assert (
        client.post("/api/persistent/comparisons", json={"policy_seed": -1}).status_code
        == 422
    )
