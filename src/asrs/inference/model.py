"""The first model; input compatibility is explicit, not an implicit flatten."""

import torch
from torch import nn


class TinyMLP(nn.Module):
    @property
    def input_contract(self):
        return {"distances": {"shape": [9], "dtype": "float32"}}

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
        if set(features) != set(self.input_contract):
            raise ValueError("model_input_fields")
        distances = features["distances"]
        if (
            distances.dtype != torch.float32
            or distances.ndim not in (1, 2)
            or distances.shape[-1] != 9
        ):
            raise ValueError("model_input_contract")
        return self.layers(distances)


def create_model(config, observation_contract):
    if set(config) != {"id", "hidden_dim", "activation"} or config["id"] != "tiny_mlp":
        raise ValueError("unsupported_model_config")
    model = TinyMLP(config["hidden_dim"], config["activation"])
    if observation_contract["inputs"] != model.input_contract:
        raise ValueError("incompatible_observation_model")
    return model
