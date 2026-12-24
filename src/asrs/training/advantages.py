"""Inspectable GAE for one complete episode, with gamma fixed at the approved 1."""

import math

import torch


@torch.no_grad()
def episode_advantages(rewards_seconds, values_seconds, *, gae_lambda):
    """Return all credit-assignment terms in seconds; terminal value is zero.

    This function never concatenates episodes or chooses/normalizes the lambda.
    The Monte Carlo reward-to-go and GAE value target remain separate fields.
    """
    if (
        type(gae_lambda) not in (int, float)
        or not math.isfinite(gae_lambda)
        or not 0 <= gae_lambda <= 1
    ):
        raise ValueError("invalid_gae_lambda")
    if (
        rewards_seconds.ndim != 1
        or rewards_seconds.shape != values_seconds.shape
        or rewards_seconds.dtype != values_seconds.dtype
        or rewards_seconds.device != values_seconds.device
        or not rewards_seconds.is_floating_point()
        or not torch.isfinite(rewards_seconds).all()
        or not torch.isfinite(values_seconds).all()
    ):
        raise ValueError("invalid_gae_episode_tensors")
    td_errors = torch.empty_like(rewards_seconds)
    advantages = torch.empty_like(rewards_seconds)
    returns = torch.empty_like(rewards_seconds)
    next_value = rewards_seconds.new_zeros(())
    next_advantage = rewards_seconds.new_zeros(())
    next_return = rewards_seconds.new_zeros(())
    for index in reversed(range(len(rewards_seconds))):
        td_errors[index] = rewards_seconds[index] + next_value - values_seconds[index]
        advantages[index] = td_errors[index] + gae_lambda * next_advantage
        returns[index] = rewards_seconds[index] + next_return
        next_value = values_seconds[index]
        next_advantage = advantages[index]
        next_return = returns[index]
    return {
        "returns_seconds": returns,
        "td_errors_seconds": td_errors,
        "advantages_seconds": advantages,
        "value_targets_seconds": advantages + values_seconds,
    }


@torch.no_grad()
def rollout_advantages(reward_episodes, value_episodes, *, gae_lambda):
    """Freeze GAE targets and normalize advantages once over the entire rollout.

    Inputs are matching lists of one-dimensional episode tensors in seconds.
    Episode boundaries reset GAE, including a zero terminal value. Empty episodes
    remain in episode_lengths; a rollout with no decisions cannot update a policy.
    PPO epochs/minibatches must index these outputs without recomputing them.
    """
    if not reward_episodes or len(reward_episodes) != len(value_episodes):
        raise ValueError("rollout_episode_alignment")
    terms = [
        episode_advantages(rewards, values, gae_lambda=gae_lambda)
        for rewards, values in zip(reward_episodes, value_episodes)
    ]
    reference = reward_episodes[0]
    if any(
        tensor.dtype != reference.dtype or tensor.device != reference.device
        for tensor in reward_episodes
    ):
        raise ValueError("rollout_episode_dtype_or_device")
    combined = {
        name: torch.cat([episode[name] for episode in terms]).clone()
        for name in terms[0]
    }
    raw = combined["advantages_seconds"]
    if raw.numel() == 0:
        raise ValueError("rollout_has_no_decisions")
    mean = raw.mean()
    # Population std matches normalization of the complete observed rollout,
    # including a one-decision rollout (std=0) without sample-variance NaNs.
    std = raw.std(correction=0)
    epsilon = 1e-8
    normalized = (raw - mean) / (std + epsilon)
    if not torch.isfinite(normalized).all():
        raise ValueError("nonfinite_normalized_advantages")
    return {
        **combined,
        "normalized_advantages": normalized,
        "episode_lengths": [len(rewards) for rewards in reward_episodes],
        "normalization": {
            "scope": "entire_rollout_fixed_across_update_epochs",
            "std_definition": "population_correction_0",
            "mean_seconds": mean.item(),
            "std_seconds": std.item(),
            "epsilon": epsilon,
        },
    }
