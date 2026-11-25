"""Config-driven neural runs and two distinct evaluations on the existing simulator."""

import subprocess
import uuid
from collections import Counter
from pathlib import Path

import torch
from torch.nn import functional as F

from asrs.experiments.demonstrations import (
    dataset_coverage,
    split_decisions,
    validate_dataset,
)
from asrs.experiments.neural_config import validate_config
from asrs.experiments.persistent import paired_stats
from asrs.inference.actions import mask_logits
from asrs.inference.checkpoint import save_checkpoint
from asrs.inference.model import create_model
from asrs.inference.observation import create_encoder
from asrs.simulation.persistent import runtime_info
from asrs.storage import publish_json
from asrs.strategies.neural import NeuralStrategy
from asrs.strategies.relocation import Nearest
from asrs.training.behavior_cloning import decision_tensors, fit
from asrs.training.environment import run_strategy


def source_metadata():
    root = Path(__file__).resolve().parents[3]
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=root, text=True
            )
        )
    except (OSError, subprocess.CalledProcessError):
        revision, dirty = None, None
    return {"git_revision": revision, "git_dirty": dirty}


def train_run(config, dataset, output):
    validate_config(config)
    validate_dataset(dataset)
    if dataset["config"] != config["dataset"]:
        raise ValueError("experiment_dataset_config_mismatch")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    run_id = str(uuid.uuid4())
    directory = Path(output) / "runs" / run_id
    directory.mkdir(parents=True, exist_ok=False)
    metadata = {
        "schema": "asrs-neural-run-v1",
        "run_id": run_id,
        "dataset_digest": dataset["dataset_digest"],
        "config": config,
        "runtime": {
            **runtime_info(),
            "torch": str(torch.__version__),
            "device": device,
            "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
            "cuda": torch.version.cuda,
            "threads": 1,
        },
        "source": source_metadata(),
        "coverage": dataset_coverage(dataset),
    }
    publish_json(directory / "config.json", metadata)
    previous_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        cuda_devices = []
        if device == "cuda":
            cuda_devices = list(range(torch.cuda.device_count()))
        with torch.random.fork_rng(devices=cuda_devices):
            torch.manual_seed(config["training"]["seed"])
            encoder = create_encoder(config["observation"])
            model = create_model(config["model"], encoder.contract).to(device)
            metrics = fit(
                model,
                encoder,
                split_decisions(dataset, "train"),
                split_decisions(dataset, "validation"),
                config["training"],
            )
            model.cpu()
            save_checkpoint(directory / "best.pt", model, encoder, f"neural-{run_id}")
        publish_json(directory / "metrics.json", metrics)
    finally:
        torch.set_num_threads(previous_threads)
    return directory


@torch.inference_mode()
def offline_agreement(model, encoder, records):
    if not records:
        return {
            "decisions": 0,
            "loss": None,
            "exact_matches": 0,
            "exact_agreement": None,
            "nearest_legal_matches": 0,
            "nearest_legal_agreement": None,
            "tie_decisions": 0,
            "tie_exact_matches": 0,
            "tie_agreement": None,
        }
    features, masks, labels = decision_tensors(records, encoder)
    logits = mask_logits(model(features), masks)
    predictions = logits.argmax(-1)
    exact = (predictions == labels).tolist()
    nearest_hits, tie_exact = [], []
    for index, record in enumerate(records):
        context = record["context"]
        distances = context["stack_distances"]
        legal = [candidate["stack"] for candidate in context["candidates"]]
        minimum = min(distances[stack] for stack in legal)
        chosen = context["action_ids"][predictions[index].item()]
        nearest_hits.append(distances[chosen] == minimum)
        if sum(distances[stack] == minimum for stack in legal) > 1:
            tie_exact.append(exact[index])
    return {
        "decisions": len(records),
        "loss": F.cross_entropy(logits, labels).item(),
        "exact_matches": sum(exact),
        "exact_agreement": sum(exact) / len(records),
        "nearest_legal_matches": sum(nearest_hits),
        "nearest_legal_agreement": sum(nearest_hits) / len(records),
        "tie_decisions": len(tie_exact),
        "tie_exact_matches": sum(tie_exact),
        "tie_agreement": sum(tie_exact) / len(tie_exact) if tie_exact else None,
    }


def evaluate_closed_loop(dataset, strategy, directory, *, split="test"):
    pairs = []
    for episode in dataset["episodes"]:
        if episode["split"] != split:
            continue
        inputs = episode["inputs"]
        results = {}
        for name, policy in (("teacher", Nearest()), ("model", strategy)):
            result = run_strategy(
                inputs["scenario"], inputs["workload"], policy, **inputs["stops"]
            )
            artifact = Path("episodes") / f"{episode['episode_id']}.{name}.json"
            publish_json(Path(directory) / artifact, result)
            results[name] = {"artifact": str(artifact), "summary": result["summary"]}
        teacher, model = results["teacher"]["summary"], results["model"]["summary"]
        eligible = teacher["outcome"] == model["outcome"] == "completed"
        pairs.append(
            {
                "episode_id": episode["episode_id"],
                "case": episode["case"],
                "provenance": episode["provenance"],
                "scenario_hash": inputs["scenario_hash"],
                "workload_hash": inputs["workload_hash"],
                "stops": inputs["stops"],
                **results,
                "eligible": eligible,
                "delta_completion_ms": model["completion_ms"] - teacher["completion_ms"]
                if eligible
                else None,
                "delta_relocations": model["blocker_relocations"]
                - teacher["blocker_relocations"]
                if eligible
                else None,
            }
        )
    eligible_pairs = [pair for pair in pairs if pair["eligible"]]
    return {
        "unit": "paired_episode",
        "delta_direction": "model_minus_teacher",
        "planned_pairs": len(pairs),
        "completed_pairs": len(eligible_pairs),
        "all_pairs_completed": bool(pairs) and len(eligible_pairs) == len(pairs),
        "teacher_outcomes": dict(
            Counter(pair["teacher"]["summary"]["outcome"] for pair in pairs)
        ),
        "model_outcomes": dict(
            Counter(pair["model"]["summary"]["outcome"] for pair in pairs)
        ),
        "completed_pair_delta_ms": paired_stats(
            [pair["delta_completion_ms"] for pair in eligible_pairs]
        ),
        "completed_pair_delta_relocations": paired_stats(
            [pair["delta_relocations"] for pair in eligible_pairs]
        ),
        "pairs": pairs,
    }


def evaluate_run(directory, dataset):
    import json

    directory = Path(directory)
    metadata = json.loads((directory / "config.json").read_text())
    validate_dataset(dataset)
    if (
        metadata["schema"] != "asrs-neural-run-v1"
        or metadata["dataset_digest"] != dataset["dataset_digest"]
    ):
        raise ValueError("evaluation_dataset_mismatch")
    if (directory / "evaluation.json").exists() or (directory / "episodes").exists():
        raise FileExistsError("run_already_evaluated")
    strategy = NeuralStrategy(directory / "best.pt")
    if (
        strategy.id != f"neural-{metadata['run_id']}"
        or strategy.model.config != metadata["config"]["model"]
        or strategy.encoder.config != metadata["config"]["observation"]
    ):
        raise ValueError("evaluation_checkpoint_run_mismatch")
    report = {
        "schema": "asrs-neural-evaluation-v1",
        "run_id": metadata["run_id"],
        "dataset_digest": dataset["dataset_digest"],
        "split": "test",
        "runtime": {**runtime_info(), "torch": str(torch.__version__)},
        "source": source_metadata(),
        "offline": offline_agreement(
            strategy.model, strategy.encoder, split_decisions(dataset, "test")
        ),
        "closed_loop": evaluate_closed_loop(dataset, strategy, directory),
    }
    publish_json(directory / "evaluation.json", report)
    return report
