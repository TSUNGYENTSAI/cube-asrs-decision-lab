"""Fixed-grid representation studies; notebooks only configure and inspect runs."""

import json
import uuid
from copy import deepcopy
from pathlib import Path

import torch

from asrs.experiments.demonstrations import split_decisions, validate_dataset
from asrs.experiments.neural import (
    evaluate_closed_loop,
    offline_agreement,
    source_metadata,
)
from asrs.experiments.neural_config import positive_int, validate_config
from asrs.experiments.representation_models import (
    V1_DESIGN,
    RelativePositionEncoder,
    RelativePositionMLP,
    align_interleaved_initialization,
)
from asrs.inference.actions import select_actions
from asrs.inference.model import TinyMLP
from asrs.inference.observation import DistanceEncoder
from asrs.storage import publish_json
from asrs.training.behavior_cloning import fit

VARIANTS = ("v0", "v1_grouped", "v1_interleaved")
LABELS = {
    "v0": "V0 Distance",
    "v1_grouped": "V1 grouped",
    "v1_interleaved": "V1 interleaved",
}


def first_epoch(metrics, threshold):
    return next(
        (
            row["epoch"]
            for row in metrics["history"]
            if row["validation_exact_agreement"] >= threshold
        ),
        None,
    )


def _validate_inputs(config, dataset, settings, schema):
    validate_config(config)
    validate_dataset(dataset)
    if config["dataset"] != dataset["config"]:
        raise ValueError("experiment_dataset_config_mismatch")
    if settings.get("schema") != schema:
        raise ValueError("unsupported_representation_study")
    positive_int(settings["epochs"], "epochs")
    seeds = settings["seeds"]
    if not isinstance(seeds, list) or not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("invalid_study_seeds")
    for seed in seeds:
        positive_int(seed, "training_seed", allow_zero=True)


def _components(variant, hidden_dim=32):
    if variant == "v0":
        return DistanceEncoder(), TinyMLP(hidden_dim=hidden_dim)
    if variant not in VARIANTS:
        raise ValueError("unknown_representation_variant")
    return RelativePositionEncoder(variant.removeprefix("v1_")), RelativePositionMLP(
        hidden_dim
    )


def _train(
    directory, config, dataset, seed, epochs, variant, hidden_dim, align, device
):
    """Own run metadata, RNG isolation and publication; BC owns optimization."""
    directory.mkdir(parents=True, exist_ok=False)
    training = {**config["training"], "seed": seed, "epochs": epochs}
    encoder = (
        DistanceEncoder()
        if variant == "v0"
        else RelativePositionEncoder(variant.removeprefix("v1_"))
    )
    publish_json(
        directory / "config.json",
        {
            "variant": variant,
            "hidden_dim": hidden_dim,
            "training": training,
            "align_v1_initialization": align,
            "observation_contract": encoder.contract,
            "dataset_digest": dataset["dataset_digest"],
            "device": device,
            "torch": str(torch.__version__),
            "source": source_metadata(),
        },
    )
    previous_threads = torch.get_num_threads()
    cuda_devices = list(range(torch.cuda.device_count())) if device == "cuda" else []
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=cuda_devices):
            torch.manual_seed(seed)
            encoder, model = _components(variant, hidden_dim)
            if align and variant == "v1_interleaved":
                align_interleaved_initialization(model)
            model.to(device)
            metrics = fit(
                model,
                encoder,
                split_decisions(dataset, "train"),
                split_decisions(dataset, "validation"),
                training,
            )
            model.cpu()
        torch.save(model.state_dict(), directory / "best-state.pt")
        publish_json(directory / "metrics.json", metrics)
    finally:
        torch.set_num_threads(previous_threads)
    return {
        "representation": LABELS[variant],
        "variant": variant,
        "seed": seed,
        "model": model,
        "encoder": encoder,
        "metrics": metrics,
        "directory": directory,
    }


def _load(directory, config, dataset, seed, epochs, variant, hidden_dim, align):
    saved = json.loads((directory / "config.json").read_text())
    encoder, model = _components(variant, hidden_dim)
    expected = {
        "variant": variant,
        "training": {**config["training"], "seed": seed, "epochs": epochs},
        "observation_contract": encoder.contract,
        "dataset_digest": dataset["dataset_digest"],
        "align_v1_initialization": align,
    }
    if any(saved.get(key) != value for key, value in expected.items()):
        raise ValueError(f"representation_run_mismatch: {directory}")
    model.load_state_dict(
        torch.load(directory / "best-state.pt", map_location="cpu", weights_only=True)
    )
    model.eval()
    metrics = json.loads((directory / "metrics.json").read_text())
    if (
        metrics["epochs_trained"] != epochs
        or len(metrics["history"]) != epochs + 1
        or metrics["trainable_parameters"] != sum(p.numel() for p in model.parameters())
    ):
        raise ValueError(f"representation_metrics_mismatch: {directory}")
    return {
        "representation": LABELS[variant],
        "variant": variant,
        "seed": seed,
        "model": model,
        "encoder": encoder,
        "metrics": metrics,
        "directory": directory,
    }


def compare_representations(config, dataset, output, settings, *, baseline=None):
    """Explicit saved baseline or fresh run; never depend on a notebook's globals."""
    _validate_inputs(config, dataset, settings, "asrs-representation-study-v1")
    if set(settings) != {"schema", "seeds", "epochs", "align_initialization"}:
        raise ValueError("representation_settings_fields")
    if type(settings["align_initialization"]) is not bool:
        raise ValueError("invalid_initialization_control")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    expected = {
        "dataset_digest": dataset["dataset_digest"],
        "base_config": config,
        "seeds": settings["seeds"],
        "epochs": settings["epochs"],
        "v1_design": V1_DESIGN,
        "align_v1_initialization": settings["align_initialization"],
        "variants": list(VARIANTS),
        "device": device,
        "torch": str(torch.__version__),
    }
    if baseline is not None:
        directory = Path(baseline).resolve()
        saved = json.loads((directory / "study.json").read_text())
        if any(saved.get(key) != value for key, value in expected.items()):
            raise ValueError("representation_baseline_mismatch")
    else:
        directory = Path(output).resolve() / str(uuid.uuid4())
        publish_json(
            directory / "study.json",
            {
                **expected,
                "schema": settings["schema"],
                "settings": settings,
                "source": source_metadata(),
                "cuda": torch.version.cuda,
                "gpu": torch.cuda.get_device_name() if device == "cuda" else None,
            },
        )
    results = []
    for seed in settings["seeds"]:
        for variant in VARIANTS:
            run = directory / f"seed-{seed}" / variant
            args = (
                run,
                config,
                dataset,
                seed,
                settings["epochs"],
                variant,
                32,
                settings["align_initialization"],
            )
            if baseline is None:
                print("Training:", variant, "seed:", seed, flush=True)
                result = _train(*args, device)
            else:
                result = _load(*args)
            results.append(result)
    if baseline is None:
        publish_json(
            directory / "comparison.json",
            {
                "schema": settings["schema"],
                "dataset_digest": dataset["dataset_digest"],
                "runs": [
                    {
                        "variant": r["variant"],
                        "seed": r["seed"],
                        "directory": str(r["directory"].relative_to(directory)),
                    }
                    for r in results
                ],
            },
        )
    return directory, results


def compare_parameter_budgets(
    config,
    dataset,
    root,
    baseline_directory,
    baseline_results,
    settings,
    *,
    force=False,
    output=None,
):
    """Reuse matching baseline runs and train only the two additional widths."""
    _validate_inputs(config, dataset, settings, "asrs-parameter-study-v1")
    if set(settings) != {"schema", "seeds", "epochs", "plan"}:
        raise ValueError("parameter_settings_fields")
    root, baseline_directory = Path(root).resolve(), Path(baseline_directory).resolve()
    baseline = json.loads((baseline_directory / "study.json").read_text())
    device = "cuda" if torch.cuda.is_available() else "cpu"
    for key, value in {
        "dataset_digest": dataset["dataset_digest"],
        "base_config": config,
        "seeds": settings["seeds"],
        "epochs": settings["epochs"],
        "v1_design": V1_DESIGN,
        "device": device,
        "torch": str(torch.__version__),
    }.items():
        if baseline.get(key) != value:
            raise ValueError(f"parameter_baseline_mismatch: {key}")
    plan = settings["plan"]
    if not plan or len({item["id"] for item in plan}) != len(plan):
        raise ValueError("invalid_parameter_plan")
    for item in plan:
        positive_int(item["hidden_dim"], "hidden_dim")
        if item["observation"] not in ("distance_v0", "relative_xy_grouped"):
            raise ValueError("unsupported_parameter_observation")
        input_dim = 9 if item["observation"] == "distance_v0" else 18
        if (input_dim + 1) * item["hidden_dim"] + (item["hidden_dim"] + 1) * 9 != item[
            "parameters"
        ]:
            raise ValueError("parameter_count_mismatch")
        if item["baseline_variant"] is not None:
            expected_variant = "v0" if input_dim == 9 else "v1_grouped"
            if item["baseline_variant"] != expected_variant or item["hidden_dim"] != 32:
                raise ValueError("invalid_baseline_reuse")
    expected = {
        "baseline_study": str(baseline_directory.relative_to(root)),
        "plan": plan,
        "dataset_digest": dataset["dataset_digest"],
        "base_config": config,
        "seeds": settings["seeds"],
        "epochs": settings["epochs"],
        "v1_design": V1_DESIGN,
        "device": device,
        "torch": str(torch.__version__),
    }
    pm_root = (
        Path(output).resolve()
        if output is not None
        else root / "artifacts/observation-representation/parameter-matched"
    )
    if not force:
        for manifest in sorted(
            pm_root.glob("*/comparison.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ):
            saved = json.loads(manifest.read_text())
            if saved["settings"] != expected:
                continue
            expected_runs = [
                (item["id"], seed) for item in plan for seed in settings["seeds"]
            ]
            if [(row["id"], row["seed"]) for row in saved["runs"]] != expected_runs:
                raise ValueError("parameter_run_manifest_mismatch")
            results = []
            for row in saved["runs"]:
                run = root / row["directory"]
                metrics = json.loads((run / "metrics.json").read_text())
                if (
                    metrics["epochs_trained"] != settings["epochs"]
                    or metrics["trainable_parameters"] != row["parameters"]
                    or len(metrics["history"]) != settings["epochs"] + 1
                    or not (run / "best-state.pt").is_file()
                ):
                    raise ValueError("parameter_metrics_mismatch")
                results.append({**row, "directory": run, "metrics": metrics})
            return manifest.parent, results
    directory = pm_root / str(uuid.uuid4())
    publish_json(
        directory / "study.json",
        {
            **expected,
            "schema": settings["schema"],
            "settings": settings,
            "source": source_metadata(),
        },
    )
    results = []
    for item in plan:
        for seed in settings["seeds"]:
            if item["baseline_variant"] is not None:
                result = next(
                    r
                    for r in baseline_results
                    if r["variant"] == item["baseline_variant"] and r["seed"] == seed
                )
            else:
                variant = "v0" if item["observation"] == "distance_v0" else "v1_grouped"
                result = _train(
                    directory / item["id"] / f"seed-{seed}",
                    config,
                    dataset,
                    seed,
                    settings["epochs"],
                    variant,
                    item["hidden_dim"],
                    False,
                    device,
                )
            if result["metrics"]["trainable_parameters"] != item["parameters"]:
                raise ValueError("parameter_count_mismatch")
            results.append(
                {
                    **item,
                    "seed": seed,
                    "directory": result["directory"],
                    "metrics": result["metrics"],
                }
            )
    references = [
        {
            **{k: v for k, v in r.items() if k not in ("metrics", "directory")},
            "directory": str(r["directory"].relative_to(root)),
        }
        for r in results
    ]
    publish_json(
        directory / "comparison.json", {"settings": expected, "runs": references}
    )
    return directory, results


class RepresentationStrategy:
    """An explicit in-memory study policy, separate from deployable checkpoints."""

    def __init__(self, model, encoder, policy_id):
        self.model, self.encoder, self.id = model, encoder, policy_id

    @torch.inference_mode()
    def __call__(self, context):
        observation = self.encoder(context)
        index = select_actions(
            self.model(observation.features), observation.legal_mask
        ).item()
        return context.action_ids[index]


def evaluate_representations(results, dataset, study_directory, *, closed_loop=False):
    validate_dataset(dataset)
    directory = Path(study_directory) / "evaluations" / str(uuid.uuid4())
    rows = []
    for result in results:
        metadata = json.loads((result["directory"] / "config.json").read_text())
        if metadata["dataset_digest"] != dataset["dataset_digest"]:
            raise ValueError("evaluation_dataset_mismatch")
        model = deepcopy(result["model"]).cpu()
        model.load_state_dict(
            torch.load(
                result["directory"] / "best-state.pt",
                map_location="cpu",
                weights_only=True,
            )
        )
        model.eval().requires_grad_(False)
        strategy = RepresentationStrategy(
            model,
            result["encoder"],
            f"representation-{result['seed']}-{result['variant']}",
        )
        offline = offline_agreement(
            model, result["encoder"], split_decisions(dataset, "test")
        )
        row = {
            "representation": result["representation"],
            "seed": result["seed"],
            "test agreement": offline["exact_agreement"],
            "test tie agreement": offline["tie_agreement"],
        }
        report = {
            "offline": offline,
            "dataset_digest": dataset["dataset_digest"],
            "source": source_metadata(),
        }
        run = directory / f"seed-{result['seed']}" / result["variant"]
        if closed_loop:
            closed = evaluate_closed_loop(dataset, strategy, run)
            report["closed_loop"] = closed
            row.update(
                {
                    "completed pairs": closed["completed_pairs"],
                    "planned pairs": closed["planned_pairs"],
                    "mean model-minus-teacher ms": closed["completed_pair_delta_ms"][
                        "mean"
                    ],
                }
            )
        publish_json(run / "evaluation.json", report)
        rows.append(row)
    return directory, rows


def find_representation_study(config, dataset, output, settings):
    """Find a completed local study; callers display its recorded source revision."""
    device = "cuda" if torch.cuda.is_available() else "cpu"
    expected = {
        "dataset_digest": dataset["dataset_digest"],
        "base_config": config,
        "seeds": settings["seeds"],
        "epochs": settings["epochs"],
        "v1_design": V1_DESIGN,
        "align_v1_initialization": settings["align_initialization"],
        "variants": list(VARIANTS),
        "device": device,
        "torch": str(torch.__version__),
    }
    manifests = sorted(
        Path(output).glob("*/study.json"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    for manifest in manifests:
        saved = json.loads(manifest.read_text())
        if any(saved.get(key) != value for key, value in expected.items()):
            continue
        if all(
            (manifest.parent / f"seed-{seed}" / variant / name).is_file()
            for seed in settings["seeds"]
            for variant in VARIANTS
            for name in ("config.json", "metrics.json", "best-state.pt")
        ):
            return manifest.parent
    return None
