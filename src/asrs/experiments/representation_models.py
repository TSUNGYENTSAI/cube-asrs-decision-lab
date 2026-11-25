"""Models used only by the fixed-grid representation studies.

These are research variants, not registered production checkpoint formats.
"""

import torch
from torch import nn

from asrs.inference.observation import EncodedObservation

V1_DESIGN = {
    "relative_direction": "destination minus source",
    "action_order": "context.action_ids: S0 through S8, including illegal stacks",
    "flatten_order_and_shape": {
        "v1_grouped": "dx0..dx8,dy0..dy8; shape [18]",
        "v1_interleaved": "dx0,dy0,..,dx8,dy8; shape [18]",
    },
    "normalization": "divide both axes by 2 on the current 3x3 grid",
}


GROUPED_TO_INTERLEAVED = [index for stack in range(9) for index in (stack, stack + 9)]


class RelativePositionEncoder:
    def __init__(self, order):
        if order not in ("grouped", "interleaved"):
            raise ValueError("Unknown relative-position order")
        self.order = order

    @property
    def contract(self):
        return {
            "id": f"relative_xy_{self.order}",
            "inputs": {"relative_xy": {"shape": [18], "dtype": "float32"}},
            "action_ids": [f"S{index}" for index in range(9)],
            "normalization": {"coordinate_divisor": 2},
            "direction": "destination_minus_source",
            "order": self.order,
        }

    def __call__(self, context):
        if list(context.action_ids) != self.contract["action_ids"]:
            raise ValueError("Relative-position action order mismatch")
        source_x, source_y = context.stack_positions[context.source]
        relative_xy = (
            torch.tensor(
                [
                    [
                        context.stack_positions[stack][0] - source_x,
                        context.stack_positions[stack][1] - source_y,
                    ]
                    for stack in context.action_ids
                ],
                dtype=torch.float32,
            )
            / 2
        )
        if self.order == "grouped":
            vector = torch.cat((relative_xy[:, 0], relative_xy[:, 1]))
        else:
            vector = relative_xy.flatten()
        return EncodedObservation(
            features={"relative_xy": vector},
            legal_mask=torch.tensor(context.legal_mask, dtype=torch.bool),
        )


class RelativePositionMLP(nn.Module):
    def __init__(self, hidden_dim=32):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(18, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 9),
        )

    def forward(self, features):
        return self.layers(features["relative_xy"])


def align_interleaved_initialization(model):
    # 輸入排列變換需同時套用到第一層的權重欄：W_interleaved[:, j] = W_grouped[:, permutation[j]]。
    first_layer = next(
        layer for layer in model.modules() if isinstance(layer, nn.Linear)
    )
    if first_layer.in_features != 18:
        raise ValueError(
            "Initialization control requires the first Linear to have 18 inputs"
        )
    with torch.no_grad():
        first_layer.weight.copy_(first_layer.weight[:, GROUPED_TO_INTERLEAVED].clone())
