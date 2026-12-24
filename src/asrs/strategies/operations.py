"""Decisions of an operating day: which order next, where blockers go, where targets return.

Policies see only what operators would know at that moment. Stacks are ranks 0-8 and bins
are the integers in their IDs. Views are detached; changing them changes nothing.
"""

from dataclasses import dataclass
from typing import Protocol

from asrs.simulation.motion import (
    CAPACITY,
    DISTANCE,
    STACKS,
    deliver_seconds,
    place_seconds,
    relocation_seconds,
)

_DISTANCE = DISTANCE.tolist()
_DELIVER = [
    [int(deliver_seconds(h, s)) for s in range(STACKS)] for h in range(CAPACITY + 1)
]
_PLACE = [[int(place_seconds(h, s)) for s in range(STACKS)] for h in range(CAPACITY)]
# A dig whose destination is not chosen yet: one step away, onto a stack of height two.
_TYPICAL_DIG = [int(relocation_seconds(h, 2, 1)) for h in range(CAPACITY + 1)]


@dataclass(frozen=True)
class WaitingOrder:
    number: int
    bin: int
    released: int  # seconds


@dataclass(frozen=True)
class OperationView:
    stacks: list[list[int]]  # bottom to top; excludes a bin at the workstation
    robot: int  # stack below the robot when the order started
    now: int  # seconds
    waiting: tuple[WaitingOrder, ...]  # released, visible and not started, oldest first
    history: tuple[int, ...]  # bins of every order started so far, including this one


class OperationPolicy(Protocol):
    id: str

    def next_order(self, view: OperationView) -> int:
        """Index into view.waiting."""
        ...

    def relocate(self, view: OperationView, source: int, target: int) -> int:
        """Stack for the blocker on top of the source."""
        ...

    def place(self, view: OperationView, source: int, target: int) -> int:
        """Stack for the target now at the workstation."""
        ...


def stack_of(stacks, bin_number):
    return next(rank for rank, bins in enumerate(stacks) if bin_number in bins)


def service_estimate(stacks, robot, target):
    """Seconds until the target reaches the workstation, with typical dig destinations."""
    source = stack_of(stacks, target)
    level = stacks[source].index(target) + 1
    digs = sum(_TYPICAL_DIG[h] for h in range(level + 1, len(stacks[source]) + 1))
    return _DISTANCE[robot][source] + digs + _DELIVER[level][source]


def first_in_first_out(view):
    return 0


def cheapest_order(view):
    estimates = [
        service_estimate(view.stacks, view.robot, order.bin) for order in view.waiting
    ]
    return estimates.index(min(estimates))


def cheapest_unless_late(view, *, patience=600):
    """Cheapest first, but an order that waited ten minutes goes ahead."""
    if view.now - view.waiting[0].released > patience:
        return 0
    return cheapest_order(view)


def _open_stacks(view, source=None):
    return [
        rank
        for rank, bins in enumerate(view.stacks)
        if rank != source and len(bins) < CAPACITY
    ]


def nearest_stack(view, source, target):
    return min(_open_stacks(view, source), key=lambda s: (_DISTANCE[source][s], s))


def emptiest_stack(view, source, target):
    return min(
        _open_stacks(view, source),
        key=lambda s: (len(view.stacks[s]), _DISTANCE[source][s], s),
    )


def original_stack(view, source, target):
    return source


def cheapest_place(view, source, target):
    return min(_open_stacks(view), key=lambda s: (_PLACE[len(view.stacks[s])][s], s))


def place_towards_next(view, source, target):
    """Also count the trip to the next order, and avoid covering its bin."""
    if not view.waiting:
        return cheapest_place(view, source, target)
    following = view.waiting[0].bin
    if following == target:
        return cheapest_place(view, source, target)
    destination = stack_of(view.stacks, following)

    def seconds(stack):
        height = len(view.stacks[stack])
        covering = _TYPICAL_DIG[height + 1] if stack == destination else 0
        return _PLACE[height][stack] + _DISTANCE[stack][destination] + covering

    return min(_open_stacks(view), key=lambda s: (seconds(s), s))


SEQUENCING = {
    "fifo": first_in_first_out,
    "cheapest": cheapest_order,
    "cheapest_unless_late": cheapest_unless_late,
}
RELOCATION = {"nearest": nearest_stack, "emptiest": emptiest_stack}
PLACEMENT = {
    "source": original_stack,
    "cheapest": cheapest_place,
    "towards_next": place_towards_next,
}


class RulePolicy:
    """One named rule for each of the three decisions."""

    def __init__(self, sequencing="fifo", relocation="nearest", placement="source"):
        self.id = f"{sequencing}+{relocation}+{placement}"
        self.next_order = SEQUENCING[sequencing]
        self.relocate = RELOCATION[relocation]
        self.place = PLACEMENT[placement]
