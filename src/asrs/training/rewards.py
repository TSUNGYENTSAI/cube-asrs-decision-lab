"""Undiscounted elapsed-time rewards for completed relocation episodes.

The simulator owns physical time and termination. This training function maps its
ledger to one reward per recorded action, including the final task tail.
"""

from asrs.simulation.domain import digest

REWARD_ID = "negative_elapsed_seconds_gamma1_v1"


def complete_episode_rewards(episode):
    if episode.get("schema") != "asrs-destination-episode-v1" or digest(
        {key: value for key, value in episode.items() if key != "episode_digest"}
    ) != episode.get("episode_digest"):
        raise ValueError("reward_episode_integrity")
    if episode["summary"]["outcome"] != "completed":
        raise ValueError("reward_requires_complete_episode")
    ledger = episode["ledger"]
    prefix = ledger["prefix_ms"]
    intervals = ledger["decision_interval_ms"]
    tail = ledger["terminal_tail_ms"]
    action_count = len(episode["actions"])
    if len(intervals) != max(action_count - 1, 0):
        raise ValueError("reward_action_interval_alignment")
    if any(type(value) is not int or value < 0 for value in (prefix, *intervals, tail)):
        raise ValueError("reward_invalid_elapsed_time")
    completion = episode["summary"]["completion_ms"]
    if prefix + sum(intervals) + tail != completion:
        raise ValueError("reward_time_ledger_mismatch")
    if action_count:
        rewards = [-elapsed / 1000 for elapsed in (*intervals, tail)]
        no_decision_elapsed = 0.0
    else:
        # A completed episode can need no relocation. Its whole cost remains
        # visible without fabricating an action or a policy-gradient sample.
        rewards = []
        no_decision_elapsed = tail / 1000
    return {
        "definition": REWARD_ID,
        "gamma": 1.0,
        "unit": "seconds",
        "initial_prefix_seconds": prefix / 1000,
        "no_decision_elapsed_seconds": no_decision_elapsed,
        "action_rewards_seconds": rewards,
        "terminal_tail_seconds": tail / 1000,
        "completion_seconds": completion / 1000,
    }
