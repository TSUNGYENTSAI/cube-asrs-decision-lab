"""Return placement after workstation delivery; physical transfer stays in simulation."""

from dataclasses import dataclass
from typing import Protocol

RETURN_TO_TASK_SOURCE = "return_to_source_at_task_start_v1"


@dataclass(frozen=True)
class ReturnContext:
    target: str
    task_start_source: str


class ReturnStrategy(Protocol):
    id: str

    def __call__(self, context: ReturnContext) -> str: ...


class ReturnToTaskSource:
    """Return the retrieved target to its source at the beginning of this task."""

    id = RETURN_TO_TASK_SOURCE

    def __call__(self, context: ReturnContext) -> str:
        return context.task_start_source
