"""Complete on-policy episodes over the shared simulator, without future input to policies."""

import torch

from asrs.inference.actions import mask_logits
from asrs.inference.observation import encode_contexts
from asrs.training.advantages import rollout_advantages
from asrs.training.environment import RelocationEnvironment
from asrs.training.records import context_from_record, context_to_record
from asrs.training.rewards import complete_episode_rewards


class EpisodeCollectionError(RuntimeError):
    def __init__(self, reason, diagnostic):
        super().__init__(reason)
        self.diagnostic = diagnostic


def collect_episode(model, encoder, scenario, workload, *, generator, stops, policy_id):
    """Weights remain fixed. Each record stores one sampled action and its old outputs."""
    env = RelocationEnvironment(policy_id, **stops)
    records = []
    transition = None
    model.eval()
    try:
        transition = env.reset(scenario, workload)
        while transition.context is not None:
            context = transition.context
            with torch.no_grad():
                observation = encoder(context)
                logits, scaled_value = model(observation.features)
                distribution = torch.distributions.Categorical(
                    logits=mask_logits(logits, observation.legal_mask)
                )
                action_index = torch.multinomial(
                    distribution.probs, 1, generator=generator
                ).item()
                record = {
                    "decision_index": len(records),
                    "context": context_to_record(context),
                    "action_index": action_index,
                    "old_log_probability": distribution.log_prob(
                        torch.tensor(action_index)
                    ).item(),
                    "old_probabilities": distribution.probs.tolist(),
                    "old_value_seconds": scaled_value.item()
                    * model.value_scale_seconds,
                }
            transition = env.step(context.action_ids[action_index])
            record.update(
                elapsed_ms=transition.elapsed_ms,
                reward_seconds=-transition.elapsed_ms / 1000,
            )
            records.append(record)
            if transition.outcome == "illegal_action":
                raise ValueError("sampled_illegal_action")
        episode = env.result
        accounting = complete_episode_rewards(episode)
        if [r["reward_seconds"] for r in records] != accounting[
            "action_rewards_seconds"
        ]:
            raise ValueError("rollout_reward_ledger_mismatch")
        return {"episode": episode, "records": records, "accounting": accounting}
    except Exception as error:
        try:
            episode = env.result
        except RuntimeError:
            episode = None
        diagnostic = {
            "error_type": type(error).__name__,
            "reason": str(error),
            "outcome": transition.outcome if transition is not None else None,
            "last_context": context_to_record(transition.context)
            if transition is not None and transition.context is not None
            else None,
            "records": records,
            "episode": episode,
        }
        raise EpisodeCollectionError(str(error), diagnostic) from error


def prepare_rollout(collected, encoder, *, gae_lambda):
    reward_episodes = [
        torch.tensor(
            [r["reward_seconds"] for r in item["records"]], dtype=torch.float32
        )
        for item in collected
    ]
    value_episodes = [
        torch.tensor(
            [r["old_value_seconds"] for r in item["records"]], dtype=torch.float32
        )
        for item in collected
    ]
    terms = rollout_advantages(reward_episodes, value_episodes, gae_lambda=gae_lambda)
    records = [
        {**record, "episode_index": index}
        for index, item in enumerate(collected)
        for record in item["records"]
    ]
    contexts = [context_from_record(record["context"]) for record in records]
    features, masks = encode_contexts(encoder, contexts)
    return {
        **terms,
        "features": features,
        "legal_masks": masks,
        "records": records,
        "actions": torch.tensor([r["action_index"] for r in records], dtype=torch.long),
        "old_log_probabilities": torch.tensor(
            [r["old_log_probability"] for r in records]
        ),
        "old_probabilities": torch.tensor([r["old_probabilities"] for r in records]),
        "old_values_seconds": torch.tensor([r["old_value_seconds"] for r in records]),
    }
