"""Model and Linear training-budget comparisons using the existing experiment path."""

import json
import uuid
from copy import deepcopy
from pathlib import Path

from asrs.experiments.demonstrations import validate_dataset
from asrs.experiments.neural import evaluate_run, source_metadata, train_run
from asrs.experiments.neural_config import validate_config
from asrs.inference.checkpoint import load_checkpoint
from asrs.storage import publish_json

SCHEMA = "asrs-distance-model-comparison-v1"
MODELS = (
    {"id": "handcrafted_linear"},
    {"id": "linear"},
    {"id": "tiny_mlp", "hidden_dim": 32, "activation": "relu"},
)


def compare_models(config, dataset, output):
    """Same rows, seed, BC settings and masks; only the model changes."""
    validate_config(config)
    validate_dataset(dataset)
    if dataset["config"] != config["dataset"]:
        raise ValueError("experiment_dataset_config_mismatch")
    root = Path(output)
    directory = root / "comparisons" / str(uuid.uuid4())
    runs = []
    # Finish all training/validation before inspecting any held-out test results.
    for model_config in MODELS:
        experiment = deepcopy(config)
        experiment["model"] = deepcopy(model_config)
        runs.append(train_run(experiment, dataset, root))
    summaries = []
    for run in runs:
        summaries.append(_summarize_run(run, dataset, root))
    report = {
        "schema": SCHEMA,
        "dataset_digest": dataset["dataset_digest"],
        "base_config": deepcopy(config),
        "source": source_metadata(),
        "models": summaries,
    }
    path = publish_json(directory / "comparison.json", report)
    return path, report


def _summarize_run(run, dataset, root):
    metrics = json.loads((run / "metrics.json").read_text())
    metadata = json.loads((run / "config.json").read_text())
    evaluation = evaluate_run(run, dataset)
    selected = next(
        row for row in metrics["history"] if row["epoch"] == metrics["best_epoch"]
    )
    return {
        "model": metadata["config"]["model"],
        "run": str(run.relative_to(root)),
        "training_device": metadata["runtime"]["device"],
        "trainable_parameters": metrics["trainable_parameters"],
        "fixed_coefficients": metrics["fixed_coefficients"],
        "epochs_trained": metrics["epochs_trained"],
        "first_perfect_validation_epoch": metrics["first_perfect_validation_epoch"],
        "selected_epoch": metrics["best_epoch"],
        "train_loss": selected["train_loss"],
        "validation_loss": selected["validation_loss"],
        "train_agreement": selected["train_exact_agreement"],
        "validation_agreement": selected["validation_exact_agreement"],
        "test": evaluation["offline"],
        "closed_loop": {
            key: value
            for key, value in evaluation["closed_loop"].items()
            if key != "pairs"
        },
    }


def compare_longer_linear(config, dataset, output, baseline_path, epochs):
    """Keep the three baseline runs and add only a longer Linear training run."""
    validate_config(config)
    validate_dataset(dataset)
    if type(epochs) is not int or epochs <= config["training"]["epochs"]:
        raise ValueError("linear_epochs_must_exceed_baseline")
    root = Path(output)
    baseline_path = Path(baseline_path)
    baseline = json.loads(baseline_path.read_text())
    if (
        baseline.get("schema") != SCHEMA
        or baseline.get("base_config") != config
        or baseline.get("dataset_digest") != dataset["dataset_digest"]
        or [row["model"] for row in baseline.get("models", [])] != list(MODELS)
    ):
        raise ValueError("linear_baseline_mismatch")
    experiment = deepcopy(config)
    experiment["model"] = {"id": "linear"}
    experiment["training"]["epochs"] = epochs
    run = train_run(experiment, dataset, root)
    summary = _summarize_run(run, dataset, root)
    report = {
        "schema": SCHEMA,
        "dataset_digest": dataset["dataset_digest"],
        "base_config": deepcopy(config),
        "baseline_comparison": str(baseline_path.relative_to(root)),
        "linear_epochs": epochs,
        "source": source_metadata(),
        "models": [*baseline["models"], summary],
    }
    directory = root / "comparisons" / str(uuid.uuid4())
    path = publish_json(directory / "comparison.json", report)
    return path, report


def load_or_compare_models(
    config,
    dataset,
    root,
    *,
    device,
    linear_epochs,
    force_baseline=False,
    force_linear=False,
):
    """Reuse complete matching comparisons, then load their frozen analysis inputs."""
    validate_config(config)
    validate_dataset(dataset)
    if type(linear_epochs) is not int or linear_epochs <= config["training"]["epochs"]:
        raise ValueError("linear_epochs_must_exceed_baseline")
    root = Path(root)
    comparison_path = None
    if not force_baseline:
        candidates = sorted(
            (root / "comparisons").glob("*/comparison.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for path in candidates:
            candidate = json.loads(path.read_text())
            if (
                candidate.get("schema") == SCHEMA
                and candidate.get("dataset_digest") == dataset["dataset_digest"]
                and candidate.get("base_config") == config
                and [row["model"] for row in candidate.get("models", [])]
                == list(MODELS)
                and all(
                    row.get("training_device") == device
                    for row in candidate.get("models", [])
                )
            ):
                comparison_path, comparison = path, candidate
                print("載入既有實驗；沒有重新訓練。")
                break
    if comparison_path is None:
        comparison_path, comparison = compare_models(config, dataset, root)
        print("已完成新實驗。")

    baseline_path = comparison_path
    baseline = comparison
    comparison_path = None
    if not force_baseline and not force_linear:
        for path in sorted(
            (root / "comparisons").glob("*/comparison.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        ):
            candidate = json.loads(path.read_text())
            if (
                candidate.get("schema") == SCHEMA
                and candidate.get("base_config") == config
                and candidate.get("dataset_digest") == dataset["dataset_digest"]
                and candidate.get("baseline_comparison")
                == str(baseline_path.relative_to(root))
                and candidate.get("linear_epochs") == linear_epochs
                and len(candidate.get("models", [])) == 4
                and candidate["models"][:3] == baseline["models"]
                and candidate["models"][-1]["model"] == {"id": "linear"}
                and candidate["models"][-1]["training_device"] == device
            ):
                comparison_path, comparison = path, candidate
                print("載入延長 Linear 實驗；沒有重新訓練。")
                break
    if comparison_path is None:
        comparison_path, comparison = compare_longer_linear(
            config,
            dataset,
            root,
            baseline_path,
            linear_epochs,
        )
        print("已完成延長 Linear；原本三組沿用既有結果。")

    run_details = []
    for index, summary in enumerate(comparison["models"]):
        directory = root / summary["run"]
        metadata = json.loads((directory / "config.json").read_text())
        metrics = json.loads((directory / "metrics.json").read_text())
        expected_training = dict(config["training"])
        if index == 3:
            expected_training["epochs"] = linear_epochs
        if (
            metadata["dataset_digest"] != dataset["dataset_digest"]
            or metadata["config"]["training"] != expected_training
            or metadata["config"]["observation"] != config["observation"]
        ):
            raise ValueError("model_comparison_run_mismatch")
        model, encoder, policy_id = load_checkpoint(directory / "best.pt")
        run_details.append(
            {
                "summary": summary,
                "directory": directory,
                "metadata": metadata,
                "metrics": metrics,
                "model": model,
                "encoder": encoder,
            }
        )

    return comparison_path, comparison, run_details
