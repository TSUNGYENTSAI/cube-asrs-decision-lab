"""Two ways to use a demand belief: a one-line rule, and sampled lookahead.

Both choose among the same legal options as the rules in strategies/operations.py and use
the same belief objects. Neither sees more than its belief and the view.
"""

import numpy as np

from asrs.simulation.motion import (
    CAPACITY,
    DISTANCE,
    STACKS,
    deliver_seconds,
    place_seconds,
    relocation_seconds,
)
from asrs.strategies.operations import cheapest_order, first_in_first_out

_HEIGHTS = np.arange(CAPACITY + 1)[:, None]
_DELIVER = deliver_seconds(_HEIGHTS, np.arange(STACKS)[None])
_PLACE = place_seconds(_HEIGHTS[:-1], np.arange(STACKS)[None])
_TYPICAL_DIG = relocation_seconds(_HEIGHTS[:, 0], 2, 1)
_RELOCATE = relocation_seconds(
    _HEIGHTS[:, :, None], np.arange(CAPACITY)[None, :, None], np.arange(5)[None, None]
)
# Digging seconds for a target at slot l of a stack with h bins, before travel and pickup.
_DIG_TO_SLOT = np.array(
    [
        [_TYPICAL_DIG[slot + 2 : height + 1].sum() for slot in range(CAPACITY)]
        for height in range(CAPACITY + 1)
    ]
)


class YardBatch:
    """Many copies of one yard, advanced together by simple rules.

    Blockers go to the nearest open stack and targets to the cheapest one.
    """

    def __init__(self, stacks, robot, copies):
        cells = np.full((STACKS, CAPACITY), -1)
        for rank, bins in enumerate(stacks):
            cells[rank, : len(bins)] = bins
        self.cells = np.repeat(cells[None], copies, axis=0)
        self.heights = np.repeat(
            np.array([len(bins) for bins in stacks])[None], copies, axis=0
        )
        self.stack = np.zeros((copies, 27), dtype=np.int64)
        self.slot = np.zeros((copies, 27), dtype=np.int64)
        for rank, bins in enumerate(stacks):
            for slot, number in enumerate(bins):
                self.stack[:, number] = rank
                self.slot[:, number] = slot
        self.robot = np.full(copies, robot)
        self.seconds = np.zeros(copies)
        self.rows = np.arange(copies)

    def put(self, rows, bins, stacks):
        heights = self.heights[rows, stacks]
        self.cells[rows, stacks, heights] = bins
        self.stack[rows, bins] = stacks
        self.slot[rows, bins] = heights
        self.heights[rows, stacks] = heights + 1

    def relocate(self, rows, sources, destinations):
        source_heights = self.heights[rows, sources]
        bins = self.cells[rows, sources, source_heights - 1]
        self.seconds[rows] += _RELOCATE[
            source_heights,
            self.heights[rows, destinations],
            DISTANCE[sources, destinations],
        ]
        self.heights[rows, sources] = source_heights - 1
        self.put(rows, bins, destinations)

    def deliver(self, targets):
        """Dig out each row's target from above its stack and take it away."""
        sources = self.stack[self.rows, targets]
        slots = self.slot[self.rows, targets]
        while True:
            rows = np.flatnonzero(self.heights[self.rows, sources] > slots + 1)
            if not len(rows):
                break
            origin = sources[rows]
            score = DISTANCE[origin] + 100 * (self.heights[rows] == CAPACITY)
            score[np.arange(len(rows)), origin] = 100
            self.relocate(rows, origin, score.argmin(axis=1))
        self.seconds += _DELIVER[slots + 1, sources]
        self.heights[self.rows, sources] -= 1

    def place(self, targets, stacks=None):
        if stacks is None:
            open_height = np.minimum(self.heights, CAPACITY - 1)
            seconds = _PLACE[open_height, np.arange(STACKS)]
            stacks = (seconds + 1000 * (self.heights == CAPACITY)).argmin(axis=1)
        self.seconds += _PLACE[self.heights[self.rows, stacks], stacks]
        self.put(self.rows, targets, stacks)
        self.robot = stacks

    def travel(self, targets):
        self.seconds += DISTANCE[self.robot, self.stack[self.rows, targets]]

    def serve(self, targets, *, free_return=True):
        origin = None if free_return else self.stack[self.rows, targets]
        self.travel(targets)
        self.deliver(targets)
        self.place(targets, origin)

    def cheapest_targets(self, orders_left):
        """The bin with the lowest service estimate among each row's open orders."""
        heights = np.take_along_axis(self.heights, self.stack, axis=1)
        estimate = (
            DISTANCE[self.robot[:, None], self.stack]
            + _DIG_TO_SLOT[heights, self.slot]
            + _DELIVER[self.slot + 1, self.stack]
        )
        return np.where(orders_left > 0, estimate, np.inf).argmin(axis=1)


class VisitAwarePolicy:
    """Rule: immediate seconds plus the expected price of where a bin ends up.

    Covering a stack costs one typical dig per expected visit to the bins below. The moved
    bin itself costs its own retrieval from the new position per expected visit.
    """

    def __init__(self, belief, *, horizon, samples=64, seed=0, sequencing="fifo"):
        self.id = f"visit_aware[{belief.name}]"
        self.belief, self.horizon, self.samples = belief, horizon, samples
        self.rng = np.random.default_rng(seed)
        self.next_order = {"fifo": first_in_first_out, "cheapest": cheapest_order}[
            sequencing
        ]

    def _future_price(self, view, moved):
        futures = self.belief.sample(
            view.history, self.samples, self.horizon, self.rng
        )
        visits = np.bincount(futures.ravel(), minlength=27) / self.samples
        price = np.full(STACKS, np.inf)
        for rank, bins in enumerate(view.stacks):
            if len(bins) < CAPACITY:
                covered = sum(visits[number] for number in bins)
                price[rank] = (
                    _TYPICAL_DIG[len(bins) + 1] * covered
                    + _DELIVER[len(bins) + 1, rank] * visits[moved]
                )
        return price

    def relocate(self, view, source, target):
        price = self._future_price(view, view.stacks[source][-1])
        price[source] = np.inf
        heights = [min(len(bins), CAPACITY - 1) for bins in view.stacks]
        now = _RELOCATE[len(view.stacks[source]), heights, DISTANCE[source]]
        return int((now + price).argmin())

    def place(self, view, source, target):
        heights = [min(len(bins), CAPACITY - 1) for bins in view.stacks]
        now = _PLACE[heights, np.arange(STACKS)]
        return int((now + self._future_price(view, target)).argmin())


ALL_DECISIONS = frozenset({"order", "relocate", "place"})


class RolloutPlanner:
    """Try each option on the same sampled futures and keep the cheapest one.

    `controls` lists the decisions it plans; the others keep first-in-first-out, Nearest
    and return-to-source, both when acting and inside the simulated futures. Every visible
    order is served in every future, cheapest first if the planner controls the order. If
    fewer than `horizon` orders are visible, the belief supplies the rest.

    objective "finish" minimizes the time to finish the horizon; "waiting" minimizes the
    sum of finishing times, so work that releases many orders early comes first.
    """

    def __init__(
        self,
        belief,
        *,
        horizon,
        samples,
        seed=0,
        controls=ALL_DECISIONS,
        objective="finish",
        shortlist=8,
    ):
        self.id = f"rollout[{belief.name}]:{'+'.join(sorted(controls))}:{objective}"
        self.belief, self.horizon, self.samples = belief, horizon, samples
        self.rng = np.random.default_rng(seed)
        self.controls, self.objective = controls, objective
        self.shortlist = shortlist

    def next_order(self, view):
        first_position = {}
        for position, order in enumerate(view.waiting):
            first_position.setdefault(order.bin, position)
        if "order" not in self.controls or len(first_position) == 1:
            return 0
        bins = self._shortlist(view, list(first_position))
        yards, copies = self._yards(view, view.robot, len(bins), waiting_taken=1)
        targets = np.repeat(bins, copies)
        yards.serve(targets, free_return="place" in self.controls)
        cost = self._future_cost(yards, view, len(bins), started=targets)
        return first_position[int(bins[cost.argmin()])]

    def relocate(self, view, source, target):
        options = self._open(view, excluded=source)
        if "relocate" not in self.controls:
            return int(options[DISTANCE[source, options].argmin()])
        yards, copies = self._yards(view, source, len(options))
        yards.relocate(
            yards.rows, np.full(len(yards.rows), source), np.repeat(options, copies)
        )
        targets = np.full(len(yards.rows), target)
        yards.deliver(targets)
        yards.place(
            targets,
            None if "place" in self.controls else np.full(len(targets), source),
        )
        return int(options[self._future_cost(yards, view, len(options)).argmin()])

    def place(self, view, source, target):
        if "place" not in self.controls:
            return source
        options = self._open(view)
        yards, copies = self._yards(view, source, len(options))
        yards.place(np.full(len(yards.rows), target), np.repeat(options, copies))
        return int(options[self._future_cost(yards, view, len(options)).argmin()])

    @staticmethod
    def _open(view, excluded=None):
        return np.array(
            [
                rank
                for rank, bins in enumerate(view.stacks)
                if rank != excluded and len(bins) < CAPACITY
            ]
        )

    def _shortlist(self, view, bins):
        if len(bins) <= self.shortlist:
            return np.array(bins)
        estimate = YardBatch(view.stacks, view.robot, 1)
        open_orders = np.zeros((1, 27))
        open_orders[0, bins] = 1
        chosen = []
        while len(chosen) < self.shortlist:
            chosen.append(int(estimate.cheapest_targets(open_orders)[0]))
            open_orders[0, chosen[-1]] = 0
        return np.array(chosen)

    def _yards(self, view, robot, options, waiting_taken=0):
        # A fully known future is identical in every sample, so one copy is enough.
        known = len(view.waiting) - waiting_taken
        copies = 1 if known >= self.horizon else self.samples
        return YardBatch(view.stacks, robot, options * copies), copies

    def _future_cost(self, yards, view, options, started=None):
        """Mean cost per option over the rest of the horizon, on common futures."""
        visible = [order.bin for order in view.waiting]
        left = np.tile(np.bincount(visible, minlength=27), (len(yards.rows), 1))
        if started is not None:
            left[yards.rows, started] -= 1
        known = int(left[0].sum())
        free_return = "place" in self.controls
        total = yards.seconds.copy()
        for step in range(known):
            if "order" in self.controls:
                targets = yards.cheapest_targets(left)
                left[yards.rows, targets] -= 1
            else:
                targets = np.full(len(yards.rows), visible[step])
            yards.serve(targets, free_return=free_return)
            total += yards.seconds
        if known < self.horizon:
            copies = len(yards.rows) // options
            futures = self.belief.sample(
                [*view.history, *visible], copies, self.horizon - known, self.rng
            )
            for sampled in futures.T:
                yards.serve(np.tile(sampled, options), free_return=free_return)
                total += yards.seconds
        cost = yards.seconds if self.objective == "finish" else total
        return cost.reshape(options, -1).mean(axis=1)
