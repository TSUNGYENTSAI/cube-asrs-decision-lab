from copy import deepcopy
import pytest
from asrs.simulation.domain import digest
from asrs.strategies.relocation import POLICIES
from asrs.experiments.artifacts import ArtifactError
from asrs.scenarios.controlled import CASES, resolve_case, validate_design
from asrs.simulation.persistent import make_spec, run_trajectory, replay
from asrs.experiments.persistent import evaluate_persistent, evaluate_matrix, read_study


def test_resolved_factors_and_paired_custody():
    for case_id, (heights, demand, tasks) in CASES.items():
        d = resolve_case(case_id, 0, 3)
        assert sum(len(s["bins"]) for s in d["scenario"]["stacks"].values()) == sum(
            heights
        )
        assert d["provenance"]["scenario_hash"] == digest(d["scenario"])
        for policy in POLICIES:
            r = run_trajectory(make_spec(policy=policy, **d))
            assert r["summary"]["outcome"] == "completed"
            for t in r["tasks"]:
                assert sum(t["inventory_end"]["heights"].values()) == sum(heights)
                assert all(v >= 0 for v in t["inventory_end"]["free"].values())
            checked = replay(r)
            assert checked["status"] == "verified"
            snapshot = checked["trace"]["records"][-1]["snapshot"]
            assert snapshot["robot"]["cargo"] is None and snapshot["ws"] is None
            assert (
                not snapshot["claims"]
                and not snapshot["locks"]
                and not snapshot["active"]
            )
        assert (
            d["provenance"]["draws"]
            == resolve_case("Reference", 0)["provenance"]["draws"]
        )
    skew = resolve_case("Skew", 0)["provenance"]
    assert sum(
        w for b, w in zip(skew["bin_ids"], skew["weights"]) if b in skew["hot_bins"]
    ) == pytest.approx(0.8)


def test_horizon_prefix_metrics_inventory():
    for seed in (0, 1):
        a, b = resolve_case("Reference", seed), resolve_case("H500", seed)
        assert a["workload"] == b["workload"][:100]
        for policy in POLICIES:
            short = run_trajectory(make_spec(seed, policy, horizon=100_000_000, **a))
            long = run_trajectory(make_spec(seed, policy, horizon=100_000_000, **b))
            assert (
                short["summary"]["outcome"] == long["summary"]["outcome"] == "completed"
            )
            assert short["tasks"] == long["tasks"][:100]


def test_explicit_input_identity_and_matrix_denominators(tmp_path):
    d = resolve_case("O86", 0, 2)
    kwargs = dict(
        scenario=d["scenario"],
        workloads={0: d["workload"]},
        provenance={0: d["provenance"]},
    )
    a = evaluate_persistent(
        tmp_path, seeds=[0], tasks=2, horizon=1000000, wall_budget=10, **kwargs
    )
    assert a["summary"]["valid_pairs"] == 1
    broken = deepcopy(kwargs)
    broken["workloads"][0][0] = "B99"
    with pytest.raises(ArtifactError):
        evaluate_persistent(tmp_path, seeds=[0], tasks=2, **broken)
    matrix = evaluate_matrix(
        tmp_path, seeds=[0], case_ids=["O50", "Reference"], tasks=2
    )
    assert matrix["summary"]["planned_trajectories"] == 4
    assert matrix["summary"]["valid_pairs"] == 2
    assert matrix["analysis"]["effects_ms"]["O50"]["ci95"] is None
    assert all(v["status"] == "verified" for v in matrix["analysis"]["verification"])
    assert read_study(matrix["experiment_id"], tmp_path) == matrix
