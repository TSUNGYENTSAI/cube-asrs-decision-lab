"""Exactly optimal decisions when requests are uniform, independent and unknown.

An operating-day policy for one visible order at a time. It enumerates every destination
sequence for the current target and prices the rest of the day with exact expected values,
so it bounds what any algorithm can reach without information about future requests.
"""

import numpy as np

from asrs.experiments.height_model import HeightModel, optimal_choice
from asrs.simulation.motion import (
    CAPACITY,
    DISTANCE,
    STACKS,
    deliver_seconds,
    place_seconds,
    relocation_seconds,
)


class ExactPlanner:
    def __init__(self, *, tasks=100, bins=27, free_return=True):
        self.id = "exact_no_information" + ("" if free_return else ":source_return")
        self.free_return = free_return
        self.tasks = tasks
        self._model = HeightModel(bins, free_return=free_return)
        nothing_left = np.zeros((len(self._model.heights), STACKS))
        self._values = [
            nothing_left,
            *self._model.task_values(optimal_choice, tasks=tasks),
        ]

    def next_order(self, view):
        return 0

    def relocate(self, view, source, target):
        heights = [len(bins) for bins in view.stacks]
        blockers = heights[source] - 1 - view.stacks[source].index(target)
        return self._best(heights, source, blockers, self._after(view))[1]

    def place(self, view, source, target):
        heights = [len(bins) for bins in view.stacks]
        return self._best_return(heights, source, self._after(view))[1]

    def _after(self, view):
        return self._values[self.tasks - len(view.history)]

    def _best_return(self, heights, source, after):
        options = range(STACKS) if self.free_return else (source,)
        best = (np.inf, None)
        for stack in options:
            if heights[stack] < CAPACITY:
                seconds = place_seconds(heights[stack], stack)
                heights[stack] += 1
                seconds += after[self._model.state_index(heights), stack]
                heights[stack] -= 1
                best = min(best, (seconds, stack))
        return best

    def _best(self, heights, source, blockers, after):
        if blockers == 0:
            seconds = deliver_seconds(heights[source], source)
            heights[source] -= 1
            seconds += self._best_return(heights, source, after)[0]
            heights[source] += 1
            return seconds, None
        best = (np.inf, None)
        for stack in range(STACKS):
            if stack != source and heights[stack] < CAPACITY:
                seconds = relocation_seconds(
                    heights[source], heights[stack], DISTANCE[source, stack]
                )
                heights[source] -= 1
                heights[stack] += 1
                seconds += self._best(heights, source, blockers - 1, after)[0]
                heights[source] += 1
                heights[stack] -= 1
                best = min(best, (seconds, stack))
        return best
