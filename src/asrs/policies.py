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
