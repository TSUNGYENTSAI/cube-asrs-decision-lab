"""Current-only slot encoders: role-based PPO baseline and identity one-hot reference.

This research encoder preserves named tensors for inspection. It does not choose
an actor-critic architecture, rewards, or a training algorithm.
"""

import torch
from torch.nn import functional as F

from asrs.inference.observation import EncodedObservation
from asrs.strategies.contracts import ACTIONS, DecisionContext

BIN_IDS = tuple(f"B{index:02}" for index in range(27))
BIN_CATEGORIES = ("EMPTY", *BIN_IDS)


class CurrentInventoryEncoder:
    @property
    def contract(self):
        return {
            "id": "current_inventory_one_hot_v1",
            "information": "current_only_k0",
            "action_ids": list(ACTIONS),
            "bin_categories": list(BIN_CATEGORIES),
            "inventory_order": "action_ids_then_bottom_to_top_then_category",
            "role_order": ["target", "blocker"],
            "stack_feature_order": ["distance", "height", "free"],
            "normalization": {"distance": 4, "height": 4, "free": 4},
            "remaining_tasks": "(task_count - task_index) / task_count; includes current task",
            "future": "three reserved positions; all values and validity flags zero for K0",
            "inputs": {
                "inventory": {"shape": [9, 4, 28], "dtype": "float32"},
                "current_roles": {"shape": [9, 4, 2], "dtype": "float32"},
                "source": {"shape": [9], "dtype": "float32"},
                "stacks": {"shape": [9, 3], "dtype": "float32"},
                "remaining_tasks": {"shape": [1], "dtype": "float32"},
                "future_requests": {"shape": [3, 28], "dtype": "float32"},
                "future_valid": {"shape": [3], "dtype": "float32"},
            },
        }

    def __call__(self, context: DecisionContext) -> EncodedObservation:
        if tuple(context.action_ids) != ACTIONS or context.source not in ACTIONS:
            raise ValueError("ppo_observation_action_order")
        if (
            type(context.task_index) is not int
            or type(context.task_count) is not int
            or not 0 <= context.task_index < context.task_count
        ):
            raise ValueError("ppo_observation_requires_task_progress")
        stacks = context.state["stacks"]
        if set(stacks) != set(ACTIONS) or any(
            len(stacks[stack]) > 4 for stack in ACTIONS
        ):
            raise ValueError("ppo_observation_fixed_grid")
        bins = [bin_id for stack in ACTIONS for bin_id in stacks[stack]]
        if sorted(bins) != list(BIN_IDS):
            raise ValueError("ppo_observation_requires_27_bins")
        if (
            context.target == context.blocker
            or context.target not in stacks[context.source]
            or stacks[context.source][-1] != context.blocker
        ):
            raise ValueError("ppo_observation_current_roles")
        if set(context.stack_distances) != set(ACTIONS):
            raise ValueError("ppo_observation_distance_keys")
        distances = [context.stack_distances[stack] for stack in ACTIONS]
        if any(type(value) is not int or not 0 <= value <= 4 for value in distances):
            raise ValueError("ppo_observation_distance_range")
        # At this single-robot decision boundary every bin is in the grid and no
        # transfer owns a capacity claim. Free slots are capacity minus height.
        if context.state["claims"]:
            raise ValueError("ppo_observation_requires_unreserved_stacks")
        heights = [len(stacks[stack]) for stack in ACTIONS]
        category_indices = torch.zeros((9, 4), dtype=torch.long)
        roles = torch.zeros((9, 4, 2), dtype=torch.float32)
        category_index = {bin_id: index for index, bin_id in enumerate(BIN_CATEGORIES)}
        for stack_index, stack in enumerate(ACTIONS):
            for slot, bin_id in enumerate(stacks[stack]):
                category_indices[stack_index, slot] = category_index[bin_id]
                roles[stack_index, slot, 0] = float(bin_id == context.target)
                roles[stack_index, slot, 1] = float(bin_id == context.blocker)
        features = {
            "inventory": F.one_hot(category_indices, num_classes=28).to(torch.float32),
            "current_roles": roles,
            "source": F.one_hot(
                torch.tensor(ACTIONS.index(context.source)), num_classes=9
            ).to(torch.float32),
            "stacks": torch.tensor(
                [
                    [distance / 4, height / 4, (4 - height) / 4]
                    for distance, height in zip(distances, heights)
                ],
                dtype=torch.float32,
            ),
            "remaining_tasks": torch.tensor(
                [(context.task_count - context.task_index) / context.task_count],
                dtype=torch.float32,
            ),
            "future_requests": torch.zeros((3, 28), dtype=torch.float32),
            "future_valid": torch.zeros(3, dtype=torch.float32),
        }
        return EncodedObservation(
            features, torch.tensor(context.legal_mask, dtype=torch.bool)
        )


class RoleInventoryEncoder:
    """256 current-only features invariant to consistent bin-ID renaming.

    Stack positions and bottom-to-top slot order are retained. Future-role
    channels are reserved and always zero; this encoder cannot receive lookahead.
    """

    @property
    def contract(self):
        return {
            "id": "role_inventory_v1",
            "information": "current_only_k0_homogeneous_bins_uniform_demand",
            "action_ids": list(ACTIONS),
            "slot_order": "action_ids_then_bottom_to_top",
            "role_order": ["target", "blocker"],
            "future_role_order": ["next_request_1", "next_request_2", "next_request_3"],
            "stack_feature_order": ["distance", "height", "free"],
            "normalization": {"distance": 4, "height": 4, "free": 4},
            "remaining_tasks": "(task_count - task_index) / task_count; includes current task",
            "future": "reserved role flags and validity are zero for K0",
            "inputs": {
                "occupancy": {"shape": [9, 4], "dtype": "float32"},
                "current_roles": {"shape": [9, 4, 2], "dtype": "float32"},
                "future_roles": {"shape": [9, 4, 3], "dtype": "float32"},
                "source": {"shape": [9], "dtype": "float32"},
                "stacks": {"shape": [9, 3], "dtype": "float32"},
                "remaining_tasks": {"shape": [1], "dtype": "float32"},
                "future_valid": {"shape": [3], "dtype": "float32"},
            },
        }

    def __call__(self, context: DecisionContext) -> EncodedObservation:
        if tuple(context.action_ids) != ACTIONS or context.source not in ACTIONS:
            raise ValueError("ppo_observation_action_order")
        if (
            type(context.task_index) is not int
            or type(context.task_count) is not int
            or not 0 <= context.task_index < context.task_count
        ):
            raise ValueError("ppo_observation_requires_task_progress")
        stacks = context.state["stacks"]
        if set(stacks) != set(ACTIONS) or any(len(stacks[s]) > 4 for s in ACTIONS):
            raise ValueError("ppo_observation_fixed_grid")
        bins = [bin_id for stack in ACTIONS for bin_id in stacks[stack]]
        if (
            len(bins) != 27
            or any(not isinstance(b, str) or not b for b in bins)
            or len(set(bins)) != 27
        ):
            raise ValueError("ppo_observation_requires_27_distinct_bins")
        if (
            context.target == context.blocker
            or context.target not in stacks[context.source]
            or stacks[context.source][-1] != context.blocker
        ):
            raise ValueError("ppo_observation_current_roles")
        if set(context.stack_distances) != set(ACTIONS):
            raise ValueError("ppo_observation_distance_keys")
        distances = [context.stack_distances[s] for s in ACTIONS]
        if any(type(value) is not int or not 0 <= value <= 4 for value in distances):
            raise ValueError("ppo_observation_distance_range")
        if context.state["claims"]:
            raise ValueError("ppo_observation_requires_unreserved_stacks")
        heights = [len(stacks[s]) for s in ACTIONS]
        if any(
            candidate.free != 4 - len(stacks[candidate.stack])
            for candidate in context.candidates
        ):
            raise ValueError("ppo_observation_fixed_capacity")
        occupancy = torch.zeros((9, 4), dtype=torch.float32)
        roles = torch.zeros((9, 4, 2), dtype=torch.float32)
        for index, stack in enumerate(ACTIONS):
            occupancy[index, : heights[index]] = 1
            for slot, bin_id in enumerate(stacks[stack]):
                roles[index, slot, 0] = float(bin_id == context.target)
                roles[index, slot, 1] = float(bin_id == context.blocker)
        features = {
            "occupancy": occupancy,
            "current_roles": roles,
            "future_roles": torch.zeros((9, 4, 3), dtype=torch.float32),
            "source": F.one_hot(
                torch.tensor(ACTIONS.index(context.source)), num_classes=9
            ).float(),
            "stacks": torch.tensor(
                [[d / 4, h / 4, (4 - h) / 4] for d, h in zip(distances, heights)],
                dtype=torch.float32,
            ),
            "remaining_tasks": torch.tensor(
                [(context.task_count - context.task_index) / context.task_count],
                dtype=torch.float32,
            ),
            "future_valid": torch.zeros(3, dtype=torch.float32),
        }
        return EncodedObservation(
            features, torch.tensor(context.legal_mask, dtype=torch.bool)
        )
