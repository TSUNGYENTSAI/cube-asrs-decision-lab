"""Inspectable PPO objective terms; optimizer/budget choices belong to the study."""

import math

import torch

from asrs.inference.actions import mask_logits


def ppo_objectives(
    logits,
    scaled_values,
    legal_masks,
    actions,
    old_log_probabilities,
    old_probabilities,
    normalized_advantages,
    value_targets_seconds,
    *,
    clip_ratio,
    value_scale_seconds,
):
    """Compute per-decision terms without choosing epochs, coefficients or optimizers.

    The caller supplies the same frozen normalized advantage and raw GAE value
    targets on every epoch. Only current actor/critic outputs receive gradients.
    Critic squared errors use scaled values; physical rewards remain in seconds.
    """
    if (
        type(clip_ratio) not in (int, float)
        or not math.isfinite(clip_ratio)
        or not 0 < clip_ratio < 1
    ):
        raise ValueError("invalid_ppo_clip_ratio")
    if (
        type(value_scale_seconds) not in (int, float)
        or not math.isfinite(value_scale_seconds)
        or value_scale_seconds <= 0
    ):
        raise ValueError("invalid_ppo_value_scale")
    if logits.ndim != 2 or not logits.shape[0] or actions.dtype != torch.long:
        raise ValueError("ppo_objective_batch_shape")
    batch_shape = (logits.shape[0],)
    if (
        any(
            tensor.shape != batch_shape
            for tensor in (
                scaled_values,
                actions,
                old_log_probabilities,
                normalized_advantages,
                value_targets_seconds,
            )
        )
        or old_probabilities.shape != logits.shape
    ):
        raise ValueError("ppo_objective_batch_shape")
    if not torch.isfinite(scaled_values).all() or any(
        not torch.isfinite(tensor).all()
        for tensor in (
            old_log_probabilities,
            old_probabilities,
            normalized_advantages,
            value_targets_seconds,
        )
    ):
        raise ValueError("ppo_objective_nonfinite_inputs")
    distribution = torch.distributions.Categorical(
        logits=mask_logits(logits, legal_masks)
    )
    if not legal_masks.gather(1, actions[:, None]).all():
        raise ValueError("ppo_objective_illegal_action")
    new_log_probabilities = distribution.log_prob(actions)
    log_ratio = new_log_probabilities - old_log_probabilities.detach()
    ratios = log_ratio.exp()
    if not torch.isfinite(ratios).all():
        raise ValueError("ppo_objective_nonfinite_ratio")
    advantages = normalized_advantages.detach()
    unclipped = ratios * advantages
    clipped = ratios.clamp(1 - clip_ratio, 1 + clip_ratio) * advantages
    value_errors = scaled_values - value_targets_seconds.detach() / value_scale_seconds
    # Illegal actions have zero old probability. Replace their log values before
    # subtraction to avoid 0 * (-inf - -inf), preserving exact legal-action KL.
    previous = old_probabilities.detach()
    tiny = torch.finfo(previous.dtype).tiny
    old_logs = previous.clamp_min(tiny).log().masked_fill(~legal_masks, 0)
    new_logs = distribution.logits.masked_fill(~legal_masks, 0)
    return {
        "new_log_probabilities": new_log_probabilities,
        "probability_ratio": ratios,
        "unclipped_objective": unclipped,
        "clipped_objective": clipped,
        "surrogate_objective": torch.minimum(unclipped, clipped),
        "entropy": distribution.entropy(),
        "scaled_value_errors": value_errors,
        "squared_value_errors": value_errors.square(),
        "ratio_outside_clip": ((ratios - 1).abs() > clip_ratio).detach(),
        "approx_kl": (ratios - 1 - log_ratio).detach(),
        "exact_kl": (previous * (old_logs - new_logs)).sum(-1).detach(),
    }


def batch_objectives(model, batch, *, clip_ratio, indices=None):
    if indices is None:
        indices = slice(None)
    features = {name: tensor[indices] for name, tensor in batch["features"].items()}
    logits, values = model(features)
    return (
        ppo_objectives(
            logits,
            values,
            batch["legal_masks"][indices],
            batch["actions"][indices],
            batch["old_log_probabilities"][indices],
            batch["old_probabilities"][indices],
            batch["normalized_advantages"][indices],
            batch["value_targets_seconds"][indices],
            clip_ratio=clip_ratio,
            value_scale_seconds=model.value_scale_seconds,
        ),
        logits,
        values,
    )


@torch.no_grad()
def inspect_batch(model, batch, *, clip_ratio):
    from asrs.training.ppo_diagnostics import (
        hidden_activation_distributions,
        tensor_distribution,
    )

    terms, logits, values = batch_objectives(model, batch, clip_ratio=clip_ratio)
    probabilities = torch.distributions.Categorical(
        logits=mask_logits(logits, batch["legal_masks"])
    ).probs
    seconds = values * model.value_scale_seconds
    targets = batch["value_targets_seconds"]
    target_variance = targets.var(correction=0).item()
    explained = None
    if target_variance > 0:
        explained = 1 - (targets - seconds).var(correction=0).item() / target_variance
    return {
        "probabilities": probabilities.tolist(),
        "values_seconds": seconds.tolist(),
        "terms": {name: tensor.tolist() for name, tensor in terms.items()},
        "metrics": {
            "policy_loss": -terms["surrogate_objective"].mean().item(),
            "critic_scaled_mse": terms["squared_value_errors"].mean().item(),
            "critic_mse_seconds": (seconds - targets).square().mean().item(),
            "critic_mae_seconds": (seconds - targets).abs().mean().item(),
            "explained_variance": explained,
            "entropy": terms["entropy"].mean().item(),
            "exact_kl": terms["exact_kl"].mean().item(),
            "approx_kl": terms["approx_kl"].mean().item(),
            "clip_fraction": terms["ratio_outside_clip"].float().mean().item(),
        },
        "distributions": {
            "raw_advantages_seconds": tensor_distribution(batch["advantages_seconds"]),
            "normalized_advantages": tensor_distribution(
                batch["normalized_advantages"]
            ),
            "value_predictions_seconds": tensor_distribution(seconds),
            "value_targets_seconds": tensor_distribution(targets),
            "value_predictions_scaled": tensor_distribution(values),
            "value_targets_scaled": tensor_distribution(
                targets / model.value_scale_seconds
            ),
        },
        "hidden_activations": hidden_activation_distributions(model, batch["features"]),
    }


def update_ppo(model, batch, actor_optimizer, critic_optimizer, *, config, generator):
    from asrs.training.ppo_diagnostics import gradient_norm

    before = inspect_batch(model, batch, clip_ratio=config["clip_ratio"])
    if max(abs(value - 1) for value in before["terms"]["probability_ratio"]) > 1e-4:
        raise ValueError("rollout_policy_changed_before_update")
    frozen = {
        name: batch[name].clone()
        for name in (
            "normalized_advantages",
            "value_targets_seconds",
            "old_log_probabilities",
        )
    }
    steps = []
    count = len(batch["actions"])
    model.train()
    for epoch in range(config["update_epochs"]):
        order = torch.randperm(count, generator=generator)
        for indices in order.split(config["minibatch_size"]):
            actor_optimizer.zero_grad(set_to_none=True)
            critic_optimizer.zero_grad(set_to_none=True)
            terms, _, _ = batch_objectives(
                model, batch, clip_ratio=config["clip_ratio"], indices=indices
            )
            policy_loss = -terms["surrogate_objective"].mean()
            entropy = terms["entropy"].mean()
            actor_loss = policy_loss - config["entropy_coefficient"] * entropy
            critic_loss = (
                config["value_loss_coefficient"] * terms["squared_value_errors"].mean()
            )
            if not torch.isfinite(actor_loss) or not torch.isfinite(critic_loss):
                raise ValueError("nonfinite_ppo_loss")
            actor_loss.backward()
            actor_before = gradient_norm(model.actor.parameters())
            torch.nn.utils.clip_grad_norm_(
                model.actor.parameters(),
                config["max_gradient_norm"],
                error_if_nonfinite=True,
            )
            actor_after = gradient_norm(model.actor.parameters())
            actor_optimizer.step()
            critic_loss.backward()
            critic_before = gradient_norm(model.critic.parameters())
            torch.nn.utils.clip_grad_norm_(
                model.critic.parameters(),
                config["max_gradient_norm"],
                error_if_nonfinite=True,
            )
            critic_after = gradient_norm(model.critic.parameters())
            critic_optimizer.step()
            steps.append(
                {
                    "epoch": epoch + 1,
                    "minibatch": len(steps) + 1,
                    "decisions": len(indices),
                    "actor_loss": actor_loss.item(),
                    "policy_loss": policy_loss.item(),
                    "critic_loss": critic_loss.item(),
                    "entropy": entropy.item(),
                    "exact_kl": terms["exact_kl"].mean().item(),
                    "clip_fraction": terms["ratio_outside_clip"].float().mean().item(),
                    "actor_gradient_norm_before_clip": actor_before,
                    "actor_gradient_norm_after_clip": actor_after,
                    "critic_gradient_norm_before_clip": critic_before,
                    "critic_gradient_norm_after_clip": critic_after,
                }
            )
    model.eval()
    after = inspect_batch(model, batch, clip_ratio=config["clip_ratio"])
    if any(not torch.equal(batch[name], value) for name, value in frozen.items()):
        raise ValueError("ppo_mutated_frozen_rollout_targets")
    return {
        "before": before,
        "after": after,
        "optimization_steps": steps,
        "fixed_targets_verified": True,
        "decisions": count,
        "epochs": config["update_epochs"],
    }
