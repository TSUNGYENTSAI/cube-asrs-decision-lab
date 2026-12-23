"""Order streams for operating-day studies: release times and demand processes."""

import math
import random

from asrs.scenarios.controlled import HOT

BINS = 27
FAMILY_SIZE = 3
STAY_IN_FAMILY = 0.8


def batch_orders(requests):
    """Every order is known before the day starts."""
    return [{"bin": bin_id, "release_ms": 0} for bin_id in requests]


def online_orders(requests, *, seed, mean_interval_seconds):
    """The same requests, released by a Poisson process rounded to whole seconds."""
    rng = random.Random(f"release:{seed}")
    clock, orders = 0.0, []
    for bin_id in requests:
        orders.append({"bin": bin_id, "release_ms": int(clock) * 1000})
        clock -= mean_interval_seconds * math.log(1 - rng.random())
    return orders


def demand_transition(demand, *, bins=BINS, popular=HOT):
    """True request-to-request probabilities over the bins of each demand process.

    uniform  every bin is equally likely, independent of the past.
    hotspot  80% of requests fall on six popular bins, as in scenarios/randomized.py.
    family   items of one three-bin family are ordered together: with probability 0.8 the
             next request stays in the family. Every bin is equally popular in the long run.
    """
    if demand == "uniform":
        return [[1 / bins] * bins for _ in range(bins)]
    if demand == "hotspot":
        row = [
            0.8 / len(popular) if f"B{b:02}" in popular else 0.2 / (bins - len(popular))
            for b in range(bins)
        ]
        return [row] * bins
    if demand == "family":
        # An incomplete last family joins the one before it.
        family = [min(b, bins - bins % FAMILY_SIZE - 1) // FAMILY_SIZE for b in range(bins)]
        jump = (1 - STAY_IN_FAMILY) / bins
        return [
            [
                jump + STAY_IN_FAMILY / family.count(family[a]) * (family[a] == family[b])
                for b in range(bins)
            ]
            for a in range(bins)
        ]
    raise ValueError(f"unknown_demand: {demand}")


def sample_requests(transition, count, *, seed):
    """A stream drawn from a demand process; used for histories and family workloads."""
    rng = random.Random(f"requests:{seed}")
    bins = range(len(transition))
    numbers = [rng.randrange(len(transition))]
    while len(numbers) < count:
        numbers += rng.choices(bins, weights=transition[numbers[-1]])
    return [f"B{number:02}" for number in numbers]
