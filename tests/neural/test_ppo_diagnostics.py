import json

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments import ppo_diagnostics as diagnostics
from asrs.training.environment import replay_actions


def test_actual_complete_returns_scale_and_replay(tmp_path, monkeypatch):
    directory, report = diagnostics.probe_return_scale(
        tmp_path, workload_seeds=(0,), tasks=3
    )
    assert len(report["rows"]) == 3
    assert report["value_scale_seconds"] == 1000
    for row in report["rows"]:
        episode = json.loads((directory / row["episode"]).read_text())
        assert episode["summary"]["outcome"] == "completed"
        assert replay_actions(episode)["digests"] == episode["digests"]
        details = json.loads((directory / row["inspection"]).read_text())
        rewards = details["accounting"]["action_rewards_seconds"]
        returns = [sum(rewards[index:]) for index in range(len(rewards))]
        assert returns == details["returns_seconds"]
        assert details["returns_scaled"] == [value / 1000 for value in returns]
        if row["policy"] == "untrained_actor":
            assert len(details["policy_decisions"]) == len(episode["actions"])
            for decision in details["policy_decisions"]:
                assert sum(decision["probabilities"]) == pytest.approx(1)
                assert decision["value_seconds"] == decision["scaled_value"] * 1000

    def forbidden(*args, **kwargs):
        raise AssertionError("completed matching diagnostic must not execute again")

    monkeypatch.setattr(diagnostics, "probe_return_scale", forbidden)
    loaded_path, loaded = diagnostics.load_or_probe_return_scale(
        tmp_path, workload_seeds=(0,), tasks=3
    )
    assert loaded_path == directory and loaded == report


def test_quantiles_are_descriptive_and_empty_values_remain_missing():
    result = diagnostics.distribution_summary([-10, -5, -2])
    assert result["median"] == -5
    assert result["min"] == -10 and result["max"] == -2
    assert diagnostics.distribution_summary([])["median"] is None
