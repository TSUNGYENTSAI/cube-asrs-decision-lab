"""Bounded PPO inspection, pilot and extended studies, with durable inputs and update evidence."""

import json
import math
import time
import uuid
from pathlib import Path

import torch

from asrs.experiments.neural import source_metadata
from asrs.experiments.ppo_model import IndependentActorCritic
from asrs.experiments.ppo_observation import RoleInventoryEncoder
from asrs.scenarios.randomized import scenario_partition
from asrs.simulation.domain import digest
from asrs.simulation.persistent import runtime_info
from asrs.storage import publish_json
from asrs.training.ppo import update_ppo
from asrs.training.rollouts import (
    EpisodeCollectionError,
    collect_episode,
    prepare_rollout,
)

SCHEMA = "asrs-ppo-training-v1"


def validate_ppo_config(config):
    if set(config) != {
        "schema",
        "stage",
        "iterations",
        "episodes_per_rollout",
        "tasks",
        "training_seed",
        "partition_start",
        "occupancy",
        "demand",
        "observation",
        "optimizer",
        "stops",
    }:
        raise ValueError("ppo_config_fields")
    if config["schema"] != SCHEMA or config["stage"] not in (
        "single_iteration_inspection",
        "pilot",
        "extended_training",
    ):
        raise ValueError("ppo_study_schema_or_stage")
    if config["observation"] != {"id": "role_inventory_v1", "future_k": 0}:
        raise ValueError("unsupported_ppo_observation")
    if config["occupancy"] != "Reference" or config["demand"] != "uniform":
        raise ValueError("role_baseline_requires_27_homogeneous_bins_uniform_demand")
    for key in (
        "iterations",
        "episodes_per_rollout",
        "tasks",
        "training_seed",
        "partition_start",
    ):
        minimum = 0 if key in ("training_seed", "partition_start") else 1
        if type(config[key]) is not int or config[key] < minimum:
            raise ValueError(f"invalid_ppo_{key}")
    optimizer = config["optimizer"]
    if set(optimizer) != {
        "learning_rate",
        "gae_lambda",
        "clip_ratio",
        "entropy_coefficient",
        "update_epochs",
        "minibatch_size",
        "max_gradient_norm",
        "value_loss_coefficient",
        "adam_betas",
        "adam_epsilon",
    }:
        raise ValueError("ppo_optimizer_fields")
    for key in (
        "learning_rate",
        "max_gradient_norm",
        "value_loss_coefficient",
        "adam_epsilon",
        "clip_ratio",
        "entropy_coefficient",
        "gae_lambda",
    ):
        value = optimizer[key]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"invalid_ppo_{key}")
    if any(
        optimizer[key] <= 0
        for key in (
            "learning_rate",
            "max_gradient_norm",
            "value_loss_coefficient",
            "adam_epsilon",
        )
    ):
        raise ValueError("invalid_positive_ppo_optimizer_value")
    if not 0 < optimizer["clip_ratio"] < 1 or not 0 <= optimizer["gae_lambda"] <= 1:
        raise ValueError("invalid_ppo_clip_or_lambda")
    for key in ("update_epochs", "minibatch_size"):
        if type(optimizer[key]) is not int or optimizer[key] < 1:
            raise ValueError(f"invalid_ppo_{key}")
    betas = optimizer["adam_betas"]
    if (
        not isinstance(betas, list)
        or len(betas) != 2
        or any(
            type(b) not in (int, float) or not math.isfinite(b) or not 0 <= b < 1
            for b in betas
        )
    ):
        raise ValueError("invalid_adam_betas")
    if set(config["stops"]) != {"horizon_ms", "wall_seconds"}:
        raise ValueError("ppo_stop_fields")
    horizon, wall = config["stops"]["horizon_ms"], config["stops"]["wall_seconds"]
    if (
        type(horizon) is not int
        or horizon < 1
        or type(wall) not in (int, float)
        or not math.isfinite(wall)
        or wall <= 0
    ):
        raise ValueError("invalid_ppo_stops")
    return config


def save_ppo_checkpoint(path, model, encoder, *, iteration):
    with Path(path).open("xb") as stream:
        torch.save(
            {
                "schema": "asrs-ppo-checkpoint-v1",
                "iteration": iteration,
                "model_config": model.config,
                "observation_contract": encoder.contract,
                "model_state": {
                    name: tensor.detach().cpu()
                    for name, tensor in model.state_dict().items()
                },
            },
            stream,
        )


def load_ppo_checkpoint(path):
    data = torch.load(path, map_location="cpu", weights_only=True)
    encoder = RoleInventoryEncoder()
    with torch.random.fork_rng(devices=[]):
        model = IndependentActorCritic(encoder.contract)
    if (
        data["schema"] != "asrs-ppo-checkpoint-v1"
        or data["observation_contract"] != encoder.contract
        or data["model_config"] != model.config
    ):
        raise ValueError("ppo_checkpoint_contract_mismatch")
    model.load_state_dict(data["model_state"])
    if any(not torch.isfinite(tensor).all() for tensor in model.state_dict().values()):
        raise ValueError("ppo_checkpoint_nonfinite_weights")
    return model.eval().requires_grad_(False), encoder


def run_ppo_study(config, output):
    validate_ppo_config(config)
    directory = Path(output).resolve() / str(uuid.uuid4())
    count = config["iterations"] * config["episodes_per_rollout"]
    resolved = scenario_partition(
        "train",
        count,
        start=config["partition_start"],
        occupancy=config["occupancy"],
        demand=config["demand"],
        tasks=config["tasks"],
    )
    encoder = RoleInventoryEncoder()
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(config["training_seed"])
        model = IndependentActorCritic(encoder.contract)
    metadata = {
        "schema": SCHEMA,
        "config": config,
        "model": model.config,
        "observation_contract": encoder.contract,
        "source": source_metadata(),
        "inputs_digest": digest(resolved),
        "runtime": {
            **runtime_info(),
            "torch": str(torch.__version__),
            "device": "cpu",
            "threads": 1,
        },
        "objective": {
            "reward": "negative_elapsed_seconds_gamma1_v1",
            "gamma": 1,
            "terminal_value_seconds": 0,
            "normalization": "entire_rollout_population_std_epsilon_1e-8",
        },
        "scope": "exploratory_training_only_no_held_out_policy_ranking",
    }
    publish_json(directory / "config.json", metadata)
    publish_json(
        directory / "inputs.json",
        {"cases": resolved, "inputs_digest": digest(resolved)},
    )
    save_ppo_checkpoint(directory / "initial.pt", model, encoder, iteration=0)
    print("PPO study:", directory, flush=True)
    settings = config["optimizer"]
    actor_optimizer = torch.optim.Adam(
        model.actor.parameters(),
        lr=settings["learning_rate"],
        betas=tuple(settings["adam_betas"]),
        eps=settings["adam_epsilon"],
    )
    critic_optimizer = torch.optim.Adam(
        model.critic.parameters(),
        lr=settings["learning_rate"],
        betas=tuple(settings["adam_betas"]),
        eps=settings["adam_epsilon"],
    )
    policy_generator = torch.Generator().manual_seed(config["training_seed"])
    minibatch_generator = torch.Generator().manual_seed(config["training_seed"])
    previous_threads = torch.get_num_threads()
    started = time.perf_counter()
    rows = []
    iteration, episode_index, phase = 0, None, "setup"
    try:
        torch.set_num_threads(1)
        for iteration in range(1, config["iterations"] + 1):
            iteration_started = time.perf_counter()
            iteration_dir = directory / "iterations" / f"{iteration:04}"
            iteration_dir.mkdir(parents=True)
            collected = []
            phase = "collection"
            begin = (iteration - 1) * config["episodes_per_rollout"]
            for episode_index in range(begin, begin + config["episodes_per_rollout"]):
                case = resolved[episode_index]
                item = collect_episode(
                    model,
                    encoder,
                    case["scenario"],
                    case["workload"],
                    generator=policy_generator,
                    stops=config["stops"],
                    policy_id=f"ppo-{directory.name}-iteration-{iteration}",
                )
                episode_path = iteration_dir / "episodes" / f"{episode_index:04}.json"
                publish_json(episode_path, item["episode"])
                item["artifact"] = str(episode_path.relative_to(directory))
                collected.append(item)
            collection_seconds = time.perf_counter() - iteration_started
            phase = "preparation"
            batch = prepare_rollout(
                collected, encoder, gae_lambda=settings["gae_lambda"]
            )
            rollout_record = {
                "records": batch["records"],
                "episode_lengths": batch["episode_lengths"],
                "normalization": batch["normalization"],
                "episodes": [
                    {"artifact": item["artifact"], "accounting": item["accounting"]}
                    for item in collected
                ],
                "fixed": {
                    name: batch[name].tolist()
                    for name in (
                        "returns_seconds",
                        "td_errors_seconds",
                        "advantages_seconds",
                        "value_targets_seconds",
                        "normalized_advantages",
                    )
                },
            }
            publish_json(iteration_dir / "rollout.json", rollout_record)
            phase = "update"
            update_started = time.perf_counter()
            update = update_ppo(
                model,
                batch,
                actor_optimizer,
                critic_optimizer,
                config=settings,
                generator=minibatch_generator,
            )
            update_seconds = time.perf_counter() - update_started
            phase = "publication"
            publish_json(iteration_dir / "update.json", update)
            save_ppo_checkpoint(
                iteration_dir / "after.pt", model, encoder, iteration=iteration
            )
            costs = [item["accounting"]["completion_seconds"] for item in collected]
            steps = update["optimization_steps"]
            row = {
                "iteration": iteration,
                "completed_episodes": len(collected),
                "completed_tasks": len(collected) * config["tasks"],
                "decisions": len(batch["records"]),
                "mean_completion_seconds": sum(costs) / len(costs),
                "episode_completion_seconds": costs,
                "mean_blocker_relocations": sum(
                    item["episode"]["summary"]["blocker_relocations"]
                    for item in collected
                )
                / len(collected),
                "collection_wall_seconds": collection_seconds,
                "update_wall_seconds": update_seconds,
                "wall_seconds": time.perf_counter() - iteration_started,
                "before": update["before"]["metrics"],
                "after": update["after"]["metrics"],
                "mean_actor_gradient_norm": sum(
                    step["actor_gradient_norm_before_clip"] for step in steps
                )
                / len(steps),
                "mean_critic_gradient_norm": sum(
                    step["critic_gradient_norm_before_clip"] for step in steps
                )
                / len(steps),
                "rollout": str((iteration_dir / "rollout.json").relative_to(directory)),
                "update": str((iteration_dir / "update.json").relative_to(directory)),
            }
            rows.append(row)
            publish_json(iteration_dir / "summary.json", row)
            print(
                f"Iteration {iteration}/{config['iterations']}: {len(collected)} complete episodes, {row['decisions']} decisions, mean {row['mean_completion_seconds']:.1f}s; KL {row['after']['exact_kl']:.5f}; wall {row['wall_seconds']:.2f}s",
                flush=True,
            )
        report = {
            "schema": SCHEMA,
            "stage": config["stage"],
            "outcome": "completed",
            "iterations": rows,
            "planned_episodes": count,
            "completed_episodes": sum(row["completed_episodes"] for row in rows),
            "completed_tasks": sum(row["completed_tasks"] for row in rows),
            "decisions": sum(row["decisions"] for row in rows),
            "wall_seconds": time.perf_counter() - started,
            "final_checkpoint": f"iterations/{config['iterations']:04}/after.pt",
            "interpretation": "Training costs use changing workloads and policies. No convergence, held-out improvement, or superiority to heuristics is established.",
        }
        publish_json(directory / "report.json", report)
    except Exception as error:
        failure = {
            "outcome": "failed",
            "iteration": iteration,
            "episode_index": episode_index,
            "phase": phase,
            "error_type": type(error).__name__,
            "reason": str(error),
            "completed_iterations": len(rows),
        }
        if isinstance(error, EpisodeCollectionError):
            failure["episode_diagnostic"] = error.diagnostic
        publish_json(directory / "failure.json", failure)
        save_ppo_checkpoint(
            directory / "failure-model.pt", model, encoder, iteration=iteration
        )
        raise
    finally:
        torch.set_num_threads(previous_threads)
    return directory, report


def load_or_run_ppo(config, output, *, force=False):
    validate_ppo_config(config)
    if not force:
        candidates = sorted(
            Path(output).glob("*/config.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for path in candidates:
            metadata = json.loads(path.read_text())
            report_path = path.parent / "report.json"
            if (
                metadata.get("schema") != SCHEMA
                or metadata.get("config") != config
                or not report_path.is_file()
            ):
                continue
            report = json.loads(report_path.read_text())
            if (
                report["outcome"] != "completed"
                or len(report["iterations"]) != config["iterations"]
            ):
                raise ValueError("ppo_incomplete_report")
            if any(
                not (path.parent / row[field]).is_file()
                for row in report["iterations"]
                for field in ("rollout", "update")
            ):
                raise ValueError("ppo_missing_update_evidence")
            load_ppo_checkpoint(path.parent / report["final_checkpoint"])
            return path.parent, report
    return run_ppo_study(config, output)
