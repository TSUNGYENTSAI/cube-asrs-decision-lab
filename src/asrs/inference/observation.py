"""Observable context to structured tensors; shared by training and inference."""

from dataclasses import dataclass

import torch

from asrs.strategies.contracts import ACTIONS, DecisionContext


@dataclass(frozen=True)
class EncodedObservation:
    features: dict[str, torch.Tensor]
    legal_mask: torch.Tensor


class DistanceEncoder:
    """Distance V0: fixed grid distances / 4, never recompute physical distance."""

    @property
    def config(self):
        return {"id": "distance_v0"}

    @property
    def contract(self):
        return {
            "id": "distance_v0",
            "inputs": {"distances": {"shape": [9], "dtype": "float32"}},
            "action_ids": list(ACTIONS),
            "normalization": {"distance_divisor": 4},
        }

    def __call__(self, context: DecisionContext) -> EncodedObservation:
        if tuple(context.action_ids) != ACTIONS:
            raise ValueError("observation_action_order")
        if set(context.stack_distances) != set(ACTIONS):
            raise ValueError("observation_distance_keys")
        distances = [context.stack_distances[stack] for stack in ACTIONS]
        if any(type(value) is not int or not 0 <= value <= 4 for value in distances):
            raise ValueError("observation_distance_range")
        return EncodedObservation(
            {"distances": torch.tensor(distances, dtype=torch.float32) / 4},
            torch.tensor(context.legal_mask, dtype=torch.bool),
        )


def create_encoder(config):
    if config != {"id": "distance_v0"}:
        raise ValueError("unsupported_observation_config")
    return DistanceEncoder()


def encode_contexts(encoder, contexts):
    """Batch each declared feature without flattening or implicit reshaping."""
    encoded = [encoder(context) for context in contexts]
    if not encoded:
        raise ValueError("empty_decision_batch")
    features = {
        name: torch.stack([item.features[name] for item in encoded])
        for name in encoder.contract["inputs"]
    }
    return features, torch.stack([item.legal_mask for item in encoded])
