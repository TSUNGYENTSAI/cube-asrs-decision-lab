"""One output-mask rule for loss computation and frozen action selection."""

import torch


def mask_logits(logits, legal_mask):
    if legal_mask.dtype != torch.bool or logits.shape != legal_mask.shape:
        raise ValueError("action_mask_shape_or_dtype")
    if logits.ndim not in (1, 2) or logits.shape[-1] != 9:
        raise ValueError("action_logits_shape")
    if not torch.isfinite(logits).all():
        raise ValueError("nonfinite_logits")
    if not legal_mask.any(dim=-1).all():
        raise ValueError("no_legal_action")
    return logits.masked_fill(~legal_mask, float("-inf"))


def select_actions(logits, legal_mask):
    return mask_logits(logits, legal_mask).argmax(dim=-1)
