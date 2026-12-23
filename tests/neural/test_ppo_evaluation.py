import json
import statistics
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.ppo_evaluation import (
    ObservedRelocations,
    behavior_metrics,
    compare_evaluations,
    run_ppo_evaluation,
)
from asrs.experiments.ppo_training import run_ppo_study
from asrs.experiments.ppo_value_diagnostics import (
    evaluate_critic_progress,
    progress_value_diagnostic,
)
from asrs.simulation.domain import fixture
from asrs.strategies.relocation import Nearest
from asrs.training.environment import replay_actions, run_strategy


def test_behavior_uses_blocker_distance_and_fixed_task_end_inventory():
    strategy = ObservedRelocations(Nearest())
    episode = run_strategy(fixture(), ["B00", "B03"], strategy)
    metrics = behavior_metrics(episode, strategy.decisions)
    assert metrics["relocation_count"] == 3
    assert metrics["total_relocation_distance"] == 6
    assert metrics["mean_relocation_distance"] == 2
    assert metrics["nearest_action_agreement"] == 1
    assert metrics["nearest_distance_agreement"] == 1
    assert metrics["mean_excess_relocation_distance"] == 0
    assert metrics["mean_probability_mass_on_nearest_distance"] is None
    assert metrics["stack_height_variance"] == statistics.mean(
        statistics.pvariance(t["inventory_end"]["heights"].values())
        for t in episode["tasks"]
    )
    assert len(metrics["task_end_height_variances"]) == 2
    no_actions = run_strategy(fixture(), ["B03"], Nearest())
    assert behavior_metrics(no_actions, [])["mean_relocation_distance"] is None
    with pytest.raises(ValueError, match="count_mismatch"):
        behavior_metrics(episode, [])


def test_nearest_diagnostics_distinguish_fixed_tie_breaking_from_distance():
    from asrs.simulation.domain import fixture
    from asrs.training.environment import RelocationEnvironment

    class AlternateNearest:
        id = "alternate-nearest-check"

        def __call__(self, context):
            minimum = min(candidate.distance for candidate in context.candidates)
            return [
                candidate.stack
                for candidate in context.candidates
                if candidate.distance == minimum
            ][-1]

    context = (
        RelocationEnvironment("nearest-diagnostic-check")
        .reset(fixture(), ["B00"])
        .context
    )
    observed = ObservedRelocations(AlternateNearest())
    assert observed(context) == "S6"
    decision = observed.decisions[0]
    assert decision["fixed_nearest_destination"] == "S4"
    assert decision["nearest_distance_destinations"] == ["S4", "S6"]
    assert not decision["matches_fixed_nearest"]
    assert decision["matches_nearest_distance"]
    assert decision["excess_relocation_distance"] == 0


def test_fixed_workload_evaluation_and_checkpoint_mc_records(tmp_path):
    training = json.loads(Path("experiments/neural/ppo_inspection.json").read_text())
    training.update(tasks=4, episodes_per_rollout=2)
    training["optimizer"].update(update_epochs=1)
    train_dir, _ = run_ppo_study(training, tmp_path / "training")
    config = json.loads(Path("experiments/neural/ppo_evaluation.json").read_text())
    config.update(episodes=4, tasks=4)
    directory, report = run_ppo_evaluation(
        config, train_dir, tmp_path / "evaluation", iterations=(0, 1)
    )
    assert len(report["summary"]) == 7
    assert report["completed_episodes"] == 28
    for case in range(4):
        rows = [r for r in report["rows"] if r["case_index"] == case]
        assert len({r["scenario_hash"] for r in rows}) == 1
        assert len({r["workload_hash"] for r in rows}) == 1
        assert {r["policy_seed"] for r in rows} == {42 + case}
    selected = next(r for r in report["rows"] if r["policy"] == "ppo_1_sample")
    assert 0 <= selected["nearest_action_agreement"] <= 1
    assert 0 <= selected["nearest_distance_agreement"] <= 1
    assert (
        selected["nearest_distance_agreement"] >= selected["nearest_action_agreement"]
    )
    assert selected["mean_excess_relocation_distance"] >= 0
    assert 0 <= selected["mean_probability_mass_on_nearest_distance"] <= 1
    assert 0 <= selected["mean_probability_on_fixed_nearest"] <= 1
    nearest = next(r for r in report["rows"] if r["policy"] == "nearest")
    assert nearest["nearest_action_agreement"] == 1
    assert nearest["nearest_distance_agreement"] == 1
    assert nearest["mean_excess_relocation_distance"] == 0
    assert nearest["mean_probability_mass_on_nearest_distance"] is None
    episode = json.loads((directory / selected["episode"]).read_text())
    assert replay_actions(episode)["digests"] == episode["digests"]
    values = json.loads((directory / "critic/ppo_1_sample/0000.json").read_text())[
        "records"
    ]
    if values:
        assert values[-1]["mc_return_seconds"] == values[-1]["reward_seconds"]
        assert values[0]["mc_return_seconds"] == sum(
            v["reward_seconds"] for v in values
        )
    diagnostic = evaluate_critic_progress(directory, "ppo_1_sample")
    assert diagnostic["calibration_cases"] == [0, 1]
    assert diagnostic["scoring_cases"] == [2, 3]
    combined = compare_evaluations([directory])
    assert combined["summary"] == report["summary"]
    with pytest.raises(ValueError, match="duplicate_evaluation"):
        compare_evaluations([directory, directory])


def test_progress_baseline_fits_only_calibration_episodes():
    def record(tasks, actual, critic):
        return {
            "remaining_tasks": tasks,
            "mc_return_seconds": actual,
            "critic_value_seconds": critic,
        }

    episodes = {
        0: [record(1, -10, -11), record(2, -20, -21)],
        1: [record(1, -10, -11), record(2, -20, -21)],
        2: [record(1, -100, -99), record(2, -200, -199)],
        3: [record(1, -100, -99), record(2, -200, -199)],
    }
    diagnostic = progress_value_diagnostic(episodes, calibration_cases=[0, 1])
    assert diagnostic["slope_seconds_per_remaining_task"] == pytest.approx(-10)
    assert diagnostic["intercept_seconds"] == pytest.approx(0, abs=1e-10)
    assert diagnostic["critic"]["mae_seconds"] == 1
    assert diagnostic["progress_only"]["mae_seconds"] == pytest.approx(135)
    assert {r["case_index"] for r in diagnostic["scoring_records"]} == {2, 3}


def test_progress_calibration_weights_whole_episodes_equally():
    def row(tasks, cost):
        return {
            "remaining_tasks": tasks,
            "mc_return_seconds": cost,
            "critic_value_seconds": cost,
        }

    # Replicating decisions within one episode must not give that episode more weight.
    first = [row(1, -10), row(2, -20)]
    second = [row(1, -30), row(2, -60)]
    score = [row(1, -20), row(2, -40)]
    a = progress_value_diagnostic(
        {0: first, 1: second, 2: score}, calibration_cases=[0, 1]
    )
    b = progress_value_diagnostic(
        {0: first * 10, 1: second, 2: score}, calibration_cases=[0, 1]
    )
    assert a["slope_seconds_per_remaining_task"] == pytest.approx(-20)
    assert b["slope_seconds_per_remaining_task"] == pytest.approx(
        a["slope_seconds_per_remaining_task"]
    )


def test_progress_centering_does_not_mistake_progress_for_state_accuracy():
    def rows():
        return [
            {
                "remaining_tasks": t,
                "mc_return_seconds": -10 * t + offset,
                "critic_value_seconds": -10 * t,
            }
            for t in range(1, 5)
            for offset in (-1, 1)
        ]

    diagnostic = progress_value_diagnostic(
        {0: rows(), 1: rows(), 2: rows(), 3: rows()}, calibration_cases=[0, 1]
    )
    assert diagnostic["critic"]["r_squared"] > 0.99
    assert diagnostic["within_remaining_tasks"]["centered_correlation"] is None
    assert diagnostic["within_remaining_tasks"]["critic_centered_rmse_seconds"] == 1
    assert diagnostic["within_remaining_tasks"]["zero_centered_rmse_seconds"] == 1
