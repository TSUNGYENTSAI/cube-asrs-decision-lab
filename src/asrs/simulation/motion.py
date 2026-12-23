"""Closed-form seconds of the fixed 3x3x4 grid, for decisions that compare options.

The executor remains the authority on time. Tests require these formulas to reproduce it.
Stacks are identified by rank 0-8.
"""

import numpy as np

from asrs.simulation.domain import fixture

CAPACITY = 4
STACKS = 9
RAISED_Z = 5
WORKSTATION_Z = 1
START_STACK = 1  # The robot starts above S1, next to the workstation.

_XY = np.array([(rank % 3, rank // 3) for rank in range(STACKS)])
DISTANCE = np.abs(_XY[:, None] - _XY[None]).sum(axis=2)
WORKSTATION_DISTANCE = DISTANCE[START_STACK] + 1
_AT_WORKSTATION = (RAISED_Z - WORKSTATION_Z) + 1

if set(fixture()["timing"].values()) != {1000}:
    raise RuntimeError("motion_requires_one_second_unit_timing")


def _handle(height):
    """Reach the bin that is, or becomes, number `height` in a stack; act; go back up."""
    return 2 * (RAISED_Z - height) + 1


def relocation_seconds(source_height, destination_height, distance):
    """Dig one blocker from above the source and come back above the source."""
    return _handle(source_height) + _handle(destination_height + 1) + 2 * distance


def deliver_seconds(height, stack):
    """From above a stack, take its exposed target to the workstation and release it."""
    return _handle(height) + WORKSTATION_DISTANCE[stack] + _AT_WORKSTATION


def place_seconds(height_before, stack):
    """From the workstation, put the target on a stack and retract above it."""
    return _AT_WORKSTATION + WORKSTATION_DISTANCE[stack] + _handle(height_before + 1)


def finish_seconds(height, stack):
    """Deliver an exposed target and return it to the same stack."""
    return deliver_seconds(height, stack) + place_seconds(height - 1, stack)
