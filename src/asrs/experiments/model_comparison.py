"""A bounded three-model comparison reusing the existing experiment path."""

import json
import uuid
from copy import deepcopy
from pathlib import Path

from asrs.experiments.neural import evaluate_run, source_metadata, train_run
from asrs.experiments.neural_config import validate_config
from asrs.storage import publish_json
from asrs.training.demonstrations import validate_dataset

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
        metrics = json.loads((run / "metrics.json").read_text())
        metadata = json.loads((run / "config.json").read_text())
        evaluation = evaluate_run(run, dataset)
        selected = next(
            row for row in metrics["history"] if row["epoch"] == metrics["best_epoch"]
        )
        summaries.append(
            {
                "model": metadata["config"]["model"],
                "run": str(run.relative_to(root)),
                "trainable_parameters": metrics["trainable_parameters"],
                "fixed_coefficients": metrics["fixed_coefficients"],
                "epochs_trained": metrics["epochs_trained"],
                "first_perfect_validation_epoch": metrics[
                    "first_perfect_validation_epoch"
                ],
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
        )
    report = {
        "schema": SCHEMA,
        "dataset_digest": dataset["dataset_digest"],
        "base_config": deepcopy(config),
        "source": source_metadata(),
        "models": summaries,
    }
    path = publish_json(directory / "comparison.json", report)
    return path, report
