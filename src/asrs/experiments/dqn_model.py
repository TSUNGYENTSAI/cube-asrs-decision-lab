"""Q-network over the same 256 current-state features and layer widths as the PPO actor."""

from math import prod
from pathlib import Path

import numpy as np
import torch
from torch import nn

from asrs.experiments.height_model import Decisions, legal_actions
from asrs.experiments.ppo_observation import RoleInventoryEncoder
from asrs.inference.actions import select_actions
from asrs.simulation.motion import CAPACITY, DISTANCE, STACKS

CHECKPOINT_SCHEMA = "asrs-dqn-checkpoint-v1"
STATE_WIDTH = STACKS + 3
_CONTRACT = RoleInventoryEncoder().contract
_SHAPES = {name: tuple(spec["shape"]) for name, spec in _CONTRACT["inputs"].items()}
INPUT_DIM = sum(prod(shape) for shape in _SHAPES.values())


def state_row(decision):
    """One replay row: nine heights, source, target slot, remaining tasks."""
    heights, source, target_slot, remaining_tasks = decision
    return (*heights, source, target_slot, remaining_tasks)


def rows_to_decisions(rows):
    rows = np.asarray(rows, dtype=np.int64)
    return Decisions(rows[:, :STACKS], rows[:, -3], rows[:, -2], rows[:, -1])


def encode_decisions(decisions, *, task_count=100):
    """RoleInventoryEncoder features for a batch, flattened in its field order."""
    heights, source, target_slot, remaining = decisions
    batch = np.arange(len(heights))
    fields = {
        name: np.zeros((len(heights), *shape), dtype=np.float32)
        for name, shape in _SHAPES.items()
    }
    fields["occupancy"][:] = heights[:, :, None] > np.arange(CAPACITY)
    fields["current_roles"][batch, source, target_slot, 0] = 1
    fields["current_roles"][batch, source, heights[batch, source] - 1, 1] = 1
    fields["source"][batch, source] = 1
    fields["stacks"][:, :, 0] = DISTANCE[source] / 4
    fields["stacks"][:, :, 1] = heights / 4
    fields["stacks"][:, :, 2] = (CAPACITY - heights) / 4
    fields["remaining_tasks"][:, 0] = remaining / task_count
    flat = np.concatenate(
        [value.reshape(len(heights), -1) for value in fields.values()], axis=1
    )
    return torch.from_numpy(flat)


def legal_mask(decisions):
    return torch.from_numpy(legal_actions(decisions))


def flatten_observation(observation):
    return torch.cat([observation.features[name].reshape(-1) for name in _SHAPES])


def build_network():
    return nn.Sequential(
        nn.Linear(INPUT_DIM, 64),
        nn.ReLU(),
        nn.Linear(64, 64),
        nn.ReLU(),
        nn.Linear(64, STACKS),
    )


def greedy_policy(network, *, task_count=100, chunk=65536):
    """The network's masked argmax as a height_model policy."""

    @torch.no_grad()
    def policy(decisions):
        choices = []
        for start in range(0, len(decisions.source), chunk):
            part = Decisions(*(field[start : start + chunk] for field in decisions))
            values = network(encode_decisions(part, task_count=task_count))
            choices.append(select_actions(values, legal_mask(part)))
        return torch.cat(choices).numpy()

    return policy


class GreedyQStrategy:
    """Frozen network for the shared simulator, using its own encoder and context."""

    def __init__(self, network, label):
        self.id = label
        self.network = network
        self.encoder = RoleInventoryEncoder()

    @torch.no_grad()
    def __call__(self, context):
        observation = self.encoder(context)
        values = self.network(flatten_observation(observation))
        return context.action_ids[
            select_actions(values, observation.legal_mask).item()
        ]


def save_checkpoint(path, network, **metadata):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        torch.save(
            {
                "schema": CHECKPOINT_SCHEMA,
                "observation_contract": _CONTRACT,
                "metadata": metadata,
                "model_state": network.state_dict(),
            },
            stream,
        )


def load_checkpoint(path):
    data = torch.load(path, map_location="cpu", weights_only=True)
    if (
        data["schema"] != CHECKPOINT_SCHEMA
        or data["observation_contract"] != _CONTRACT
    ):
        raise ValueError("dqn_checkpoint_contract_mismatch")
    network = build_network()
    network.load_state_dict(data["model_state"])
    return network.eval().requires_grad_(False), data["metadata"]
