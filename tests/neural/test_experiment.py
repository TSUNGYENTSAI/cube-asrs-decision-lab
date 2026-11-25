import json
from copy import deepcopy

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.neural import (
    evaluate_closed_loop,
    evaluate_run,
    offline_agreement,
    train_run,
)
from asrs.experiments.neural_config import validate_config
from asrs.inference.observation import DistanceEncoder
from asrs.strategies.relocation import Nearest
from asrs.experiments.demonstrations import collect_demonstrations, split_decisions
from asrs.training.environment import replay_actions


def test_config_rejects_unknown_fields_or_dimensions(config):
    for field, replacement in (
        ("observation", {"id": "tokens"}),
        ("training", {"id": "rl"}),
    ):
        broken = deepcopy(config)
        broken[field] = replacement
        with pytest.raises(ValueError):
            validate_config(broken)
    broken = deepcopy(config)
    broken["model"]["flatten"] = True
    with pytest.raises(ValueError, match="model_config"):
        validate_config(broken)
    broken = deepcopy(config)
    broken["training"]["learning_rate"] = float("nan")
    with pytest.raises(ValueError, match="learning_rate"):
        validate_config(broken)


def test_training_reproducible_and_test_not_used_for_selection(
    config, dataset, tmp_path, monkeypatch
):
    import asrs.experiments.neural as experiment

    calls = []
    original = experiment.split_decisions

    def checked(dataset, split):
        calls.append(split)
        assert split != "test"
        return original(dataset, split)

    monkeypatch.setattr(experiment, "split_decisions", checked)
    first = train_run(config, dataset, tmp_path)
    second = train_run(config, dataset, tmp_path)
    assert calls == ["train", "validation", "train", "validation"]
    assert json.loads((first / "metrics.json").read_text()) == json.loads(
        (second / "metrics.json").read_text()
    )
    left = torch.load(first / "best.pt", weights_only=True)["state_dict"]
    right = torch.load(second / "best.pt", weights_only=True)["state_dict"]
    assert all(torch.equal(left[name], right[name]) for name in left)
    assert not (first / "evaluation.json").exists()


def test_offline_distinguishes_tie_mismatch_from_distance_mismatch(dataset):
    records = split_decisions(dataset, "train")
    for record in records:
        context = record["context"]
        minimum = min(candidate["distance"] for candidate in context["candidates"])
        closest = [
            candidate["stack"]
            for candidate in context["candidates"]
            if candidate["distance"] == minimum
        ]
        if len(closest) > 1:
            break
    else:
        pytest.fail("fixture must contain a nearest-distance tie")
    alternative = next(
        stack for stack in closest if stack != record["teacher_destination"]
    )
    scores = torch.zeros(9)
    scores[context["action_ids"].index(alternative)] = 1

    class FixedModel(torch.nn.Module):
        def forward(self, features):
            return scores.expand(len(features["distances"]), -1)

    metrics = offline_agreement(FixedModel(), DistanceEncoder(), [record])
    assert metrics["exact_agreement"] == 0
    assert metrics["nearest_legal_agreement"] == 1
    assert metrics["tie_decisions"] == 1 and metrics["tie_agreement"] == 0


def test_checkpoint_reloaded_for_paired_evaluation(config, dataset, tmp_path):
    directory = train_run(config, dataset, tmp_path)
    report = evaluate_run(directory, dataset)
    assert report["offline"]["decisions"] == len(split_decisions(dataset, "test"))
    loop = report["closed_loop"]
    assert loop["planned_pairs"] == 3 and loop["unit"] == "paired_episode"
    for pair in loop["pairs"]:
        episodes = []
        for name in ("teacher", "model"):
            episode = json.loads((directory / pair[name]["artifact"]).read_text())
            assert replay_actions(episode)["digests"] == episode["digests"]
            episodes.append(episode)
        assert episodes[0]["inputs"] == episodes[1]["inputs"]
    with pytest.raises(FileExistsError, match="already_evaluated"):
        evaluate_run(directory, dataset)


def test_incomplete_pairs_are_not_zero_cost_or_eligible(config, tmp_path):
    settings = deepcopy(config["dataset"])
    settings["stops"]["horizon_ms"] = 1
    dataset = collect_demonstrations(settings)
    report = evaluate_closed_loop(dataset, Nearest(), tmp_path)
    assert report["planned_pairs"] == 3 and report["completed_pairs"] == 0
    assert not report["all_pairs_completed"]
    assert report["completed_pair_delta_ms"]["mean"] is None
    assert all(pair["delta_completion_ms"] is None for pair in report["pairs"])
    assert all(pair["delta_relocations"] is None for pair in report["pairs"])


def test_no_training_on_empty_decisions(config, tmp_path):
    settings = deepcopy(config)
    settings["dataset"]["cases"] = [{"occupancy": 36, "demand": "uniform"}]
    dataset = collect_demonstrations(settings["dataset"])
    with pytest.raises(ValueError, match="empty_decision_split"):
        train_run(settings, dataset, tmp_path)


def test_evaluation_rejects_checkpoint_config_mismatch(config, dataset, tmp_path):
    directory = train_run(config, dataset, tmp_path)
    metadata = json.loads((directory / "config.json").read_text())
    metadata["config"]["model"]["hidden_dim"] += 1
    (directory / "config.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="checkpoint_run_mismatch"):
        evaluate_run(directory, dataset)


def test_cli_collect_reuses_data_then_trains_and_evaluates(
    config, dataset, tmp_path, monkeypatch, capsys
):
    import sys

    from asrs.interfaces.neural import main

    config_path, dataset_path = tmp_path / "config.json", tmp_path / "raw.json"
    config_path.write_text(json.dumps(config))
    dataset_path.write_text(json.dumps(dataset))
    common = ["--config", str(config_path), "--dataset", str(dataset_path)]
    monkeypatch.setattr(sys, "argv", ["asrs-neural", "collect", *common])
    main()
    assert (
        json.loads(capsys.readouterr().out)["dataset_digest"]
        == dataset["dataset_digest"]
    )
    monkeypatch.setattr(
        sys, "argv", ["asrs-neural", "train", *common, "--output", str(tmp_path)]
    )
    main()
    run = json.loads(capsys.readouterr().out)["run"]
    monkeypatch.setattr(
        sys,
        "argv",
        ["asrs-neural", "evaluate", "--run", run, "--dataset", str(dataset_path)],
    )
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["closed_loop"]["planned_pairs"] == 3


@pytest.mark.parametrize("device", ["cpu", "cuda"])
def test_training_device_and_portable_checkpoint(
    device, config, dataset, tmp_path, monkeypatch
):
    import asrs.training.behavior_cloning as training
    from asrs.inference.checkpoint import load_checkpoint

    if device == "cuda" and not torch.cuda.is_available():
        pytest.skip("CUDA hardware is unavailable")
    if device == "cpu":
        monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    measured_devices = []
    original = training.batch_metrics

    def check_devices(model, features, masks, labels):
        assert {value.device.type for value in model.state_dict().values()} == {device}
        assert {value.device.type for value in features.values()} == {device}
        assert masks.device.type == labels.device.type == device
        measured_devices.append(device)
        return original(model, features, masks, labels)

    monkeypatch.setattr(training, "batch_metrics", check_devices)
    directory = train_run(config, dataset, tmp_path)
    assert len(measured_devices) == 2 * (config["training"]["epochs"] + 1)
    metadata = json.loads((directory / "config.json").read_text())
    assert metadata["runtime"]["device"] == device
    if device == "cuda":
        assert metadata["runtime"]["gpu"] == torch.cuda.get_device_name()
    else:
        assert metadata["runtime"]["gpu"] is None
    weights = torch.load(directory / "best.pt", weights_only=True)["state_dict"]
    assert {value.device.type for value in weights.values()} == {"cpu"}
    model, encoder, _ = load_checkpoint(directory / "best.pt")
    result = offline_agreement(model, encoder, split_decisions(dataset, "test"))
    assert result["decisions"] > 0
