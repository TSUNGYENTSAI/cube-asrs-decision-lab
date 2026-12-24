import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.ppo_model import IndependentActorCritic
from asrs.experiments.ppo_observation import CurrentInventoryEncoder
from asrs.inference.observation import encode_contexts
from asrs.simulation.domain import fixture
from asrs.training.environment import RelocationEnvironment
from asrs.training.ppo_diagnostics import (
    gradient_norm,
    hidden_activation_distributions,
    tensor_distribution,
)


def test_both_network_hidden_distributions_are_actual_and_preserve_model_state():
    context = (
        RelocationEnvironment("activation-inspection-check")
        .reset(fixture(), ["B00"])
        .context
    )
    encoder = CurrentInventoryEncoder()
    model = IndependentActorCritic(encoder.contract)
    features, _ = encode_contexts(encoder, [context, context])
    before = {name: value.clone() for name, value in model.state_dict().items()}
    result = hidden_activation_distributions(model, features)
    assert set(result) == {"actor", "critic"}
    for layers in result.values():
        assert len(layers) == 2
        for layer in layers:
            assert layer["count"] == 2 * 64
            assert sum(layer["histogram"]["counts"]) == layer["count"]
            assert 0 <= layer["saturation_fraction"] <= 1
            assert -1 <= layer["min"] <= layer["max"] <= 1
    for name, value in model.state_dict().items():
        assert torch.equal(value, before[name])
    assert all(parameter.grad is None for parameter in model.parameters())


def test_global_gradient_norm_can_be_recorded_before_and_after_separate_clipping():
    actor = torch.nn.Parameter(torch.zeros(2))
    critic = torch.nn.Parameter(torch.zeros(1))
    actor.grad = torch.tensor([3.0, 4.0])
    critic.grad = torch.tensor([12.0])
    assert gradient_norm([actor]) == 5
    assert gradient_norm([critic]) == 12
    torch.nn.utils.clip_grad_norm_([actor], 0.5)
    assert gradient_norm([actor]) == pytest.approx(0.5)
    assert gradient_norm([critic]) == 12
    critic.grad = None
    assert gradient_norm([critic]) == 0
    constant = tensor_distribution(torch.full((10,), 2.0))
    assert sum(constant["histogram"]["counts"]) == 10
    assert constant["std"] == 0
