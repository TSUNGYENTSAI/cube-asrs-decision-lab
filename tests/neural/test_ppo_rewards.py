from copy import deepcopy

import pytest

from asrs.simulation.domain import digest, fixture
from asrs.strategies.relocation import Nearest
from asrs.training.environment import RelocationEnvironment, run_strategy
from asrs.training.rewards import complete_episode_rewards


def test_rewards_include_final_retrieval_return_and_retract_without_prefix():
    # First request needs no relocation and contributes only to the prefix.
    episode = run_strategy(fixture(), ["B03", "B00"], Nearest())
    rewards = complete_episode_rewards(episode)
    assert rewards["initial_prefix_seconds"] == 21
    assert len(rewards["action_rewards_seconds"]) == len(episode["actions"])
    assert (
        rewards["action_rewards_seconds"][-1]
        == -episode["ledger"]["terminal_tail_ms"] / 1000
    )
    assert rewards["terminal_tail_seconds"] > 0
    assert rewards["initial_prefix_seconds"] - sum(
        rewards["action_rewards_seconds"]
    ) == pytest.approx(rewards["completion_seconds"])
    assert rewards["completion_seconds"] == episode["tasks"][-1]["end_t"] / 1000
    assert rewards["gamma"] == 1


def test_zero_decision_episode_retains_whole_cost_without_fake_action():
    episode = run_strategy(fixture(), ["B03"], Nearest())
    rewards = complete_episode_rewards(episode)
    assert rewards["action_rewards_seconds"] == []
    assert rewards["initial_prefix_seconds"] == 0
    assert rewards["no_decision_elapsed_seconds"] == rewards["completion_seconds"] == 21


def test_incomplete_episode_cannot_receive_a_training_return():
    env = RelocationEnvironment("reward-incomplete-check", horizon_ms=1)
    transition = env.reset(fixture(), ["B00"])
    assert transition.outcome != "completed"
    with pytest.raises(ValueError, match="requires_complete_episode"):
        complete_episode_rewards(env.result)


def test_reward_mapping_rejects_corrupt_or_misaligned_evidence():
    episode = run_strategy(fixture(), ["B00"], Nearest())
    broken = deepcopy(episode)
    broken["ledger"]["terminal_tail_ms"] = 0
    with pytest.raises(ValueError, match="integrity"):
        complete_episode_rewards(broken)
    broken["episode_digest"] = digest(
        {k: v for k, v in broken.items() if k != "episode_digest"}
    )
    with pytest.raises(ValueError, match="ledger_mismatch"):
        complete_episode_rewards(broken)
    broken = deepcopy(episode)
    broken["actions"].pop()
    broken["episode_digest"] = digest(
        {k: v for k, v in broken.items() if k != "episode_digest"}
    )
    with pytest.raises(ValueError, match="alignment"):
        complete_episode_rewards(broken)
