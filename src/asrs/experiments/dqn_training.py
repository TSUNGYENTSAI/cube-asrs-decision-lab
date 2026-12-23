"""DQN study: one network per (objective, seed), with every run and checkpoint kept."""

import json
import time
import uuid
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

from asrs.experiments.dqn_model import (
    STATE_WIDTH,
    build_network,
    encode_decisions,
    greedy_policy,
    legal_mask,
    rows_to_decisions,
    save_checkpoint,
    state_row,
)
from asrs.experiments.height_model import HeightEpisode
from asrs.experiments.neural import source_metadata
from asrs.scenarios.randomized import scenario_partition
from asrs.simulation.domain import digest
from asrs.simulation.persistent import runtime_info
from asrs.storage import publish_json
from asrs.strategies.contracts import ACTIONS
from asrs.training.dqn import (
    ReplayBuffer,
    bellman_targets,
    exploration_rate,
    synchronize_target,
    update_dqn,
)
from asrs.training.environment import RelocationEnvironment

SCHEMA = "asrs-dqn-study-v1"
CONFIG_FIELDS = {
    "schema",
    "episodes",
    "tasks",
    "partition_start",
    "occupancy",
    "demand",
    "seeds",
    "objectives",
    "episode_source",
    "optimizer",
    "exploration",
    "validation",
}


OBJECTIVE_FIELDS = {
    "id",
    "discount",
    "discount_per",
    "task_baseline_seconds",
    "value_scale_seconds",
}


def validate_dqn_config(config):
    if set(config) != CONFIG_FIELDS or config["schema"] != SCHEMA:
        raise ValueError("dqn_config_fields")
    if config["occupancy"] != "Reference" or config["demand"] != "uniform":
        raise ValueError("dqn_requires_27_homogeneous_bins_uniform_demand")
    if config["episode_source"] not in EPISODE_SOURCES:
        raise ValueError("dqn_unknown_episode_source")
    names = [objective["id"] for objective in config["objectives"]]
    if not config["seeds"] or not names or len(set(names)) != len(names):
        raise ValueError("dqn_requires_seeds_and_unique_objectives")
    for objective in config["objectives"]:
        if set(objective) != OBJECTIVE_FIELDS:
            raise ValueError("dqn_objective_fields")
        if (
            objective["discount_per"] not in ("decision", "task")
            or not 0 <= objective["discount"] <= 1
            or objective["value_scale_seconds"] <= 0
        ):
            raise ValueError("dqn_invalid_objective")
        if objective["task_baseline_seconds"] and objective["discount_per"] != "task":
            raise ValueError("dqn_task_baseline_requires_task_discount")
    return config


class SimulatorEpisode:
    """The shared training environment behind the same interface as HeightEpisode."""

    def __init__(self, scenario, workload):
        self._environment = RelocationEnvironment("dqn-training")
        self._transition = self._environment.reset(scenario, workload)
        self.seconds = self._transition.elapsed_ms / 1000

    @property
    def done(self):
        if self._transition.context is None:
            if self._transition.outcome != "completed":
                raise RuntimeError(f"dqn_episode_{self._transition.outcome}")
            return True
        return False

    @property
    def decision(self):
        if self.done:
            return None
        context = self._transition.context
        stacks = context.state["stacks"]
        return (
            tuple(len(stacks[stack]) for stack in ACTIONS),
            ACTIONS.index(context.source),
            stacks[context.source].index(context.target),
            context.task_count - context.task_index,
        )

    def step(self, action):
        self._transition = self._environment.step(ACTIONS[action])
        if self._transition.outcome == "illegal_action":
            raise ValueError("illegal_action")
        elapsed = self._transition.elapsed_ms / 1000
        self.seconds += elapsed
        return elapsed


EPISODE_SOURCES = {"simulator": SimulatorEpisode, "reduced": HeightEpisode}


def transition_terms(objective, elapsed_seconds, tasks_finished):
    """Reward and next-state discount for one relocation interval.

    The task baseline is a difference of potentials c * (1 - g**r) / (1 - g) over the
    remaining tasks r. It shifts every policy equally, so it cannot change the best one.
    """
    discount = objective["discount"]
    if objective["discount_per"] == "decision":
        return -elapsed_seconds, discount
    finished = sum(discount**task for task in range(tasks_finished))
    bonus = objective["task_baseline_seconds"] * finished
    return bonus - elapsed_seconds, discount**tasks_finished


def completion_times(policy, cases, episode_type=HeightEpisode):
    """Greedy closed-loop completion seconds, one value per matched case."""
    episodes = [episode_type(case["scenario"], case["workload"]) for case in cases]
    while pending := [episode for episode in episodes if not episode.done]:
        decisions = rows_to_decisions([state_row(e.decision) for e in pending])
        for episode, action in zip(pending, policy(decisions)):
            episode.step(int(action))
    return [episode.seconds for episode in episodes]


def train_run(config, objective, seed, directory):
    """Train one network. Validation only measures; it never changes training."""
    torch.set_num_threads(1)
    started = time.perf_counter()
    directory = Path(directory)
    optimizer_settings = config["optimizer"]
    controls = {
        "occupancy": config["occupancy"],
        "demand": config["demand"],
        "tasks": config["tasks"],
    }
    waiting = iter(
        scenario_partition(
            "train", config["episodes"], start=config["partition_start"], **controls
        )
    )
    validation = scenario_partition(
        "validation",
        config["validation"]["episodes"],
        start=config["validation"]["partition_start"],
        **controls,
    )
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        online = build_network()
        target = build_network()
    target.load_state_dict(online.state_dict())
    optimizer = torch.optim.Adam(
        online.parameters(), lr=optimizer_settings["learning_rate"]
    )
    replay = ReplayBuffer(optimizer_settings["replay_capacity"], STATE_WIDTH)
    exploration_rng, replay_rng = (
        np.random.default_rng([seed, stream]) for stream in range(2)
    )
    scale = objective["value_scale_seconds"]
    planned = config["episodes"] * config["exploration"]["expected_decisions"]
    decay = config["exploration"]["decay_fraction"] * planned
    evaluate_every = planned / config["validation"]["evaluations"]
    episode_type = EPISODE_SOURCES[config["episode_source"]]
    policy = greedy_policy(online, task_count=config["tasks"])

    curve, losses = [], []
    decisions_taken, updates, updates_due = 0, 0, 0.0
    training_seconds = []

    def measure():
        costs = completion_times(policy, validation)
        checkpoint = f"checkpoints/{len(curve):03}.pt"
        save_checkpoint(
            directory / checkpoint,
            online,
            objective=objective,
            seed=seed,
            decisions=decisions_taken,
        )
        curve.append(
            {
                "decisions": decisions_taken,
                "updates": updates,
                "checkpoint": checkpoint,
                "validation_mean_seconds": float(np.mean(costs)),
                "validation_seconds": costs,
                "mean_loss": float(np.mean(losses)) if losses else None,
            }
        )
        losses.clear()

    def next_episode():
        """Skip episodes that never need a relocation; they hold no decision."""
        for case in waiting:
            episode = episode_type(case["scenario"], case["workload"])
            if not episode.done:
                return episode
            training_seconds.append(episode.seconds)
        return None

    def learn():
        states, actions, rewards, discounts, next_states = replay.sample(
            optimizer_settings["batch_size"], replay_rng
        )
        following = rows_to_decisions(next_states)
        targets = bellman_targets(
            online,
            target,
            torch.from_numpy(rewards),
            torch.from_numpy(discounts),
            encode_decisions(following, task_count=config["tasks"]),
            legal_mask(following),
            scale=scale,
        )
        losses.append(
            update_dqn(
                online,
                optimizer,
                encode_decisions(
                    rows_to_decisions(states), task_count=config["tasks"]
                ),
                torch.from_numpy(actions),
                targets,
                max_gradient_norm=optimizer_settings["max_gradient_norm"],
            )
        )
        synchronize_target(online, target, rate=optimizer_settings["target_rate"])

    measure()
    running = [
        episode
        for _ in range(config["exploration"]["parallel_episodes"])
        if (episode := next_episode()) is not None
    ]
    while running:
        rows = [state_row(episode.decision) for episode in running]
        decisions = rows_to_decisions(rows)
        legal = legal_mask(decisions).numpy()
        greedy = policy(decisions)
        epsilon = exploration_rate(
            decisions_taken,
            start=config["exploration"]["start"],
            end=config["exploration"]["end"],
            decay_decisions=decay,
        )
        for slot, episode in enumerate(running):
            action = int(greedy[slot])
            if exploration_rng.random() < epsilon:
                action = int(exploration_rng.choice(np.flatnonzero(legal[slot])))
            elapsed = episode.step(action)
            following = episode.decision
            remaining_after = 0 if following is None else following[-1]
            reward, discount = transition_terms(
                objective, elapsed, rows[slot][-1] - remaining_after
            )
            replay.add(
                rows[slot],
                action,
                reward,
                discount,
                None if following is None else state_row(following),
            )
            if following is None:
                training_seconds.append(episode.seconds)
                running[slot] = next_episode()
        decisions_taken += len(running)
        updates_due += len(running) * optimizer_settings["updates_per_decision"]
        running = [episode for episode in running if episode is not None]
        if len(replay) >= optimizer_settings["warmup_decisions"]:
            while updates_due >= 1:
                learn()
                updates += 1
                updates_due -= 1
        else:
            updates_due = 0.0
        if decisions_taken >= len(curve) * evaluate_every:
            measure()
    measure()

    if len(training_seconds) != config["episodes"]:
        raise RuntimeError("dqn_incomplete_training_episodes")
    best = min(curve, key=lambda row: row["validation_mean_seconds"])
    report = {
        "outcome": "completed",
        "objective": objective,
        "seed": seed,
        "episodes": len(training_seconds),
        "decisions": decisions_taken,
        "updates": updates,
        "wall_seconds": time.perf_counter() - started,
        "training_completion_seconds": training_seconds,
        "curve": curve,
        "selected_checkpoint": best["checkpoint"],
        "selected_validation_mean_seconds": best["validation_mean_seconds"],
        "final_checkpoint": curve[-1]["checkpoint"],
    }
    publish_json(directory / "report.json", report)
    return report


def run_name(objective, seed):
    return f"{objective['id']}-seed-{seed}"


def run_dqn_study(config, output, *, workers=1):
    """Run every (objective, seed) pair; one failure stops the study and stays visible."""
    validate_dqn_config(config)
    directory = Path(output).resolve() / str(uuid.uuid4())
    publish_json(
        directory / "config.json",
        {
            "schema": SCHEMA,
            "config": config,
            "source": {**source_metadata(), "files": source_file_digests()},
            "runtime": {
                **runtime_info(),
                "torch": str(torch.__version__),
                "numpy": np.__version__,
                "device": "cpu",
                "threads_per_run": 1,
            },
        },
    )
    print("DQN study:", directory, flush=True)
    pairs = [
        (objective, seed)
        for objective in config["objectives"]
        for seed in config["seeds"]
    ]
    started = time.perf_counter()
    reports = []
    with ProcessPoolExecutor(workers) as executor:
        futures = [
            executor.submit(
                train_run,
                config,
                objective,
                seed,
                directory / "runs" / run_name(objective, seed),
            )
            for objective, seed in pairs
        ]
        for (objective, seed), future in zip(pairs, futures):
            report = future.result()
            reports.append(report)
            print(
                f"{run_name(objective, seed)}: validation "
                f"{report['curve'][0]['validation_mean_seconds']:.1f} -> selected "
                f"{report['selected_validation_mean_seconds']:.1f}, final "
                f"{report['curve'][-1]['validation_mean_seconds']:.1f}s; "
                f"{report['decisions']} decisions, wall {report['wall_seconds']:.0f}s",
                flush=True,
            )
    summary = {
        "schema": SCHEMA,
        "outcome": "completed",
        "wall_seconds": time.perf_counter() - started,
        "runs": [
            {
                "run": f"runs/{run_name(report['objective'], report['seed'])}",
                "objective": report["objective"]["id"],
                **{
                    key: report[key]
                    for key in (
                        "seed",
                        "decisions",
                        "updates",
                        "wall_seconds",
                        "selected_checkpoint",
                        "selected_validation_mean_seconds",
                        "final_checkpoint",
                    )
                },
            }
            for report in reports
        ],
    }
    publish_json(directory / "report.json", summary)
    return directory, summary


def source_file_digests():
    """Uncommitted research code cannot be recovered from a revision alone."""
    root = Path(__file__).resolve().parents[1]
    names = (
        "experiments/dqn_model.py",
        "experiments/dqn_training.py",
        "experiments/height_model.py",
        "experiments/ppo_observation.py",
        "training/dqn.py",
    )
    return {name: digest((root / name).read_text()) for name in names}


def load_or_run_dqn(config, output, *, workers=1, force=False):
    """Reuse the newest complete study with the same settings, unless forced."""
    validate_dqn_config(config)
    if not force:
        for path in sorted(
            Path(output).glob("*/report.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        ):
            metadata = json.loads((path.parent / "config.json").read_text())
            if metadata["config"] == config:
                return path.parent, json.loads(path.read_text())
    return run_dqn_study(config, output, workers=workers)
