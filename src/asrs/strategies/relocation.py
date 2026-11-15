"""Three relocation strategies. Each chooses a stack from the same legal candidates."""

import random

from asrs.strategies.contracts import DecisionContext


class Nearest:
    id = "nearest_stack_v1"

    def __call__(self, context: DecisionContext) -> str:
        candidate = min(context.candidates, key=lambda c: (c.distance, c.rank))
        return candidate.stack


class Emptiest:
    id = "emptiest_stack_v1"

    def __call__(self, context: DecisionContext) -> str:
        candidate = min(context.candidates, key=lambda c: (-c.free, c.distance, c.rank))
        return candidate.stack


class Random:
    id = "random_legal_stack_v2"

    def __init__(self, seed=0):
        if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
            raise ValueError("seed must be a nonnegative integer")
        self.seed = seed
        self.rng = random.Random(seed)

    def __call__(self, context: DecisionContext) -> str:
        return self.rng.choice(context.candidates).stack


POLICIES = (Nearest.id, Emptiest.id)
RANDOM_POLICY = Random.id
PERSISTENT_POLICIES = (*POLICIES, Random.id)


def create_strategy(policy_id, *, seed=0):
    """Resolve a CLI/API policy ID. Python callers can construct the classes directly."""
    if policy_id == Nearest.id:
        return Nearest()
    if policy_id == Emptiest.id:
        return Emptiest()
    if policy_id == Random.id:
        return Random(seed)
    raise ValueError(f"Unknown relocation strategy: {policy_id}")
