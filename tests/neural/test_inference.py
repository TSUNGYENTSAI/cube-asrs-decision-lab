import subprocess
import sys
from copy import deepcopy

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.demonstrations import split_decisions
from asrs.inference.actions import mask_logits, select_actions
from asrs.inference.checkpoint import load_checkpoint, save_checkpoint
from asrs.inference.model import TinyMLP, create_model
from asrs.inference.observation import DistanceEncoder, create_encoder
from asrs.strategies.neural import NeuralStrategy
from asrs.training.records import context_from_record


def test_encoder_reads_supplied_distances_and_normalizes_in_action_order(dataset):
    context = context_from_record(split_decisions(dataset, "train")[0]["context"])
    encoder = DistanceEncoder()
    observation = encoder(context)
    expected = [context.stack_distances[stack] / 4 for stack in context.action_ids]
    assert observation.features["distances"].tolist() == expected
    assert observation.legal_mask.tolist() == list(context.legal_mask)
    context.stack_positions.clear()  # Encoder does not recompute distances from geometry.
    assert encoder(context).features["distances"].tolist() == expected
    context.stack_distances[context.source] = 5
    with pytest.raises(ValueError, match="range"):
        encoder(context)


def test_mask_excludes_highest_illegal_logit_in_loss_and_action():
    scores = torch.tensor([[100.0, 2.0, 3.0] + [0.0] * 6], requires_grad=True)
    mask = torch.tensor([[False, True, True] + [False] * 6])
    assert select_actions(scores, mask).tolist() == [2]
    loss = torch.nn.functional.cross_entropy(
        mask_logits(scores, mask), torch.tensor([2])
    )
    loss.backward()
    assert scores.grad[0, 0] == 0
    assert scores.grad[0, 2] < 0
    with pytest.raises(ValueError, match="no_legal"):
        mask_logits(scores, torch.zeros_like(mask))
    with pytest.raises(ValueError, match="shape_or_dtype"):
        mask_logits(scores, mask.float())
    with pytest.raises(ValueError, match="nonfinite"):
        mask_logits(scores.detach() * float("nan"), mask)


def test_model_contract_rejects_implicit_token_flattening(config):
    encoder = DistanceEncoder()
    contract = deepcopy(encoder.contract)
    contract["inputs"] = {"tokens": {"shape": [9, 1], "dtype": "float32"}}
    with pytest.raises(ValueError, match="incompatible"):
        create_model(config["model"], contract)
    with pytest.raises(ValueError, match="model_input_contract"):
        TinyMLP()({"distances": torch.zeros(2, 9, 1)})
    with pytest.raises(ValueError, match="unsupported_observation"):
        create_encoder({"id": "history"})


def test_checkpoint_roundtrip_contract_validation_and_immutable_publication(
    dataset, tmp_path
):
    model, encoder = TinyMLP(), DistanceEncoder()
    path = tmp_path / "model.pt"
    save_checkpoint(path, model, encoder, "test-neural")
    loaded, loaded_encoder, identity = load_checkpoint(path)
    assert identity == "test-neural" and not loaded.training
    assert all(not parameter.requires_grad for parameter in loaded.parameters())
    context = context_from_record(split_decisions(dataset, "test")[0]["context"])
    encoded = encoder(context)
    assert torch.equal(
        model(encoded.features), loaded(loaded_encoder(context).features)
    )
    destination = NeuralStrategy(path)(context)
    assert destination in context.legal_candidates
    with pytest.raises(FileExistsError):
        save_checkpoint(path, model, encoder, "test-neural")
    payload = torch.load(path, weights_only=True)
    payload["observation_contract"]["action_ids"].reverse()
    torch.save(payload, tmp_path / "wrong-order.pt")
    with pytest.raises(ValueError, match="observation_contract"):
        load_checkpoint(tmp_path / "wrong-order.pt")
    payload["observation_contract"] = encoder.contract
    payload["observation_contract"]["normalization"]["distance_divisor"] = 8
    torch.save(payload, tmp_path / "wrong-scale.pt")
    with pytest.raises(ValueError, match="observation_contract"):
        load_checkpoint(tmp_path / "wrong-scale.pt")


def test_frozen_adapter_does_not_import_training():
    subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from asrs.strategies.neural import NeuralStrategy; "
                "assert not any(name.startswith('asrs.training') for name in sys.modules)"
            ),
        ],
        check=True,
    )
