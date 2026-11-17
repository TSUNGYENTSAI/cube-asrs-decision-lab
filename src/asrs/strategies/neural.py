"""Frozen checkpoint strategy; no training-loop or future-workload dependency."""

import torch

from asrs.inference.actions import select_actions
from asrs.inference.checkpoint import load_checkpoint


class NeuralStrategy:
    def __init__(self, checkpoint):
        self.model, self.encoder, self.id = load_checkpoint(checkpoint)

    @torch.inference_mode()
    def __call__(self, context):
        observation = self.encoder(context)
        logits = self.model(observation.features)
        index = select_actions(logits, observation.legal_mask).item()
        return context.action_ids[index]
