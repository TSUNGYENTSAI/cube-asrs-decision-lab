"""Exact reduced model of current-state relocation for homogeneous bins and uniform demand.

Every bin is equally likely to be the next request, so bin identities carry no information
about the future. A decision is fully described by the nine stack heights, the source stack,
the target's slot and the remaining tasks. That state space is small enough to solve exactly.

This is an analysis model beside the shared simulator, not a replacement for it: tests require
its times to equal simulator times for every decision of complete episodes.
"""

from itertools import product
from math import comb
from typing import NamedTuple

import numpy as np

from asrs.simulation.motion import (
    CAPACITY,
    DISTANCE,
    STACKS,
    START_STACK,
    deliver_seconds,
    finish_seconds,
    place_seconds,
    relocation_seconds,
)


class Decisions(NamedTuple):
    """A batch of relocation decisions; everything a current-state policy may use."""

    heights: np.ndarray  # [batch, 9]
    source: np.ndarray  # [batch]
    target_slot: np.ndarray  # [batch], counted from the bottom
    remaining_tasks: np.ndarray  # [batch], includes the current task


def legal_actions(decisions):
    legal = decisions.heights < CAPACITY
    legal[np.arange(len(legal)), decisions.source] = False
    return legal


class HeightEpisode:
    """One workload, stepped decision by decision with the reduced times.

    Bin identities only locate each requested target; decisions never expose them.
    """

    def __init__(self, scenario, workload):
        self.stacks = [
            list(scenario["stacks"][f"S{rank}"]["bins"]) for rank in range(STACKS)
        ]
        self.workload = workload
        self.task = -1
        self.robot = START_STACK
        self.seconds = 0
        self._start_next_task()
        self._advance_to_decision()

    def _start_next_task(self):
        self.task += 1
        if self.task == len(self.workload):
            return
        target = self.workload[self.task]
        self.source = next(
            rank for rank, bins in enumerate(self.stacks) if target in bins
        )
        self.target_slot = self.stacks[self.source].index(target)
        self.seconds += int(DISTANCE[self.robot, self.source])
        self.robot = self.source

    def _advance_to_decision(self):
        while not self.done and self.target_slot == len(self.stacks[self.source]) - 1:
            self.seconds += int(
                finish_seconds(len(self.stacks[self.source]), self.source)
            )
            self._start_next_task()

    @property
    def done(self):
        return self.task == len(self.workload)

    @property
    def decision(self):
        """(heights, source, target slot, remaining tasks), or None when complete."""
        if self.done:
            return None
        return (
            tuple(len(bins) for bins in self.stacks),
            self.source,
            self.target_slot,
            len(self.workload) - self.task,
        )

    def step(self, action):
        """Relocate the blocker and return seconds until the next decision or the end."""
        if self.done:
            raise RuntimeError("no_pending_decision")
        source, destination = self.stacks[self.source], self.stacks[action]
        if action == self.source or len(destination) == CAPACITY:
            raise ValueError("illegal_action")
        before = self.seconds
        self.seconds += int(
            relocation_seconds(
                len(source), len(destination), DISTANCE[self.source, action]
            )
        )
        destination.append(source.pop())
        self._advance_to_decision()
        return self.seconds - before


class HeightModel:
    """All height states of a fixed bin count, with exact finite-horizon evaluation.

    Targets return to their source stack, or to the best open stack with `free_return`.
    """

    def __init__(self, bins=27, *, free_return=False):
        self.bins = bins
        self.free_return = free_return
        self.heights = np.array(
            [
                h
                for h in product(range(CAPACITY + 1), repeat=STACKS)
                if sum(h) == bins
            ],
            dtype=np.int64,
        )
        code = self.heights @ (CAPACITY + 1) ** np.arange(STACKS)
        self._index = np.full((CAPACITY + 1) ** STACKS, -1, dtype=np.int64)
        self._index[code] = np.arange(len(code))
        # Randomized inventory fills a uniformly random subset of the 36 slots.
        slot_choices = np.array([comb(CAPACITY, k) for k in range(CAPACITY + 1)])
        self.initial_probability = slot_choices[self.heights].prod(axis=1) / comb(
            CAPACITY * STACKS, bins
        )
        self._finish = np.where(
            self.heights > 0,
            finish_seconds(self.heights, np.arange(STACKS)[None]),
            0,
        )
        self._travel = self.heights @ DISTANCE / bins
        self._stages = [self._stage(blockers) for blockers in range(1, CAPACITY)]
        if free_return:
            self._returns = [self._return_options(stack) for stack in range(STACKS)]

    def _return_options(self, source):
        """Next states and seconds for returning a target taken from the source top."""
        state = np.flatnonzero(self.heights[:, source] > 0)
        without_target = self.heights[state].copy()
        without_target[:, source] -= 1
        next_state = np.zeros((len(state), STACKS), dtype=np.int64)
        seconds = np.full((len(state), STACKS), np.inf)
        for stack in range(STACKS):
            open_rows = without_target[:, stack] < CAPACITY
            returned = without_target[open_rows].copy()
            seconds[open_rows, stack] = place_seconds(returned[:, stack], stack)
            returned[:, stack] += 1
            next_state[open_rows, stack] = self.state_index(returned)
        seconds += deliver_seconds(self.heights[state, source], source)[:, None]
        return state, next_state, seconds

    def exposed_target_seconds(self, next_task_seconds):
        """Seconds from above an exposed target to the end of the horizon."""
        if not self.free_return:
            return np.where(self.heights > 0, self._finish + next_task_seconds, 0.0)
        result = np.zeros((len(self.heights), STACKS))
        for source, (state, next_state, seconds) in enumerate(self._returns):
            following = next_task_seconds[next_state, np.arange(STACKS)]
            result[state, source] = (seconds + following).min(axis=1)
        return result

    def _stage(self, blockers):
        """Every (state, source) that still has this many blockers above its target."""
        state, source = np.nonzero(self.heights >= blockers + 1)
        heights = self.heights[state]
        rows = np.arange(len(state))
        source_height = heights[rows, source]
        decisions = Decisions(
            heights, source, source_height - 1 - blockers, np.zeros(len(state), int)
        )
        legal = legal_actions(decisions)
        next_state = np.zeros(legal.shape, dtype=np.int64)
        for action in range(STACKS):
            allowed = legal[:, action]
            moved = heights[allowed].copy()
            moved[np.arange(len(moved)), source[allowed]] -= 1
            moved[:, action] += 1
            next_state[allowed, action] = self._index[
                moved @ (CAPACITY + 1) ** np.arange(STACKS)
            ]
        seconds = np.where(
            legal,
            relocation_seconds(source_height[:, None], heights, DISTANCE[source]),
            np.inf,
        )
        return decisions, state, legal, next_state, seconds

    def task_backup(self, next_task_seconds, remaining_tasks, choose, *, discount=1.0):
        """Expected seconds from the start of a task, given those of the following task.

        Both arrays are indexed by [height state, stack below the robot].
        choose(decisions, action_seconds) returns the expected seconds of each decision.
        A discount below one shrinks every later decision's value, as DQN's target does.
        """
        from_target = self.exposed_target_seconds(next_task_seconds)
        total = from_target.sum(axis=1)
        for decisions, state, legal, next_state, seconds in self._stages:
            source = decisions.source
            action_seconds = seconds + from_target[next_state, source[:, None]]
            values = choose(
                decisions._replace(
                    remaining_tasks=np.full(len(state), remaining_tasks)
                ),
                action_seconds,
            )
            from_target = np.zeros_like(from_target)
            from_target[state, source] = discount * values
            total += from_target.sum(axis=1)
        return total[:, None] / self.bins + self._travel

    def task_values(self, choose, *, tasks=100, discount=1.0):
        """Yield expected remaining seconds with 1, 2, ... tasks left."""
        values = np.zeros((len(self.heights), STACKS))
        for remaining in range(1, tasks + 1):
            values = self.task_backup(values, remaining, choose, discount=discount)
            yield values

    def expected_seconds(self, choose, *, tasks=100):
        """Exact mean completion time over random inventories and uniform demand."""
        for values in self.task_values(choose, tasks=tasks):
            pass
        return float(self.initial_probability @ values[:, START_STACK])

    def state_index(self, heights):
        """Row of one height vector, matching the first axis of task values."""
        return self._index[np.dot(heights, (CAPACITY + 1) ** np.arange(STACKS))]


def optimal_choice(decisions, action_seconds):
    return action_seconds.min(axis=1)


def follow(policy):
    """Evaluate policy(decisions): one action index, or probabilities over nine actions."""

    def choose(decisions, action_seconds):
        choice = policy(decisions)
        if choice.ndim == 1:
            return action_seconds[np.arange(len(choice)), choice]
        possible = choice > 0
        return np.where(
            possible, choice * np.where(possible, action_seconds, 0), 0
        ).sum(axis=1)

    return choose


def _smallest(decisions, *keys):
    """Legal action with the smallest keys in priority order, then the lowest rank."""
    score = np.zeros(decisions.heights.shape)
    for key in keys:
        score = score * 100 + key
    score = score * 100 + np.arange(STACKS)
    return np.where(legal_actions(decisions), score, np.inf).argmin(axis=1)


def nearest(decisions):
    return _smallest(decisions, DISTANCE[decisions.source])


def emptiest(decisions):
    return _smallest(decisions, decisions.heights, DISTANCE[decisions.source])


def nearest_then_emptiest(decisions):
    return _smallest(decisions, DISTANCE[decisions.source], decisions.heights)


def nearest_then_fullest(decisions):
    return _smallest(
        decisions, DISTANCE[decisions.source], CAPACITY - decisions.heights
    )


def cheapest_relocation(decisions):
    """Minimize only this relocation: travel plus vertical motion, ignoring the future."""
    free = CAPACITY - decisions.heights
    return _smallest(
        decisions, DISTANCE[decisions.source] + free, DISTANCE[decisions.source]
    )


def uniform_random(decisions):
    legal = legal_actions(decisions)
    return legal / legal.sum(axis=1, keepdims=True)


RULES = {
    "random": uniform_random,
    "nearest": nearest,
    "emptiest": emptiest,
    "nearest_then_emptiest": nearest_then_emptiest,
    "nearest_then_fullest": nearest_then_fullest,
    "cheapest_relocation": cheapest_relocation,
}


class OptimalPolicy:
    """Lookup of the exact best action for every decision and remaining-task count.

    regret_gap holds, per decision, how many seconds the second-best action loses.
    With a discount below one, the policy is optimal for that objective instead; its
    true cost still comes from HeightModel.expected_seconds(follow(policy)).
    """

    def __init__(self, model, *, tasks=100, discount=1.0):
        self.model = model
        shape = (tasks + 1, CAPACITY, len(model.heights), STACKS)
        self._actions = np.zeros(shape, dtype=np.int8)
        self.regret_gap = np.full(shape, np.nan, dtype=np.float32)

        def record(decisions, action_seconds):
            blockers = _blockers(decisions)[0]
            remaining = decisions.remaining_tasks[0]
            state = model.state_index(decisions.heights)
            where = (remaining, blockers, state, decisions.source)
            self._actions[where] = action_seconds.argmin(axis=1)
            best_two = np.partition(action_seconds, 1, axis=1)[:, :2]
            self.regret_gap[where] = best_two[:, 1] - best_two[:, 0]
            return best_two[:, 0]

        for values in model.task_values(record, tasks=tasks, discount=discount):
            pass
        self.objective_seconds = float(
            model.initial_probability @ values[:, START_STACK]
        )

    def _where(self, decisions):
        return (
            decisions.remaining_tasks,
            _blockers(decisions),
            self.model.state_index(decisions.heights),
            decisions.source,
        )

    def __call__(self, decisions):
        return self._actions[self._where(decisions)].astype(np.int64)

    def gaps(self, decisions):
        return self.regret_gap[self._where(decisions)]


def _blockers(decisions):
    source_height = decisions.heights[np.arange(len(decisions.source)), decisions.source]
    return source_height - 1 - decisions.target_slot
