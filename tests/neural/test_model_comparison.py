import json
from copy import deepcopy

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.model_comparison import MODELS, compare_models
from asrs.inference.actions import select_actions
from asrs.inference.checkpoint import load_checkpoint, save_checkpoint
from asrs.inference.model import HandcraftedLinear, create_model
from asrs.inference.observation import DistanceEncoder
from asrs.training.behavior_cloning import batch_metrics, decision_tensors
from asrs.training.demonstrations import split_decisions


@pytest.mark.parametrize("model_config,parameters", zip(MODELS, (0, 90, 617)))
def test_model_parameter_counts_and_checkpoint_roundtrip(
    model_config, parameters, tmp_path
):
    encoder = DistanceEncoder()
    model = create_model(model_config, encoder.contract)
    assert sum(p.numel() for p in model.parameters() if p.requires_grad) == parameters
    features = {"distances": torch.arange(9, dtype=torch.float32)[None, :] / 8}
    path = tmp_path / "model.pt"
    save_checkpoint(path, model, encoder, "model-comparison")
    loaded, _, _ = load_checkpoint(path)
    assert loaded.config == model_config
    assert torch.equal(model(features), loaded(features))


def test_handcrafted_expresses_distance_then_rank_for_all_sources_and_masks():
    # Enumerate the finite input geometry and every nonempty action mask, including ties.
    vectors, masks, expected = [], [], []
    for source in range(9):
        distances = [
            abs(source % 3 - rank % 3) + abs(source // 3 - rank // 3)
            for rank in range(9)
        ]
        for bits in range(1, 512):
            legal = [bool(bits & (1 << rank)) for rank in range(9)]
            vectors.append([distance / 4 for distance in distances])
            masks.append(legal)
            expected.append(
                min((distances[rank], rank) for rank in range(9) if legal[rank])[1]
            )
    features = {"distances": torch.tensor(vectors, dtype=torch.float32)}
    actions = select_actions(HandcraftedLinear()(features), torch.tensor(masks))
    assert actions.tolist() == expected


def test_handcrafted_rejects_wrong_normalization():
    contract = deepcopy(DistanceEncoder().contract)
    contract["normalization"]["distance_divisor"] = 8
    with pytest.raises(ValueError, match="handcrafted_contract"):
        create_model({"id": "handcrafted_linear"}, contract)


def test_fixed_reference_has_one_measured_epoch_and_no_optimizer(
    config, dataset, tmp_path, monkeypatch
):
    from asrs.experiments.neural import train_run

    def forbidden(*args, **kwargs):
        raise AssertionError("a fixed reference must not create an optimizer")

    monkeypatch.setattr(torch.optim, "Adam", forbidden)
    settings = deepcopy(config)
    settings["model"] = {"id": "handcrafted_linear"}
    directory = train_run(settings, dataset, tmp_path)
    metrics = json.loads((directory / "metrics.json").read_text())
    assert metrics["epochs_trained"] == 0
    assert metrics["trainable_parameters"] == 0 and metrics["fixed_coefficients"] == 90
    assert metrics["selection"] == "fixed_reference_no_optimization"
    assert metrics["first_perfect_validation_epoch"] == metrics["best_epoch"] == 0
    assert len(metrics["history"]) == 1
    assert metrics["history"][0]["train_exact_agreement"] == 1
    assert metrics["history"][0]["validation_exact_agreement"] == 1


def test_comparison_changes_only_model_and_finishes_training_before_test(
    config, dataset, tmp_path, monkeypatch
):
    from asrs.experiments import model_comparison as experiment

    events = []
    train, evaluate = experiment.train_run, experiment.evaluate_run

    def record_train(*args):
        events.append("train")
        return train(*args)

    def record_evaluate(*args):
        events.append("test")
        return evaluate(*args)

    monkeypatch.setattr(experiment, "train_run", record_train)
    monkeypatch.setattr(experiment, "evaluate_run", record_evaluate)
    path, report = compare_models(config, dataset, tmp_path)
    assert path.exists() and events == ["train"] * 3 + ["test"] * 3
    assert report["dataset_digest"] == dataset["dataset_digest"]
    assert [row["trainable_parameters"] for row in report["models"]] == [0, 90, 617]
    for summary in report["models"]:
        directory = tmp_path / summary["run"]
        metadata = json.loads((directory / "config.json").read_text())
        settings = deepcopy(metadata["config"])
        settings["model"] = config["model"]
        assert settings == config
        assert metadata["dataset_digest"] == dataset["dataset_digest"]
        metrics = json.loads((directory / "metrics.json").read_text())
        assert len(metrics["history"]) == summary["epochs_trained"] + 1
        assert summary["test"]["decisions"] == len(split_decisions(dataset, "test"))
        model, encoder, _ = load_checkpoint(directory / "best.pt")
        train_metrics = batch_metrics(
            model, *decision_tensors(split_decisions(dataset, "train"), encoder)
        )
        assert train_metrics[0] == summary["train_loss"]
        assert train_metrics[1] == summary["train_agreement"]
