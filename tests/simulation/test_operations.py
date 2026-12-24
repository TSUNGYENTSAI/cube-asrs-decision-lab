"""Operating days: the same physics as Persistent Tasks, plus order and return decisions."""

import numpy as np
import pytest

from asrs.scenarios.orders import (
    batch_orders,
    demand_transition,
    online_orders,
    sample_requests,
)
from asrs.scenarios.randomized import resolve_scenario
from asrs.simulation.domain import Rejected
from asrs.simulation.operations import run_operation
from asrs.strategies.operations import RulePolicy
from asrs.strategies.relocation import Emptiest, Nearest
from asrs.training.environment import run_strategy


def case(seed, occupancy=27, tasks=30):
    return resolve_scenario(
        inventory_seed=seed, demand_seed=seed, occupancy=occupancy, tasks=tasks
    )


@pytest.mark.parametrize("occupancy", (18, 27, 31))
@pytest.mark.parametrize(
    "rule,strategy", (("nearest", Nearest), ("emptiest", Emptiest))
)
def test_historical_settings_match_persistent_tasks(occupancy, rule, strategy):
    for seed in range(3):
        c = case(seed, occupancy)
        expected = run_strategy(c["scenario"], c["workload"], strategy())
        result = run_operation(
            c["scenario"], batch_orders(c["workload"]), RulePolicy("fifo", rule)
        )
        assert result["completion_ms"] == expected["summary"]["completion_ms"]
        assert [row["finished_ms"] for row in result["rows"]] == [
            task["end_t"] for task in expected["tasks"]
        ]


class Recorder(RulePolicy):
    """Baseline rules that keep every view they were shown."""

    def __init__(self):
        super().__init__()
        self.views = []
        order, relocate, place = self.next_order, self.relocate, self.place

        def keep(kind, rule):
            def decide(view, *details):
                self.views.append((kind, view))
                return rule(view, *details)

            return decide

        self.next_order = keep("order", order)
        self.relocate = keep("relocate", relocate)
        self.place = keep("place", place)


def test_views_never_show_hidden_or_unreleased_orders():
    c = case(1)
    policy = Recorder()
    run_operation(c["scenario"], batch_orders(c["workload"]), policy, visible=1)
    for kind, view in policy.views:
        assert len(view.waiting) == (kind == "order")

    policy = Recorder()
    orders = online_orders(c["workload"], seed=1, mean_interval_seconds=60)
    run_operation(c["scenario"], orders, policy)
    for _, view in policy.views:
        assert all(order.released <= view.now for order in view.waiting)


def test_changing_views_does_not_change_the_day():
    c = case(2)

    class Vandal(RulePolicy):
        def __init__(self):
            super().__init__()
            place = self.place

            def vandalize(view, source, target):
                choice = place(view, source, target)
                view.stacks.clear()
                return choice

            self.place = vandalize

    orders = batch_orders(c["workload"])
    assert (
        run_operation(c["scenario"], orders, Vandal())["completion_ms"]
        == run_operation(c["scenario"], orders, RulePolicy())["completion_ms"]
    )


def test_online_orders_wait_for_release_and_every_bin_survives():
    c = case(3)
    orders = online_orders(c["workload"], seed=3, mean_interval_seconds=90)
    result = run_operation(
        c["scenario"], orders, RulePolicy("cheapest", "nearest", "cheapest")
    )
    assert sorted(row["order"] for row in result["rows"]) == list(range(len(orders)))
    for row in result["rows"]:
        assert row["release_ms"] <= row["start_ms"] < row["delivered_ms"]
        assert row["delivered_ms"] < row["finished_ms"]
    stored = [b for bins in result["final_stacks"].values() for b in bins]
    initial = [b for s in c["scenario"]["stacks"].values() for b in s["bins"]]
    assert sorted(stored) == sorted(initial)
    again = run_operation(
        c["scenario"], orders, RulePolicy("cheapest", "nearest", "cheapest")
    )
    assert again["digest"] == result["digest"]


def test_illegal_choices_stop_the_day():
    c = case(4)
    orders = batch_orders(c["workload"])
    full = RulePolicy()
    full.next_order = lambda view: len(view.waiting)
    with pytest.raises(Rejected, match="order_not_waiting"):
        run_operation(c["scenario"], orders, full)
    buried = RulePolicy()
    buried.relocate = lambda view, source, target: source
    with pytest.raises(Rejected):
        run_operation(c["scenario"], orders, buried)
    with pytest.raises(Rejected, match="release_order"):
        run_operation(
            c["scenario"],
            [{**orders[0], "release_ms": 5000}, orders[1]],
            RulePolicy(),
        )
    with pytest.raises(Rejected, match="visible"):
        run_operation(c["scenario"], orders, RulePolicy(), visible=0)


def test_demand_processes_are_what_they_claim():
    for demand in ("uniform", "hotspot", "family"):
        transition = np.array(demand_transition(demand))
        assert np.allclose(transition.sum(axis=1), 1)
    family = np.array(demand_transition("family"))
    assert np.allclose(family.sum(axis=0), 1)  # Equal long-run popularity.
    assert np.isclose(family[0, :3].sum(), 0.8 + 0.2 * 3 / 27)
    for bins in (18, 31):
        other = np.array(demand_transition("family", bins=bins))
        assert np.allclose(other.sum(axis=0), 1) and np.allclose(other.sum(axis=1), 1)

    generated = [
        request
        for seed in range(200)
        for request in resolve_scenario(
            inventory_seed=seed, demand_seed=seed, demand="hotspot"
        )["workload"]
    ]
    seen = np.bincount([int(b[1:]) for b in generated], minlength=27) / len(generated)
    assert np.abs(seen - demand_transition("hotspot")[0]).max() < 0.01
    assert sample_requests(family.tolist(), 50, seed=1) == sample_requests(
        family.tolist(), 50, seed=1
    )
