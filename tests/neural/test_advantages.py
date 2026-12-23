import pytest

torch = pytest.importorskip("torch")

from asrs.training.advantages import episode_advantages


def test_hand_calculated_td_gae_and_value_targets():
    terms = episode_advantages(
        torch.tensor([-1.0, -2.0]), torch.tensor([-4.0, -1.0]), gae_lambda=0.5
    )
    assert terms["returns_seconds"].tolist() == [-3, -2]
    assert terms["td_errors_seconds"].tolist() == [2, -1]
    assert terms["advantages_seconds"].tolist() == [1.5, -1]
    assert terms["value_targets_seconds"].tolist() == [-2.5, -2]


def test_lambda_one_matches_monte_carlo_and_does_not_backpropagate():
    rewards = torch.tensor([-3.0, -5.0, -2.0])
    values = torch.tensor([-9.0, -6.0, -3.0], requires_grad=True)
    terms = episode_advantages(rewards, values, gae_lambda=1)
    torch.testing.assert_close(
        terms["value_targets_seconds"], torch.tensor([-10.0, -7.0, -2.0])
    )
    torch.testing.assert_close(
        terms["advantages_seconds"], terms["returns_seconds"] - values.detach()
    )
    assert all(not term.requires_grad for term in terms.values())
    zero = episode_advantages(rewards, values, gae_lambda=0)
    assert torch.equal(zero["advantages_seconds"], zero["td_errors_seconds"])


def test_episodes_have_independent_zero_terminal_values_and_allow_empty_episode():
    first = episode_advantages(torch.tensor([-3.0]), torch.tensor([-7.0]), gae_lambda=1)
    second = episode_advantages(
        torch.tensor([-20.0]), torch.tensor([-9.0]), gae_lambda=1
    )
    assert first["advantages_seconds"].item() == 4
    assert second["advantages_seconds"].item() == -11
    empty = episode_advantages(torch.tensor([]), torch.tensor([]), gae_lambda=1)
    assert all(value.numel() == 0 for value in empty.values())


@pytest.mark.parametrize("value", [-0.1, 1.1, float("nan"), True])
def test_invalid_lambda_is_rejected(value):
    with pytest.raises(ValueError, match="invalid_gae_lambda"):
        episode_advantages(torch.tensor([-1.0]), torch.tensor([0.0]), gae_lambda=value)


def test_rollout_normalization_is_global_fixed_and_keeps_raw_value_targets():
    from asrs.training.advantages import rollout_advantages

    # Lambda=1, one step per episode, zero values => raw advantages equal rewards.
    rewards = [
        torch.tensor([value], requires_grad=True)
        for value in (-20.0, -10.0, 0.0, 10.0, 20.0)
    ]
    values = [torch.zeros(1, requires_grad=True) for _ in rewards]
    result = rollout_advantages(rewards, values, gae_lambda=1)
    torch.testing.assert_close(
        result["normalized_advantages"],
        torch.tensor([-1.41421356, -0.70710678, 0, 0.70710678, 1.41421356]),
    )
    assert result["normalization"]["mean_seconds"] == 0
    assert result["normalization"]["std_seconds"] == pytest.approx(200**0.5)
    assert result["value_targets_seconds"].tolist() == [-20, -10, 0, 10, 20]
    frozen = result["normalized_advantages"].clone()
    for _ in range(4):
        minibatch = result["normalized_advantages"][torch.tensor([0, 1])]
        # A minibatch need not have mean=0; the full rollout normalization stays fixed.
        assert minibatch.mean().item() < -1
        assert torch.equal(result["normalized_advantages"], frozen)
    assert all(
        not result[name].requires_grad
        for name in (
            "advantages_seconds",
            "value_targets_seconds",
            "normalized_advantages",
        )
    )


def test_rollout_gae_resets_at_boundaries_and_empty_episodes_retain_denominators():
    from asrs.training.advantages import rollout_advantages

    rewards = [torch.tensor([-1.0, -2.0]), torch.tensor([]), torch.tensor([-20.0])]
    values = [torch.tensor([-4.0, -1.0]), torch.tensor([]), torch.tensor([-9.0])]
    result = rollout_advantages(rewards, values, gae_lambda=0.5)
    assert result["episode_lengths"] == [2, 0, 1]
    assert result["advantages_seconds"].tolist() == [1.5, -1, -11]
    assert result["value_targets_seconds"].tolist() == [-2.5, -2, -20]
    one = rollout_advantages(
        [torch.tensor([-2.0])], [torch.tensor([0.0])], gae_lambda=1
    )
    assert one["normalized_advantages"].tolist() == [0]
    assert one["normalization"]["std_seconds"] == 0
    with pytest.raises(ValueError, match="no_decisions"):
        rollout_advantages([torch.tensor([])], [torch.tensor([])], gae_lambda=1)
