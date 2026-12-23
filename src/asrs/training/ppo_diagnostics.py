"""Network/update diagnostics with no experiment orchestration or optimizer policy."""

import torch
from torch import nn


@torch.no_grad()
def tensor_distribution(values, *, bins=20):
    """Describe a tensor without treating its elements as independent replicates."""
    flat = values.detach().reshape(-1)
    if not flat.numel() or not torch.isfinite(flat).all():
        raise ValueError("diagnostic_requires_finite_nonempty_tensor")
    low, high = flat.min().item(), flat.max().item()
    if low == high:
        low, high = low - 0.5, high + 0.5
    counts = torch.histc(flat.float(), bins=bins, min=low, max=high)
    return {
        "count": flat.numel(),
        "min": flat.min().item(),
        "max": flat.max().item(),
        "mean": flat.mean().item(),
        "std": flat.std(correction=0).item(),
        "histogram": {
            "edges": torch.linspace(low, high, bins + 1, dtype=torch.float64).tolist(),
            "counts": counts.to(torch.int64).tolist(),
        },
    }


@torch.no_grad()
def hidden_activation_distributions(model, features):
    """Observe actual Tanh outputs in both independent networks, without hooks."""
    flat = model.flatten_features(features)
    networks = {}
    for name, network in (("actor", model.actor), ("critic", model.critic)):
        hidden = flat
        layers = []
        for module in network:
            hidden = module(hidden)
            if isinstance(module, nn.Tanh):
                layers.append(
                    {
                        **tensor_distribution(hidden),
                        "saturation_definition": "abs_activation_gt_0_95",
                        "saturation_fraction": (hidden.abs() > 0.95)
                        .float()
                        .mean()
                        .item(),
                    }
                )
        networks[name] = layers
    return networks


@torch.no_grad()
def gradient_norm(parameters):
    """Global L2 norm of currently present gradients; no clipping or mutation."""
    grads = [
        parameter.grad.detach()
        for parameter in parameters
        if parameter.grad is not None
    ]
    if not grads:
        return 0.0
    norms = torch.stack([torch.linalg.vector_norm(grad) for grad in grads])
    value = torch.linalg.vector_norm(norms)
    if not torch.isfinite(value):
        raise ValueError("nonfinite_gradient_norm")
    return value.item()
