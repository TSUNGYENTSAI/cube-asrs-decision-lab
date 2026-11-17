"""Frozen inference artifacts, independent of trainers and datasets."""

import os
import tempfile
from pathlib import Path

import torch

from asrs.inference.model import create_model
from asrs.inference.observation import create_encoder

SCHEMA = "asrs-neural-checkpoint-v1"


def save_checkpoint(path, model, encoder, policy_id):
    if encoder.contract["inputs"] != model.input_contract:
        raise ValueError("incompatible_observation_model")
    if not isinstance(policy_id, str) or not policy_id:
        raise ValueError("invalid_policy_id")
    payload = {
        "schema": SCHEMA,
        "policy_id": policy_id,
        "model_config": model.config,
        "encoder_config": encoder.config,
        "observation_contract": encoder.contract,
        "state_dict": {
            key: value.detach().cpu() for key, value in model.state_dict().items()
        },
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".checkpoint-")
    os.close(fd)
    try:
        with open(temporary, "wb") as stream:
            torch.save(payload, stream)
        # Checkpoints are immutable; never replace another run.
        os.link(temporary, path)
    finally:
        os.unlink(temporary)
    return path


def load_checkpoint(path):
    payload = torch.load(path, map_location="cpu", weights_only=True)
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        raise ValueError("checkpoint_schema")
    encoder = create_encoder(payload["encoder_config"])
    if payload["observation_contract"] != encoder.contract:
        raise ValueError("checkpoint_observation_contract")
    if not isinstance(payload["policy_id"], str) or not payload["policy_id"]:
        raise ValueError("invalid_policy_id")
    with torch.random.fork_rng(devices=[]):
        model = create_model(payload["model_config"], encoder.contract)
    weights = payload["state_dict"]
    expected = model.state_dict()
    if set(weights) != set(expected) or any(
        not isinstance(weights[key], torch.Tensor)
        or weights[key].shape != value.shape
        or weights[key].dtype != value.dtype
        for key, value in expected.items()
    ):
        raise ValueError("checkpoint_weight_contract")
    model.load_state_dict(weights, strict=True)
    if any(not torch.isfinite(value).all() for value in model.state_dict().values()):
        raise ValueError("checkpoint_nonfinite_weights")
    model.eval()
    model.requires_grad_(False)
    return model, encoder, payload["policy_id"]
