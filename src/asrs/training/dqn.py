"""Double DQN with legal-action masks: replay, exploration schedule and one update.

Rewards are negative elapsed seconds. Networks predict returns divided by a fixed
value scale, so the loss and optimizer see numbers near one for every discount.
"""

import numpy as np
import torch

from asrs.inference.actions import mask_logits


class ReplayBuffer:
    """Fixed-capacity ring of transitions; states stay compact integer rows."""

    def __init__(self, capacity, state_width):
        self.states = np.zeros((capacity, state_width), dtype=np.int64)
        self.actions = np.zeros(capacity, dtype=np.int64)
        self.rewards = np.zeros(capacity, dtype=np.float32)
        self.discounts = np.zeros(capacity, dtype=np.float32)
        self.next_states = np.zeros((capacity, state_width), dtype=np.int64)
        self.capacity = capacity
        self.added = 0

    def __len__(self):
        return min(self.added, self.capacity)

    def add(self, state, action, reward, discount, next_state):
        """A missing next state marks the real end of a completed episode."""
        row = self.added % self.capacity
        self.states[row] = state
        self.actions[row] = action
        self.rewards[row] = reward
        # Nothing follows a completed episode, so its placeholder next state gets zero weight.
        self.discounts[row] = 0 if next_state is None else discount
        self.next_states[row] = state if next_state is None else next_state
        self.added += 1

    def sample(self, batch_size, rng):
        rows = rng.integers(len(self), size=batch_size)
        return (
            self.states[rows],
            self.actions[rows],
            self.rewards[rows],
            self.discounts[rows],
            self.next_states[rows],
        )


def exploration_rate(decision, *, start, end, decay_decisions):
    progress = min(decision / decay_decisions, 1.0)
    return start + (end - start) * progress


def bellman_targets(
    online, target, rewards, discounts, next_features, next_legal, *, scale
):
    """Double DQN: the online network selects, the delayed network evaluates."""
    with torch.no_grad():
        next_actions = mask_logits(online(next_features), next_legal).argmax(dim=1)
        next_values = target(next_features).gather(1, next_actions[:, None])[:, 0]
        return rewards / scale + discounts * next_values


def update_dqn(online, optimizer, features, actions, targets, *, max_gradient_norm):
    predicted = online(features).gather(1, actions[:, None])[:, 0]
    loss = torch.nn.functional.smooth_l1_loss(predicted, targets)
    if not torch.isfinite(loss):
        raise ValueError("dqn_nonfinite_loss")
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(online.parameters(), max_gradient_norm)
    optimizer.step()
    return loss.item()


@torch.no_grad()
def synchronize_target(online, target, *, rate):
    """Move the delayed network a small step towards the online network."""
    for delayed, current in zip(target.parameters(), online.parameters()):
        delayed.lerp_(current, rate)
