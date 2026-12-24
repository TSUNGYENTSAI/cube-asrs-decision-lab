"""Matched-workload frozen-policy evaluation and observable relocation behavior."""

import json
import statistics
import time
import uuid
from pathlib import Path

import torch

from asrs.experiments.neural import source_metadata
from asrs.experiments.persistent import paired_stats
from asrs.experiments.ppo_training import load_ppo_checkpoint
from asrs.inference.actions import mask_logits
from asrs.scenarios.randomized import scenario_partition
from asrs.simulation.domain import digest
from asrs.storage import publish_json
from asrs.strategies.neural import NeuralStrategy
from asrs.strategies.relocation import Emptiest, Nearest, Random
from asrs.training.environment import run_strategy
from asrs.training.rewards import complete_episode_rewards

SCHEMA = "asrs-ppo-evaluation-v1"
METRICS = (
    "completion_seconds",
    "mean_relocation_distance",
    "relocation_count",
    "stack_height_variance",
    "nearest_action_agreement",
    "nearest_distance_agreement",
    "mean_excess_relocation_distance",
    "mean_probability_mass_on_nearest_distance",
    "mean_probability_on_fixed_nearest",
)


def validate_evaluation_config(config):
    if (
        set(config)
        != {
            "schema",
            "episodes",
            "tasks",
            "split",
            "partition_start",
            "occupancy",
            "demand",
            "policy_seed",
            "ppo_action_modes",
            "stops",
        }
        or config["schema"] != SCHEMA
    ):
        raise ValueError("ppo_evaluation_config_fields")
    if (
        config["split"] != "validation"
        or config["occupancy"] != "Reference"
        or config["demand"] != "uniform"
    ):
        raise ValueError("ppo_evaluation_requires_reference_uniform_validation")
    for name in ("episodes", "tasks", "partition_start", "policy_seed"):
        minimum = 1 if name in ("episodes", "tasks") else 0
        if type(config[name]) is not int or config[name] < minimum:
            raise ValueError(f"invalid_evaluation_{name}")
    modes = config["ppo_action_modes"]
    if (
        not isinstance(modes, list)
        or not modes
        or len(set(modes)) != len(modes)
        or any(m not in ("sample", "argmax") for m in modes)
    ):
        raise ValueError("invalid_ppo_evaluation_action_modes")
    stops = config["stops"]
    if (
        set(stops) != {"horizon_ms", "wall_seconds"}
        or type(stops["horizon_ms"]) is not int
        or stops["horizon_ms"] < 1
        or type(stops["wall_seconds"]) not in (float, int)
        or not 0 < stops["wall_seconds"] < float("inf")
    ):
        raise ValueError("invalid_ppo_evaluation_stops")


class FrozenPPO:
    """Experimental checkpoint adapter; no workload or future context reaches it."""

    def __init__(self, model, encoder, *, mode, seed, iteration):
        if mode not in ("sample", "argmax"):
            raise ValueError("invalid_ppo_evaluation_action_mode")
        self.id = f"ppo_iteration_{iteration}_{mode}"
        self.model, self.encoder, self.mode = model, encoder, mode
        self.seed = seed
        self.predictions = []
        self.last_probabilities = None
        self.generator = torch.Generator().manual_seed(seed)

    @torch.no_grad()
    def __call__(self, context):
        observation = self.encoder(context)
        logits, scaled_value = self.model(observation.features)
        self.predictions.append(
            {
                "remaining_tasks": context.task_count - context.task_index,
                "critic_value_seconds": scaled_value.item()
                * self.model.value_scale_seconds,
            }
        )
        masked = mask_logits(logits, observation.legal_mask)
        probabilities = torch.distributions.Categorical(logits=masked).probs
        self.last_probabilities = probabilities.tolist()
        if self.mode == "sample":
            action = torch.multinomial(
                probabilities, 1, generator=self.generator
            ).item()
        else:
            action = masked.argmax().item()
        return context.action_ids[action]


class ObservedRelocations:
    """Observe one actual strategy call per decision, using simulator distances."""

    def __init__(self, strategy):
        self.strategy = strategy
        self.id = strategy.id
        self.seed = getattr(strategy, "seed", 0)
        self.decisions = []

    def __call__(self, context):
        destination = self.strategy(context)
        fixed_nearest = min(
            context.candidates,
            key=lambda candidate: (candidate.distance, candidate.rank),
        )
        minimum_distance = fixed_nearest.distance
        nearest_distance_stacks = [
            candidate.stack
            for candidate in context.candidates
            if candidate.distance == minimum_distance
        ]
        probabilities = getattr(self.strategy, "last_probabilities", None)
        probability_mass = None
        fixed_nearest_probability = None
        selected_probability = None
        if probabilities is not None:
            probability_by_stack = dict(zip(context.action_ids, probabilities))
            probability_mass = sum(
                probability_by_stack[stack] for stack in nearest_distance_stacks
            )
            fixed_nearest_probability = probability_by_stack[fixed_nearest.stack]
            selected_probability = probability_by_stack[destination]
        self.decisions.append(
            {
                "source": context.source,
                "destination": destination,
                "distance": context.stack_distances[destination],
                "minimum_legal_distance": minimum_distance,
                "fixed_nearest_destination": fixed_nearest.stack,
                "nearest_distance_destinations": nearest_distance_stacks,
                "matches_fixed_nearest": destination == fixed_nearest.stack,
                "matches_nearest_distance": destination in nearest_distance_stacks,
                "excess_relocation_distance": context.stack_distances[destination]
                - minimum_distance,
                "probability_mass_on_nearest_distance": probability_mass,
                "probability_on_fixed_nearest": fixed_nearest_probability,
                "selected_action_probability": selected_probability,
                "time_ms": context.time_ms,
            }
        )
        return destination


def behavior_metrics(episode, decisions):
    """One episode is the statistical unit; task snapshots share that episode."""
    accounting = complete_episode_rewards(episode)
    if (
        len(decisions) != len(episode["actions"])
        or len(decisions) != episode["summary"]["blocker_relocations"]
    ):
        raise ValueError("evaluation_relocation_count_mismatch")
    if any(
        d["destination"] != a["destination"] or d["time_ms"] != a["time_ms"]
        for d, a in zip(decisions, episode["actions"])
    ):
        raise ValueError("evaluation_action_observation_mismatch")
    distances = [d["distance"] for d in decisions]
    nearest_probability_mass = [
        d["probability_mass_on_nearest_distance"]
        for d in decisions
        if d["probability_mass_on_nearest_distance"] is not None
    ]
    fixed_nearest_probabilities = [
        d["probability_on_fixed_nearest"]
        for d in decisions
        if d["probability_on_fixed_nearest"] is not None
    ]
    variances = [
        statistics.pvariance(task["inventory_end"]["heights"].values())
        for task in episode["tasks"]
    ]
    return {
        "completion_seconds": accounting["completion_seconds"],
        "mean_relocation_distance": statistics.mean(distances) if distances else None,
        "relocation_count": len(distances),
        "total_relocation_distance": sum(distances),
        "stack_height_variance": statistics.mean(variances),
        "task_end_height_variances": variances,
        "nearest_action_agreement": statistics.mean(
            d["matches_fixed_nearest"] for d in decisions
        )
        if decisions
        else None,
        "nearest_distance_agreement": statistics.mean(
            d["matches_nearest_distance"] for d in decisions
        )
        if decisions
        else None,
        "mean_excess_relocation_distance": statistics.mean(
            d["excess_relocation_distance"] for d in decisions
        )
        if decisions
        else None,
        "mean_probability_mass_on_nearest_distance": statistics.mean(
            nearest_probability_mass
        )
        if nearest_probability_mass
        else None,
        "mean_probability_on_fixed_nearest": statistics.mean(
            fixed_nearest_probabilities
        )
        if fixed_nearest_probabilities
        else None,
    }


def evaluation_summary(rows):
    labels = list(dict.fromkeys(row["policy"] for row in rows))
    summaries = []
    for label in labels:
        selected = [r for r in rows if r["policy"] == label]
        summaries.append(
            {
                "policy": label,
                "episodes": len(selected),
                "metrics": {
                    name: paired_stats(
                        [r[name] for r in selected if r[name] is not None]
                    )
                    for name in METRICS
                },
            }
        )
    return summaries


def paired_comparisons(rows, *, reference="nearest"):
    """Describe paired episode differences, not independent relocation samples."""
    baseline = {row["case_index"]: row for row in rows if row["policy"] == reference}
    output = []
    for label in dict.fromkeys(row["policy"] for row in rows):
        if label == reference:
            continue
        selected = [row for row in rows if row["policy"] == label]
        if not baseline:
            continue
        if {r["case_index"] for r in selected} != set(baseline):
            raise ValueError("evaluation_unpaired_cases")
        output.append(
            {
                "policy": label,
                "reference": reference,
                "delta_metrics": {
                    metric: paired_stats(
                        [
                            row[metric] - baseline[row["case_index"]][metric]
                            for row in selected
                            if row[metric] is not None
                            and baseline[row["case_index"]][metric] is not None
                        ]
                    )
                    for metric in METRICS
                },
                "completion_wins": sum(
                    row["completion_seconds"]
                    < baseline[row["case_index"]]["completion_seconds"]
                    for row in selected
                ),
            }
        )
    return output


def run_ppo_evaluation(
    config,
    training_directory,
    output,
    *,
    iterations=(0, 20),
    include_baselines=True,
    bc_checkpoint=None,
):
    validate_evaluation_config(config)
    if (
        not iterations
        or len(set(iterations)) != len(iterations)
        or any(type(i) is not int or i < 0 for i in iterations)
    ):
        raise ValueError("invalid_evaluation_iterations")
    training_directory = Path(training_directory).resolve()
    bc_checkpoint = Path(bc_checkpoint).resolve() if bc_checkpoint is not None else None
    if bc_checkpoint is not None:
        # Load once at the artifact boundary to reject an incompatible checkpoint
        # before any evaluation episode is published.
        NeuralStrategy(bc_checkpoint)
    training_metadata = json.loads((training_directory / "config.json").read_text())
    training_report = json.loads((training_directory / "report.json").read_text())
    if training_report["outcome"] != "completed":
        raise ValueError("evaluation_requires_complete_training_evidence")
    checkpoints = {}
    for iteration in iterations:
        if iteration > len(training_report["iterations"]):
            raise ValueError("evaluation_checkpoint_outside_training")
        path = training_directory / (
            "initial.pt" if iteration == 0 else f"iterations/{iteration:04}/after.pt"
        )
        saved = torch.load(path, map_location="cpu", weights_only=True)
        if saved["iteration"] != iteration:
            raise ValueError("evaluation_checkpoint_iteration_mismatch")
        checkpoints[iteration] = (path, *load_ppo_checkpoint(path))
    cases = scenario_partition(
        config["split"],
        config["episodes"],
        start=config["partition_start"],
        occupancy=config["occupancy"],
        demand=config["demand"],
        tasks=config["tasks"],
    )
    training_inputs = json.loads((training_directory / "inputs.json").read_text())[
        "cases"
    ]
    train_seeds = {
        (x["provenance"]["inventory_seed"], x["provenance"]["demand_seed"])
        for x in training_inputs
    }
    if any(
        (x["provenance"]["inventory_seed"], x["provenance"]["demand_seed"])
        in train_seeds
        for x in cases
    ):
        raise ValueError("evaluation_training_seed_overlap")
    directory = Path(output).resolve() / str(uuid.uuid4())
    publish_json(
        directory / "config.json",
        {
            "schema": SCHEMA,
            "config": config,
            "source": source_metadata(),
            "training_directory": str(training_directory),
            "training_source": training_metadata["source"],
            "checkpoints": {str(i): str(item[0]) for i, item in checkpoints.items()},
            "include_baselines": include_baselines,
            "bc_checkpoint": str(bc_checkpoint) if bc_checkpoint is not None else None,
            "inputs_digest": digest(cases),
            "metric_definitions": {
                "mean_relocation_distance": "mean per episode of blocker source-to-destination Manhattan grid steps; no actions => null",
                "relocation_count": "blocker relocations per complete episode",
                "stack_height_variance": "mean over completed tasks of population variance of nine stack heights after return/retract",
                "nearest_action_agreement": "fraction of decisions matching Nearest's fixed distance-then-rank choice",
                "nearest_distance_agreement": "fraction choosing any legal action at the minimum distance",
                "mean_excess_relocation_distance": "chosen distance minus minimum legal distance, averaged within episode",
                "mean_probability_mass_on_nearest_distance": "actor probability summed over all minimum-distance legal actions; PPO only",
                "mean_probability_on_fixed_nearest": "actor probability on Nearest's fixed tie-broken action; PPO only",
                "summary_weighting": "equal episode weighting; null distances excluded, counts explicit",
            },
        },
    )
    publish_json(
        directory / "inputs.json", {"cases": cases, "inputs_digest": digest(cases)}
    )
    previous_threads = torch.get_num_threads()
    started = time.perf_counter()
    rows = []
    case_index, label = None, None
    try:
        torch.set_num_threads(1)
        for case_index, case in enumerate(cases):
            seed = config["policy_seed"] + case_index
            strategies = []
            if include_baselines:
                strategies.extend(
                    (
                        ("random", Random(seed)),
                        ("nearest", Nearest()),
                        ("emptiest", Emptiest()),
                    )
                )
                if bc_checkpoint is not None:
                    strategies.append(("bc_nearest", NeuralStrategy(bc_checkpoint)))
            for iteration, (_, model, encoder) in checkpoints.items():
                for mode in config["ppo_action_modes"]:
                    label = f"ppo_{iteration}_{mode}"
                    strategies.append(
                        (
                            label,
                            FrozenPPO(
                                model,
                                encoder,
                                mode=mode,
                                seed=seed,
                                iteration=iteration,
                            ),
                        )
                    )
            for label, strategy in strategies:
                observed = ObservedRelocations(strategy)
                episode = run_strategy(
                    case["scenario"], case["workload"], observed, **config["stops"]
                )
                episode_path = directory / "episodes" / label / f"{case_index:04}.json"
                publish_json(episode_path, episode)
                metrics = behavior_metrics(episode, observed.decisions)
                if isinstance(strategy, FrozenPPO):
                    rewards = complete_episode_rewards(episode)[
                        "action_rewards_seconds"
                    ]
                    future_return = 0.0
                    predictions = [dict(p) for p in strategy.predictions]
                    for prediction, reward in zip(
                        reversed(predictions), reversed(rewards)
                    ):
                        future_return += reward
                        prediction.update(
                            reward_seconds=reward, mc_return_seconds=future_return
                        )
                    publish_json(
                        directory / "critic" / label / f"{case_index:04}.json",
                        {
                            "case_index": case_index,
                            "policy": label,
                            "records": predictions,
                        },
                    )
                row = {
                    "case_index": case_index,
                    "policy": label,
                    "policy_seed": seed,
                    "scenario_hash": case["provenance"]["scenario_hash"],
                    "workload_hash": case["provenance"]["workload_hash"],
                    "episode": str(episode_path.relative_to(directory)),
                    **metrics,
                }
                publish_json(
                    directory / "behavior" / label / f"{case_index:04}.json",
                    {"metrics": metrics, "decisions": observed.decisions},
                )
                rows.append(row)
            print(
                f"Evaluation {case_index + 1}/{len(cases)}: {len(strategies)} complete policies",
                flush=True,
            )
        report = {
            "schema": SCHEMA,
            "outcome": "completed",
            "inputs_digest": digest(cases),
            "rows": rows,
            "summary": evaluation_summary(rows),
            "paired_vs_nearest": paired_comparisons(rows),
            "completed_episodes": len(rows),
            "wall_seconds": time.perf_counter() - started,
            "interpretation": "Exploratory validation on fixed workloads, one trained seed. Policy sampling uses one stream per case/checkpoint; argmax is a separate diagnostic. Not an untouched test or a convergence criterion.",
        }
        publish_json(directory / "report.json", report)
    except Exception as error:
        publish_json(
            directory / "failure.json",
            {
                "case_index": case_index,
                "policy": label,
                "completed_episodes": len(rows),
                "reason": str(error),
                "error_type": type(error).__name__,
            },
        )
        raise
    finally:
        torch.set_num_threads(previous_threads)
    return directory, report


def load_or_run_evaluation(
    config,
    training_directory,
    output,
    *,
    iterations=(0, 20),
    include_baselines=True,
    bc_checkpoint=None,
    force=False,
):
    validate_evaluation_config(config)
    training_directory = str(Path(training_directory).resolve())
    bc_checkpoint = (
        str(Path(bc_checkpoint).resolve()) if bc_checkpoint is not None else None
    )
    if not force:
        for path in sorted(
            Path(output).glob("*/config.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ):
            saved = json.loads(path.read_text())
            if (
                saved.get("config") != config
                or saved.get("training_directory") != training_directory
                or saved.get("include_baselines") != include_baselines
                or saved.get("bc_checkpoint") != bc_checkpoint
                or set(saved.get("checkpoints", {})) != {str(i) for i in iterations}
            ):
                continue
            report_path = path.parent / "report.json"
            if not report_path.is_file():
                continue
            report = json.loads(report_path.read_text())
            if report["outcome"] != "completed" or any(
                not (path.parent / row["episode"]).is_file() for row in report["rows"]
            ):
                raise ValueError("incomplete_evaluation_evidence")
            return path.parent, report
    return run_ppo_evaluation(
        config,
        training_directory,
        output,
        iterations=iterations,
        include_baselines=include_baselines,
        bc_checkpoint=bc_checkpoint,
    )


def compare_evaluations(directories):
    """Join separately run checkpoint evaluations only when workload controls match."""
    config, inputs_digest, rows = None, None, []
    seen = set()
    for directory in map(Path, directories):
        metadata = json.loads((directory / "config.json").read_text())
        report = json.loads((directory / "report.json").read_text())
        if report["outcome"] != "completed":
            raise ValueError("incomplete_evaluation")
        if config is not None and (
            metadata["config"] != config or report["inputs_digest"] != inputs_digest
        ):
            raise ValueError("evaluation_controls_mismatch")
        config, inputs_digest = metadata["config"], report["inputs_digest"]
        for row in report["rows"]:
            key = (row["policy"], row["case_index"])
            if key in seen:
                raise ValueError("duplicate_evaluation_policy_case")
            seen.add(key)
            rows.append({**row, "directory": str(directory.resolve())})
    return {
        "summary": evaluation_summary(rows),
        "paired_vs_nearest": paired_comparisons(rows),
        "rows": rows,
    }
