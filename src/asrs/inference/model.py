"""Three logit models over the same explicit Distance V0 input contract."""

import torch
from torch import nn
from torch.nn import functional as F

from asrs.strategies.contracts import ACTIONS


class DistanceLogitModel(nn.Module):
    """Shared input validation for the three distance-based models."""

    @property
    def input_contract(self):
        return {"distances": {"shape": [9], "dtype": "float32"}}

    def distances(self, features):
        if set(features) != set(self.input_contract):
            raise ValueError("model_input_fields")
        distances = features["distances"]
        if (
            distances.dtype != torch.float32
            or distances.ndim not in (1, 2)
            or distances.shape[-1] != 9
        ):
            raise ValueError("model_input_contract")
        return distances


class HandcraftedLinear(DistanceLogitModel):
    """z_i = -(9 * raw_distance_i + rank_i), with no trainable parameters.

    Distance V0 supplies raw_distance / 4. A one-unit raw-distance difference
    outweighs every possible rank difference (0..8), exactly expressing Nearest.
    """

    def __init__(self):
        super().__init__()
        self.config = {"id": "handcrafted_linear"}
        self.register_buffer("weight", -36 * torch.eye(9))
        self.register_buffer("bias", -torch.arange(9, dtype=torch.float32))

    def forward(self, features):
        return F.linear(self.distances(features), self.weight, self.bias)


class LinearModel(DistanceLogitModel):
    def __init__(self):
        super().__init__()
        self.config = {"id": "linear"}
        self.layer = nn.Linear(9, 9)

    def forward(self, features):
        return self.layer(self.distances(features))


class TinyMLP(DistanceLogitModel):
    def __init__(self, hidden_dim=32, activation="relu"):
        super().__init__()
        if type(hidden_dim) is not int or hidden_dim < 1:
            raise ValueError("invalid_hidden_dim")
        if activation != "relu":
            raise ValueError("unsupported_activation")
        self.config = {
            "id": "tiny_mlp",
            "hidden_dim": hidden_dim,
            "activation": activation,
        }
        self.layers = nn.Sequential(
            nn.Linear(9, hidden_dim), nn.ReLU(), nn.Linear(hidden_dim, 9)
        )

    def forward(self, features):
        return self.layers(self.distances(features))


def create_model(config, observation_contract):
    if config == {"id": "handcrafted_linear"}:
        if observation_contract["normalization"] != {
            "distance_divisor": 4
        } or observation_contract["action_ids"] != list(ACTIONS):
            raise ValueError("incompatible_handcrafted_contract")
        model = HandcraftedLinear()
    elif config == {"id": "linear"}:
        model = LinearModel()
    elif (
        set(config) == {"id", "hidden_dim", "activation"} and config["id"] == "tiny_mlp"
    ):
        model = TinyMLP(config["hidden_dim"], config["activation"])
    else:
        raise ValueError("unsupported_model_config")
    if observation_contract["inputs"] != model.input_contract:
        raise ValueError("incompatible_observation_model")
    return model
