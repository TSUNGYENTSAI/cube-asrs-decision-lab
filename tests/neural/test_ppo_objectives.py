import math

import pytest

torch = pytest.importorskip("torch")

from asrs.training.ppo import ppo_objectives


def inputs(probabilities):
    logits = torch.zeros((len(probabilities), 9))
    for index, probability in enumerate(probabilities):
        logits[index, :2] = torch.tensor(
            [math.log(probability), math.log(1 - probability)]
        )
    logits.requires_grad_()
    masks = torch.tensor([[True, True] + [False] * 7] * len(probabilities))
    old = torch.tensor(
        [[0.5, 0.5] + [0.0] * 7] * len(probabilities), requires_grad=True
    )
    return logits, masks, old


def test_positive_and_negative_advantage_clipping_matches_hand_calculation():
    logits, masks, old = inputs([0.75, 0.25])
    values = torch.tensor([-0.5, -1.5], requires_grad=True)
    advantages = torch.tensor([2.0, -2.0], requires_grad=True)
    targets = torch.tensor([-1000.0, -2000.0], requires_grad=True)
    terms = ppo_objectives(
        logits,
        values,
        masks,
        torch.tensor([0, 0]),
        torch.full((2,), -math.log(2)),
        old,
        advantages,
        targets,
        clip_ratio=0.2,
        value_scale_seconds=1000,
    )
    torch.testing.assert_close(terms["probability_ratio"], torch.tensor([1.5, 0.5]))
    torch.testing.assert_close(terms["unclipped_objective"], torch.tensor([3.0, -1.0]))
    torch.testing.assert_close(terms["clipped_objective"], torch.tensor([2.4, -1.6]))
    torch.testing.assert_close(terms["surrogate_objective"], torch.tensor([2.4, -1.6]))
    assert terms["ratio_outside_clip"].tolist() == [True, True]
    torch.testing.assert_close(
        terms["squared_value_errors"], torch.tensor([0.25, 0.25])
    )
    expected_kl = 0.5 * math.log(0.5 / 0.75) + 0.5 * math.log(0.5 / 0.25)
    torch.testing.assert_close(terms["exact_kl"], torch.full((2,), expected_kl))
    assert all(torch.isfinite(value).all() for value in terms.values())
    (-terms["surrogate_objective"].mean()).backward()
    assert torch.count_nonzero(logits.grad) == 0
    assert values.grad is advantages.grad is targets.grad is old.grad is None
    terms["squared_value_errors"].mean().backward()
    assert values.grad is not None and targets.grad is None


def test_unclipped_actor_gradient_is_masked_and_frozen_targets_do_not_update():
    logits, masks, old = inputs([0.55])
    advantage = torch.tensor([1.0], requires_grad=True)
    terms = ppo_objectives(
        logits,
        torch.tensor([0.0]),
        masks,
        torch.tensor([0]),
        torch.tensor([-math.log(2)]),
        old,
        advantage,
        torch.tensor([-20.0]),
        clip_ratio=0.2,
        value_scale_seconds=1000,
    )
    (-terms["surrogate_objective"].mean()).backward()
    assert torch.count_nonzero(logits.grad[:, :2]) == 2
    assert torch.count_nonzero(logits.grad[:, 2:]) == 0
    assert advantage.grad is None and old.grad is None
