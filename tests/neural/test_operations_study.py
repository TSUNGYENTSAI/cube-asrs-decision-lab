"""Planners, beliefs and the matched runner used by the operating-day studies."""

import json
from pathlib import Path

import numpy as np
import pytest

from asrs.experiments.demand_beliefs import (
    NeuralBelief,
    OracleBelief,
    frequency_belief,
    prediction_quality,
    request_numbers,
    transition_belief,
    uniform_belief,
)
from asrs.experiments.exact_planner import ExactPlanner
from asrs.experiments.height_model import HeightModel, optimal_choice
from asrs.experiments.operations_study import (
    build_policy,
    expand_arms,
    learned_belief,
    resolve_case,
    run_arm,
    run_operations_study,
    summarize,
)
from asrs.experiments.operations_audit import audit_study
from asrs.experiments.operations_traces import (
    covering_moments,
    export_moment,
    export_sequence_moment,
    export_traces,
    one_return_changed,
    orders_under_the_next,
)
from asrs.experiments.planning import RolloutPlanner, VisitAwarePolicy, YardBatch
from asrs.scenarios.orders import batch_orders, demand_transition, sample_requests
from asrs.scenarios.randomized import resolve_scenario
from asrs.simulation.operations import check_motion, run_operation
from asrs.strategies.operations import RulePolicy

CONFIGS = sorted(
    (Path(__file__).parents[2] / "experiments/operations").glob("*.json")
)


def day(seed, tasks=25, occupancy=27):
    c = resolve_scenario(
        inventory_seed=seed, demand_seed=seed, tasks=tasks, occupancy=occupancy
    )
    return c["scenario"], batch_orders(c["workload"])


def yard(scenario, copies):
    stacks = [
        [int(b[1:]) for b in scenario["stacks"][f"S{rank}"]["bins"]]
        for rank in range(9)
    ]
    return YardBatch(stacks, 1, copies)


@pytest.mark.parametrize("free_return", (True, False))
def test_planner_futures_use_simulator_time(free_return):
    for seed in range(4):
        scenario, orders = day(seed)
        yards = yard(scenario, 2)
        for order in orders:
            yards.serve(
                np.full(2, int(order["bin"][1:])), free_return=free_return
            )
        policy = RulePolicy(placement="cheapest" if free_return else "source")
        result = run_operation(scenario, orders, policy)
        assert (yards.seconds == result["completion_ms"] / 1000).all()


def test_exact_planner_attains_its_expected_value_and_is_never_beaten_on_average():
    model = HeightModel(free_return=True)
    expected = model.expected_seconds(optimal_choice, tasks=10)
    source_only = HeightModel().expected_seconds(optimal_choice, tasks=10)
    assert expected < source_only
    planner = ExactPlanner(tasks=10)
    seconds = [
        run_operation(*day(seed, tasks=10), planner, visible=1)["completion_ms"] / 1000
        for seed in range(300)
    ]
    error = np.std(seconds, ddof=1) / len(seconds) ** 0.5
    # The expectation starts from random inventories, like these cases.
    assert abs(np.mean(seconds) - expected) < 4 * error


def test_hidden_futures_cannot_influence_any_policy_without_an_oracle():
    """Changing later requests must leave the first order's decisions unchanged."""
    scenario, orders = day(5, tasks=20)
    changed = [orders[0], *reversed(orders[1:])]
    past = request_numbers(sample_requests(demand_transition("family"), 500, seed=1))
    beliefs = [uniform_belief(), frequency_belief(past), transition_belief(past)]
    beliefs.append(NeuralBelief(past, seed=0, max_epochs=2))
    for belief in beliefs:
        for build in (
            lambda b: VisitAwarePolicy(b, horizon=8, seed=1),
            lambda b: RolloutPlanner(b, horizon=4, samples=32, seed=1),
        ):
            first = [
                run_operation(scenario, days, build(belief), visible=1)
                for days in (orders, changed)
            ]
            blockers = first[0]["rows"][0]["blockers"]
            prefix = slice(0, blockers + 2)
            assert first[0]["decisions"][prefix] == first[1]["decisions"][prefix]


def test_oracle_reveals_exactly_the_next_requests():
    future = np.arange(20) % 27
    belief = OracleBelief(future, known=3, beyond=uniform_belief())
    sampled = belief.sample([0, 1], 200, 5, np.random.default_rng(0))
    assert (sampled[:, :3] == [2, 3, 4]).all()
    assert len(np.unique(sampled[:, 3])) > 20


def test_beliefs_sample_what_they_state():
    past = request_numbers(sample_requests(demand_transition("family"), 5000, seed=2))
    rng = np.random.default_rng(0)
    neural = NeuralBelief(past, seed=0, max_epochs=5)
    for belief in (uniform_belief(), transition_belief(past), neural):
        sampled = belief.sample([3, 4, 5], 20_000, 1, rng)[:, 0]
        frequencies = np.bincount(sampled, minlength=27) / len(sampled)
        assert np.abs(frequencies - belief.probabilities([3, 4, 5])).max() < 1e-3
    quality = prediction_quality(uniform_belief(), past[:100])
    assert quality["log_loss"] == pytest.approx(np.log(27))


def test_histories_do_not_contain_the_evaluated_day():
    condition = {"id": "family", "demand": "family"}
    _, orders = resolve_case("test", 1000, condition)
    requests = [order["bin"] for order in orders]
    for seed in range(5):
        past = sample_requests(
            demand_transition("family"), 10_000, seed=f"history:family:False:{seed}"
        )
        joined = " ".join(past)
        assert " ".join(requests[:10]) not in joined
    assert learned_belief("frequency", "family", 100, 0).name == "frequency"


def test_planning_through_every_known_order_never_loses_to_its_own_rules():
    """With one fixed future, keeping the best simulated option cannot be worse."""
    for seed in range(3):
        scenario, orders = day(seed)
        planner = RolloutPlanner(
            uniform_belief(),
            horizon=8,
            samples=8,
            controls=frozenset({"relocate", "place"}),
        )
        planned = run_operation(scenario, orders, planner)["completion_ms"]
        rules = run_operation(scenario, orders, RulePolicy(placement="cheapest"))
        assert planned <= rules["completion_ms"]


def test_planner_without_control_is_the_baseline():
    scenario, orders = day(6)
    planner = RolloutPlanner(
        uniform_belief(), horizon=8, samples=8, controls=frozenset()
    )
    assert (
        run_operation(scenario, orders, planner)["decisions"]
        == run_operation(scenario, orders, RulePolicy())["decisions"]
    )


@pytest.mark.parametrize("path", CONFIGS, ids=lambda path: path.stem)
def test_study_configs_resolve(path):
    config = json.loads(path.read_text())
    arms = expand_arms(config)
    assert len({arm["id"] for arm in arms}) == len(arms)
    assert config["reference"] in {policy["id"] for policy in config["policies"]}
    assert (config["split"], config["start"]) in (("test", 1000), ("validation", 2000))
    arm = {**arms[-1], "condition": {**arms[-1]["condition"], "orders": 5}}
    if arm["condition"]["demand"] == "distinct":
        arm["condition"].pop("orders")
    config["split"], config["start"] = "validation", 3000
    config["planner"] = {**config["planner"], "rollout_samples": 16}
    rows = [run_arm(arm, config, index) for index in range(2)]
    assert rows == [
        {**run_arm(arm, config, index), "wall_seconds": row["wall_seconds"]}
        for index, row in enumerate(rows)
    ]


def test_summary_pairs_policies_on_the_same_day():
    config = {
        "conditions": [{"id": "c"}],
        "policies": [{"id": "a"}, {"id": "b"}],
        "reference": "a",
    }
    metrics = dict.fromkeys(
        ("mean_wait", "p95_wait", "within_10_min", "orders_in_first_hour"), 0
    )
    metrics |= dict.fromkeys(("relocations", "repeats", "busy", "wall_seconds"), 0)
    rows = [
        {"arm": f"c/{arm}", "case": i, "makespan": value, **metrics}
        for arm, values in (("a", (10, 30)), ("b", (9, 25)))
        for i, value in enumerate(values)
    ]
    summary = summarize(config, rows[::-1])
    assert summary["c/b"]["delta"]["makespan"] == {
        "mean": -3,
        "standard_error": pytest.approx(2.0),
        "wins": 2,
    }


def test_exact_policy_is_built_for_the_day_length():
    condition = {"demand": "uniform", "bins": 18}
    policy = build_policy({"kind": "exact"}, condition, [None] * 7, 0, {})
    assert policy.tasks == 7


def test_exported_traces_reproduce_the_studied_day(tmp_path):
    config = json.loads(
        (CONFIGS[0].parent / "operating_modes.json").read_text()
    ) | {"name": "small", "split": "validation", "start": 3000, "episodes": 3}
    config["conditions"] = [{"id": "batch", "demand": "uniform", "orders": 12}]
    config["policies"] = config["policies"][:4]
    directory, report = run_operations_study(config, tmp_path)
    index = export_traces(
        directory,
        tmp_path / "traces",
        name="small",
        condition="batch",
        policies=["baseline", "both"],
    )
    assert [day["arm"] for day in index["days"]] == ["batch/baseline", "batch/both"]
    saved = json.loads((tmp_path / "traces" / index["days"][1]["file"]).read_text())
    check_motion(saved)
    with pytest.raises(ValueError, match="trace_gap"):
        check_motion({**saved, "intervals": saved["intervals"][1:]})
    assert report["episodes"] == 12
    audit = audit_study(directory, cases=[0, 2])
    assert audit["days_checked"] == 8
    assert all(value for value in audit.values() if isinstance(value, bool))


def test_changing_one_return_leaves_the_day_before_it_unchanged(tmp_path):
    scenario, orders = resolve_case("validation", 3000, {"demand": "uniform"})
    order = covering_moments(scenario, orders)[0]
    summary, (cheapest, _), (farther, _) = one_return_changed(
        scenario, orders, order, trace=True
    )
    assert cheapest["rows"][:order] == farther["rows"][:order]
    assert summary["extra_now"] >= 0
    assert summary == one_return_changed(scenario, orders, order)
    index = export_moment(tmp_path, split="validation", index=3000, order=order)
    assert index["saved_after_next"] == summary["saved_after_next"]


def test_swapping_two_orders_changes_only_their_sequence(tmp_path):
    found = []
    index = 2999
    while not found:
        index += 1
        scenario, orders = resolve_case("validation", index, {"demand": "uniform"})
        found = orders_under_the_next(scenario, orders[:12])
    order = found[0]
    report = export_sequence_moment(
        tmp_path, split="validation", index=index, order=order
    )
    runs = [
        json.loads((tmp_path / "sequence-moment" / f"{name}.json").read_text())
        for name in ("first-in-first-out", "upper-bin-first")
    ]
    served = [[row["order"] for row in run["rows"]] for run in runs]
    assert served[0] == list(range(order + 2))
    assert served[1] == [*range(order), order + 1, order]
    assert runs[0]["rows"][:order] == runs[1]["rows"][:order]
    assert report["saved"] == (
        (runs[0]["completion_ms"] - runs[1]["completion_ms"]) / 1000
    )
