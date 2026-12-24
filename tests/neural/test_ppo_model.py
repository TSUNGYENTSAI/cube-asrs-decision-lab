from copy import deepcopy

import pytest

torch = pytest.importorskip("torch")

from asrs.experiments.ppo_model import IndependentActorCritic
from asrs.experiments.ppo_observation import CurrentInventoryEncoder
from asrs.inference.actions import mask_logits
from asrs.inference.observation import encode_contexts
from asrs.simulation.domain import fixture
from asrs.training.environment import RelocationEnvironment


def model_and_sample():
    context = (
        RelocationEnvironment("actor-critic-check").reset(fixture(), ["B00"]).context
    )
    encoder = CurrentInventoryEncoder()
    model = IndependentActorCritic(encoder.contract)
    return model, encoder, context


def test_single_and_batch_outputs_masks_and_value_units():
    model, encoder, context = model_and_sample()
    observation = encoder(context)
    logits, scaled_value = model(observation.features)
    assert logits.shape == (9,) and scaled_value.shape == ()
    assert model.input_dim == 1204
    assert model.value_scale_seconds == 1000
    assert {id(p) for p in model.actor.parameters()}.isdisjoint(
        id(p) for p in model.critic.parameters()
    )
    distribution = torch.distributions.Categorical(
        logits=mask_logits(logits, observation.legal_mask)
    )
    assert distribution.probs[~observation.legal_mask].count_nonzero() == 0
    assert distribution.probs.sum().item() == pytest.approx(1)
    features, masks = encode_contexts(encoder, [context, context])
    batch_logits, batch_values = model(features)
    assert batch_logits.shape == masks.shape == (2, 9)
    assert batch_values.shape == (2,)
    torch.testing.assert_close(batch_logits[0], logits)
    torch.testing.assert_close(batch_values[0], scaled_value)
    # A scaled output of -2.5 is a prediction of -2500 seconds.
    with torch.no_grad():
        for parameter in model.critic.parameters():
            parameter.zero_()
        model.critic[-1].bias.fill_(-2.5)
    assert model(observation.features)[1].item() * model.value_scale_seconds == -2500


def test_actor_and_critic_gradients_and_updates_do_not_share_parameters():
    model, encoder, context = model_and_sample()
    observation = encoder(context)
    critic_before = deepcopy(model.critic.state_dict())
    optimizer = torch.optim.Adam(model.actor.parameters(), lr=0.001)
    logits, _ = model(observation.features)
    distribution = torch.distributions.Categorical(
        logits=mask_logits(logits, observation.legal_mask)
    )
    loss = -distribution.log_prob(
        torch.tensor(context.action_ids.index(context.legal_candidates[0]))
    )
    loss.backward()
    assert any(parameter.grad is not None for parameter in model.actor.parameters())
    assert all(parameter.grad is None for parameter in model.critic.parameters())
    optimizer.step()
    for name, value in model.critic.state_dict().items():
        assert torch.equal(value, critic_before[name])
    model.zero_grad(set_to_none=True)
    _, value = model(observation.features)
    (value - (-2.5)).square().backward()
    assert all(parameter.grad is None for parameter in model.actor.parameters())
    assert any(parameter.grad is not None for parameter in model.critic.parameters())


def test_feature_order_is_explicit_and_checkpoint_weights_roundtrip(tmp_path):
    model, encoder, context = model_and_sample()
    features = encoder(context).features
    reordered = dict(reversed(list(features.items())))
    assert torch.equal(
        model.flatten_features(features), model.flatten_features(reordered)
    )
    path = tmp_path / "weights.pt"
    torch.save(model.state_dict(), path)
    loaded = IndependentActorCritic(encoder.contract)
    loaded.load_state_dict(torch.load(path, weights_only=True))
    for old, new in zip(model(features), loaded(features)):
        assert torch.equal(old, new)
    features["remaining_tasks"] = torch.tensor([float("nan")])
    with pytest.raises(ValueError, match="finiteness"):
        model(features)
