"""Relocation proposals consume a detached, deeply immutable observation."""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class Observation:
    revision: int
    candidates: tuple


def observe(revision, ordered):
    return Observation(revision, tuple(MappingProxyType({k: tuple(v) if isinstance(v, list) else v for k, v in c.items()}) for c in ordered))


def select(observation):
    return observation.candidates[0]['stack'], observation.revision


def select_policy(observation, policy, policy_seed=0):
    """Seeded uniform legal choice; stateless verification never advances RNG.

    Version random_legal_stack_v1: SHA-256 canonical [policy, seed, revision,
    counter], 256-bit rejection sampling, stable S0..S8 candidate order.
    The policy seed is independent of inventory and demand seeds.
    """
    from hashlib import sha256
    from .domain import RANDOM_POLICY, canonical
    if policy != RANDOM_POLICY:
        return select(observation)
    candidates = sorted(observation.candidates, key=lambda c: c['rank'])
    n = len(candidates)
    limit = 2**256-(2**256 % n)
    counter = 0
    while True:
        value = int.from_bytes(sha256(canonical([policy,policy_seed,observation.revision,counter]).encode()).digest(),'big')
        if value < limit:
            return candidates[value % n]['stack'], observation.revision
        counter += 1
