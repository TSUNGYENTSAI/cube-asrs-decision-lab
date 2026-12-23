"""Exact expected completion time of frozen networks, and the network capacity check."""

from pathlib import Path

import numpy as np
import torch

from asrs.experiments.dqn_model import (
    build_network,
    encode_decisions,
    legal_mask,
    load_checkpoint,
    rows_to_decisions,
    save_checkpoint,
    state_row,
)
from asrs.experiments.height_model import (
    HeightEpisode,
    HeightModel,
    OptimalPolicy,
    follow,
    legal_actions,
)
from asrs.experiments.ppo_training import load_ppo_checkpoint
from asrs.inference.actions import mask_logits
from asrs.scenarios.randomized import scenario_partition


def network_policy(network, *, probabilities=False, task_count=100):
    """Masked argmax, or masked softmax, for HeightModel's repeated decision stages.

    HeightModel passes the same heights array for every remaining-task count of a stage.
    Only one input changes, so the rest of the first layer is computed once per stage.
    """
    first, rest = network[0], network[1:]
    remaining_column = encode_decisions(
        rows_to_decisions([[3] * 9 + [0, 0, task_count]])
    ).shape[1] - 4  # remaining_tasks precedes the three future_valid flags
    stages = {}

    @torch.no_grad()
    def policy(decisions):
        key = id(decisions.heights)
        if key not in stages:
            without_progress = decisions._replace(
                remaining_tasks=np.zeros(len(decisions.source), dtype=int)
            )
            features = encode_decisions(without_progress, task_count=task_count)
            stages[key] = first(features), legal_mask(decisions)
        static, legal = stages[key]
        progress = float(decisions.remaining_tasks[0]) / task_count
        outputs = rest(static + progress * first.weight[:, remaining_column])
        masked = mask_logits(outputs, legal)
        if probabilities:
            return torch.softmax(masked, dim=1).numpy().astype(np.float64)
        return masked.argmax(dim=1).numpy()

    return policy


def exact_seconds(network, *, probabilities=False):
    torch.set_num_threads(1)
    policy = network_policy(network, probabilities=probabilities)
    return HeightModel().expected_seconds(follow(policy))


def exact_checkpoint_seconds(path):
    return exact_seconds(load_checkpoint(path)[0])


def exact_ppo_seconds(path, *, probabilities=False):
    actor = load_ppo_checkpoint(path)[0].actor
    return exact_seconds(actor, probabilities=probabilities)


def optimal_demonstrations(policy, cases, *, epsilon, seed):
    """States visited by an exploring optimal policy, labelled with optimal actions."""
    rng = np.random.default_rng(seed)
    rows, labels = [], []
    episodes = [HeightEpisode(case["scenario"], case["workload"]) for case in cases]
    while pending := [episode for episode in episodes if not episode.done]:
        batch = [state_row(episode.decision) for episode in pending]
        decisions = rows_to_decisions(batch)
        best = policy(decisions)
        rows.extend(batch)
        labels.extend(best.tolist())
        legal = legal_actions(decisions)
        for slot, episode in enumerate(pending):
            action = int(best[slot])
            if rng.random() < epsilon:
                action = int(rng.choice(np.flatnonzero(legal[slot])))
            episode.step(action)
    return np.array(rows), np.array(labels)


def capacity_check(seed, directory, *, episodes=1600, updates=96000):
    """Can the DQN network represent a near-optimal policy when given the answers?"""
    torch.set_num_threads(1)
    rows, labels = optimal_demonstrations(
        OptimalPolicy(HeightModel()),
        scenario_partition("train", episodes, start=1000),
        epsilon=0.2,
        seed=seed,
    )
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        network = build_network()
    optimizer = torch.optim.Adam(network.parameters(), lr=3e-4)
    rng = np.random.default_rng([seed, 1])
    for _ in range(updates):
        batch = rng.integers(len(rows), size=256)
        decisions = rows_to_decisions(rows[batch])
        loss = torch.nn.functional.cross_entropy(
            mask_logits(network(encode_decisions(decisions)), legal_mask(decisions)),
            torch.from_numpy(labels[batch]),
        )
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
    path = Path(directory) / f"supervised-optimal-seed-{seed}.pt"
    save_checkpoint(path, network, seed=seed, teacher="exact_optimal", updates=updates)
    return {
        "seed": seed,
        "checkpoint": path.name,
        "demonstrations": len(rows),
        "updates": updates,
        "exact_seconds": exact_seconds(network),
    }
