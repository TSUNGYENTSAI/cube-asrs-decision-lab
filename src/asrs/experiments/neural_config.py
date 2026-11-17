"""Small explicit experiment configuration, without implicit model conversions."""

import math

from asrs.experiments.scenarios import OCCUPANCIES, SPLITS
from asrs.strategies.relocation import Nearest

SCHEMA = "asrs-neural-experiment-v1"


def positive_int(value, name, *, allow_zero=False):
    minimum = 0 if allow_zero else 1
    if type(value) is not int or value < minimum:
        raise ValueError(f"invalid_{name}")


def validate_dataset_config(config):
    if set(config) != {
        "cases",
        "episodes",
        "tasks",
        "start",
        "stops",
        "incomplete_episode_policy",
    }:
        raise ValueError("dataset_config_fields")
    positive_int(config["tasks"], "tasks")
    if config["tasks"] > 1000:
        raise ValueError("invalid_tasks")
    positive_int(config["start"], "start", allow_zero=True)
    if config["incomplete_episode_policy"] != "include_observed":
        raise ValueError("unsupported_incomplete_episode_policy")
    if set(config["episodes"]) != set(SPLITS):
        raise ValueError("dataset_split_names")
    for split, count in config["episodes"].items():
        positive_int(count, f"{split}_episodes")
    if not isinstance(config["cases"], list) or not config["cases"]:
        raise ValueError("empty_dataset_cases")
    seen = set()
    for case in config["cases"]:
        if set(case) != {"occupancy", "demand"}:
            raise ValueError("dataset_case_fields")
        occupancy = case["occupancy"]
        count = OCCUPANCIES.get(occupancy) if isinstance(occupancy, str) else occupancy
        if type(count) is not int or not 1 <= count <= 36:
            raise ValueError("invalid_occupancy")
        if case["demand"] not in ("uniform", "hotspot"):
            raise ValueError("invalid_demand")
        key = (count, case["demand"])
        if key in seen:
            raise ValueError("duplicate_dataset_case")
        seen.add(key)
    if set(config["stops"]) != {"horizon_ms", "wall_seconds"}:
        raise ValueError("dataset_stop_fields")
    positive_int(config["stops"]["horizon_ms"], "horizon_ms")
    wall = config["stops"]["wall_seconds"]
    if type(wall) not in (int, float) or not math.isfinite(wall) or wall <= 0:
        raise ValueError("invalid_wall_seconds")
    return config


def validate_config(config):
    if set(config) != {
        "schema",
        "observation",
        "model",
        "training",
        "teacher",
        "dataset",
    }:
        raise ValueError("experiment_config_fields")
    if config["schema"] != SCHEMA or config["teacher"] != Nearest.id:
        raise ValueError("unsupported_experiment_or_teacher")
    validate_dataset_config(config["dataset"])
    training = config["training"]
    if set(training) != {"id", "learning_rate", "seed", "epochs", "batch_size"}:
        raise ValueError("training_config_fields")
    if training["id"] != "behavior_cloning":
        raise ValueError("unsupported_training_method")
    for name in ("epochs", "batch_size"):
        positive_int(training[name], name)
    positive_int(training["seed"], "training_seed", allow_zero=True)
    rate = training["learning_rate"]
    if type(rate) not in (int, float) or not math.isfinite(rate) or rate <= 0:
        raise ValueError("invalid_learning_rate")
    # Imports are optional: ordinary simulator commands do not require PyTorch.
    import torch

    from asrs.inference.model import create_model
    from asrs.inference.observation import create_encoder

    encoder = create_encoder(config["observation"])
    with torch.random.fork_rng(devices=[]):
        create_model(config["model"], encoder.contract)
    return config
