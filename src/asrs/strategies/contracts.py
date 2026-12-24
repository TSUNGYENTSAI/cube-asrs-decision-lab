"""The data a relocation strategy receives and the action it returns."""

from dataclasses import dataclass
from typing import Protocol

ACTIONS = tuple(f"S{i}" for i in range(9))


@dataclass(frozen=True)
class Candidate:
    stack: str
    free: int
    distance: int
    rank: int


@dataclass(frozen=True)
class DecisionContext:
    revision: int
    time_ms: int
    target: str
    blocker: str
    source: str
    state: dict  # Detached World snapshot; edits cannot change the simulation.
    candidates: tuple[Candidate, ...]
    # All action stacks, including illegal destinations; detached grid (x, y).
    stack_positions: dict[str, tuple[int, int]]
    # Raw Manhattan grid distances from source; legality is separate.
    stack_distances: dict[str, int]
    # Current zero-based task index and planned count; no request identities.
    # Independent Retrieval and older raw contexts do not supply this metadata.
    task_index: int | None = None
    task_count: int | None = None

    @property
    def legal_candidates(self):
        return tuple(c.stack for c in self.candidates)

    @property
    def action_ids(self):
        return ACTIONS

    @property
    def legal_mask(self):
        return tuple(stack in self.legal_candidates for stack in ACTIONS)


class RelocationStrategy(Protocol):
    id: str

    def __call__(self, context: DecisionContext) -> str:
        """Choose one destination stack from context.candidates."""
        ...
