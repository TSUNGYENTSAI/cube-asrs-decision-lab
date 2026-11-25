import json
from copy import deepcopy
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments import representation as study
from asrs.experiments.demonstrations import split_decisions
from asrs.experiments.representation_models import (
    RelativePositionEncoder,
    RelativePositionMLP,
    align_interleaved_initialization,
)
from asrs.training.behavior_cloning import fit
from asrs.training.records import context_from_record


def settings():
    return {
        "schema": "asrs-representation-study-v1",
        "seeds": [42],
        "epochs": 2,
        "align_initialization": True,
    }


def test_coordinate_permutation_preserves_function_and_gradients(dataset):
    context = context_from_record(split_decisions(dataset, "train")[0]["context"])
    grouped = RelativePositionEncoder("grouped")(context)
    interleaved = RelativePositionEncoder("interleaved")(context)
    model = RelativePositionMLP()
    aligned = deepcopy(model)
    align_interleaved_initialization(aligned)
    left, right = model(grouped.features), aligned(interleaved.features)
    torch.testing.assert_close(left, right)
    left.sum().backward()
    right.sum().backward()
    from asrs.experiments.representation_models import GROUPED_TO_INTERLEAVED

    torch.testing.assert_close(
        model.layers[0].weight.grad[:, GROUPED_TO_INTERLEAVED],
        aligned.layers[0].weight.grad,
    )
    assert torch.equal(grouped.legal_mask, interleaved.legal_mask)


def test_study_preserves_notebook_training_and_reloads_without_test(
    config,
    dataset,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    original_split = study.split_decisions
    splits = []

    def record_split(dataset, split):
        splits.append(split)
        return original_split(dataset, split)

    monkeypatch.setattr(study, "split_decisions", record_split)
    rng = torch.get_rng_state().clone()
    directory, results = study.compare_representations(
        config, dataset, tmp_path, settings()
    )
    assert torch.equal(rng, torch.get_rng_state())
    assert set(splits) == {"train", "validation"}
    assert len(results) == 3
    # The pre-refactor notebook built and fit the model inside this seeded block.
    previous_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(42)
            model = RelativePositionMLP()
            metrics = fit(
                model,
                RelativePositionEncoder("grouped"),
                original_split(dataset, "train"),
                original_split(dataset, "validation"),
                {**config["training"], "seed": 42, "epochs": 2},
            )
    finally:
        torch.set_num_threads(previous_threads)
    assert results[1]["metrics"] == metrics
    for key, value in model.state_dict().items():
        assert torch.equal(value, results[1]["model"].state_dict()[key])
    assert (
        study.find_representation_study(config, dataset, tmp_path, settings())
        == directory
    )

    def forbidden(*args, **kwargs):
        raise AssertionError("loading a study must not train")

    monkeypatch.setattr(study, "fit", forbidden)
    _, loaded = study.compare_representations(
        config, dataset, tmp_path, settings(), baseline=directory
    )
    assert [r["metrics"] for r in loaded] == [r["metrics"] for r in results]
    for old, new in zip(results, loaded):
        context = context_from_record(
            original_split(dataset, "validation")[0]["context"]
        )
        features = old["encoder"](context).features
        assert torch.equal(old["model"](features), new["model"](features))
    changed = {**settings(), "align_initialization": False}
    with pytest.raises(ValueError, match="baseline_mismatch"):
        study.compare_representations(
            config, dataset, tmp_path, changed, baseline=directory
        )


def test_parameter_study_reuses_runs_and_retains_evidence(
    config, dataset, tmp_path, monkeypatch
):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    directory, baseline = study.compare_representations(
        config, dataset, tmp_path / "baseline", settings()
    )
    plan = json.loads(
        (
            Path(__file__).resolve().parents[2]
            / "experiments/neural/parameter_matched.json"
        ).read_text()
    )
    plan.update(seeds=[42], epochs=2)
    calls = []
    original_train = study._train

    def train(*args):
        calls.append(args[5:7])
        return original_train(*args)

    monkeypatch.setattr(study, "_train", train)
    pm_directory, results = study.compare_parameter_budgets(
        config, dataset, tmp_path, directory, baseline, plan
    )
    assert calls == [("v1_grouped", 22), ("v0", 47)]
    assert [r["metrics"]["trainable_parameters"] for r in results] == [
        617,
        625,
        902,
        905,
    ]
    loaded_directory, loaded = study.compare_parameter_budgets(
        config, dataset, tmp_path, directory, baseline, plan
    )
    assert loaded_directory == pm_directory and len(calls) == 2
    assert [r["metrics"] for r in loaded] == [r["metrics"] for r in results]
    (results[1]["directory"] / "best-state.pt").unlink()
    with pytest.raises(ValueError, match="parameter_metrics_mismatch"):
        study.compare_parameter_budgets(
            config, dataset, tmp_path, directory, baseline, plan
        )


def test_representation_evaluation_reloads_weights_and_preserves_pairs(
    config, dataset, tmp_path, monkeypatch
):
    from asrs.training.environment import replay_actions

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    directory, results = study.compare_representations(
        config, dataset, tmp_path, settings()
    )
    evaluation, rows = study.evaluate_representations(
        results[:1], dataset, directory, closed_loop=True
    )
    report = json.loads(next(evaluation.glob("*/*/evaluation.json")).read_text())
    assert rows[0]["planned pairs"] == len(report["closed_loop"]["pairs"])
    for pair in report["closed_loop"]["pairs"]:
        assert pair["eligible"]
        episode = json.loads(
            (evaluation / "seed-42/v0" / pair["model"]["artifact"]).read_text()
        )
        assert replay_actions(episode)["digests"] == episode["digests"]
