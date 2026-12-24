"""How much time could a policy save if it knew the next K requests?

A planner, not a trained policy. It enumerates every destination sequence for the current
task, follows Nearest through the K known tasks, and prices everything after them with the
exact current-state optimum. K=0 is therefore exactly optimal. For K>0 the realized time is
achievable with that information, but a better planner could still save more.
"""

import numpy as np

from asrs.experiments.height_model import HeightModel, optimal_choice
from asrs.simulation.motion import (
    CAPACITY,
    DISTANCE,
    STACKS,
    START_STACK,
    finish_seconds,
    relocation_seconds,
)

_DISTANCE = DISTANCE.tolist()
_RELOCATE = [
    [
        [relocation_seconds(source, destination, d) for d in range(5)]
        for destination in range(CAPACITY)
    ]
    for source in range(CAPACITY + 1)
]
_FINISH = [
    [int(finish_seconds(height, stack)) for stack in range(STACKS)]
    for height in range(CAPACITY + 1)
]


class LookaheadPlanner:
    def __init__(self, tasks=100):
        model = HeightModel(27)
        self.tasks = tasks
        self._index = model.state_index
        zero = np.zeros((len(model.heights), STACKS))
        # _values[r] prices r remaining tasks with unknown requests.
        self._values = [zero, *model.task_values(optimal_choice, tasks=tasks)]

    def _continue_with_nearest(self, stacks, robot, known):
        seconds = 0
        for target in known:
            source = next(i for i, bins in enumerate(stacks) if target in bins)
            seconds += _DISTANCE[robot][source]
            while stacks[source][-1] != target:
                action = min(
                    (i for i in range(STACKS) if i != source and len(stacks[i]) < 4),
                    key=lambda i: (_DISTANCE[source][i], i),
                )
                seconds += _RELOCATE[len(stacks[source])][len(stacks[action])][
                    _DISTANCE[source][action]
                ]
                stacks[action].append(stacks[source].pop())
            seconds += _FINISH[len(stacks[source])][source]
            robot = source
        return seconds, robot

    def _best_sequence(self, stacks, source, blockers, known, unknown_tasks):
        """Return (expected seconds, destinations) for the blockers still to dig."""
        if blockers == 0:
            seconds = _FINISH[len(stacks[source])][source]
            future = [list(bins) for bins in stacks]
            known_seconds, robot = self._continue_with_nearest(future, source, known)
            state = self._index([len(bins) for bins in future])
            return (
                seconds + known_seconds + self._values[unknown_tasks][state, robot],
                (),
            )
        best = None
        for action in range(STACKS):
            if action == source or len(stacks[action]) == CAPACITY:
                continue
            seconds = _RELOCATE[len(stacks[source])][len(stacks[action])][
                _DISTANCE[source][action]
            ]
            stacks[action].append(stacks[source].pop())
            rest, sequence = self._best_sequence(
                stacks, source, blockers - 1, known, unknown_tasks
            )
            stacks[source].append(stacks[action].pop())
            if best is None or seconds + rest < best[0]:
                best = (seconds + rest, (action, *sequence))
        return best

    def completion_seconds(self, scenario, workload, *, known_requests):
        """Replan at every task and execute only that task's destinations."""
        stacks = [list(scenario["stacks"][f"S{i}"]["bins"]) for i in range(STACKS)]
        robot, seconds = START_STACK, 0
        actions = []
        for index, target in enumerate(workload):
            source = next(i for i, bins in enumerate(stacks) if target in bins)
            seconds += _DISTANCE[robot][source]
            blockers = len(stacks[source]) - 1 - stacks[source].index(target)
            known = workload[index + 1 : index + 1 + known_requests]
            unknown = len(workload) - index - 1 - len(known)
            _, sequence = self._best_sequence(stacks, source, blockers, known, unknown)
            for action in sequence:
                seconds += _RELOCATE[len(stacks[source])][len(stacks[action])][
                    _DISTANCE[source][action]
                ]
                stacks[action].append(stacks[source].pop())
            actions.extend(sequence)
            seconds += _FINISH[len(stacks[source])][source]
            robot = source
        return int(seconds), actions
