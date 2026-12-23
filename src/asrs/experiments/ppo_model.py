"""Independent actor and critic for the current-state relocation study."""

from copy import deepcopy
from math import prod

import torch
from torch import nn


class IndependentActorCritic(nn.Module):
    """Forward returns unmasked actor logits and critic value in 1,000-second units.

    Feature concatenation is deterministic and has no trainable parameters.
    Actor and critic each own all of their hidden/output layers.
    """

    value_scale_seconds = 1000.0

    def __init__(self, observation_contract):
        super().__init__()
        self.observation_contract = deepcopy(observation_contract)
        self.input_contract = deepcopy(observation_contract["inputs"])
        self.feature_order = tuple(self.input_contract)
        self.input_dim = sum(
            prod(spec["shape"]) for spec in self.input_contract.values()
        )
        self.config = {
            "id": "independent_actor_critic_v1",
            "feature_order": list(self.feature_order),
            "input_dim": self.input_dim,
            "hidden_dims": [64, 64],
            "activation": "tanh",
            "initialization": "torch_linear_default",
            "value_scale_seconds": self.value_scale_seconds,
            "actor_outputs": 9,
            "critic_outputs": 1,
        }
        self.actor = nn.Sequential(
            nn.Linear(self.input_dim, 64),
            nn.Tanh(),
            nn.Linear(64, 64),
            nn.Tanh(),
            nn.Linear(64, 9),
        )
        self.critic = nn.Sequential(
            nn.Linear(self.input_dim, 64),
            nn.Tanh(),
            nn.Linear(64, 64),
            nn.Tanh(),
            nn.Linear(64, 1),
        )

    def flatten_features(self, features):
        if set(features) != set(self.input_contract):
            raise ValueError("ppo_model_input_fields")
        flattened = []
        batch_shape = None
        for name in self.feature_order:
            value = features[name]
            shape = tuple(self.input_contract[name]["shape"])
            if value.dtype != torch.float32 or not torch.isfinite(value).all():
                raise ValueError("ppo_model_input_dtype_or_finiteness")
            if value.shape == shape:
                current_batch_shape = ()
            elif value.ndim == len(shape) + 1 and tuple(value.shape[1:]) == shape:
                current_batch_shape = (value.shape[0],)
            else:
                raise ValueError("ppo_model_input_shape")
            if batch_shape is not None and current_batch_shape != batch_shape:
                raise ValueError("ppo_model_mixed_batch_shapes")
            batch_shape = current_batch_shape
            flattened.append(value.reshape(*batch_shape, -1))
        return torch.cat(flattened, dim=-1)

    def forward(self, features):
        flat = self.flatten_features(features)
        return self.actor(flat), self.critic(flat).squeeze(-1)
