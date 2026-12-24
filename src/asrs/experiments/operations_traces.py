"""Re-run one representative studied day with full motion traces for visualization.

The day is chosen by a rule, never by looking for the most flattering one: among the
studied cases, the one whose savings across the shown policies are closest to the average.
"""

import json
from pathlib import Path

import torch

from asrs.experiments.operations_study import (
    build_policy,
    day_metrics,
    expand_arms,
    resolve_case,
)
from asrs.simulation.domain import Rejected
from asrs.simulation.operations import check_motion, run_operation
from asrs.storage import publish_json
from asrs.strategies.operations import RulePolicy

SCHEMA = "asrs-operation-trace-v1"


def representative_case(rows, arms):
    """Case with the smallest squared distance to the mean makespans of these arms."""
    seconds = {
        arm: {row["case"]: row["makespan"] for row in rows if row["arm"] == arm}
        for arm in arms
    }
    means = {arm: sum(days.values()) / len(days) for arm, days in seconds.items()}
    return min(
        seconds[arms[0]],
        key=lambda case: (sum((seconds[a][case] - means[a]) ** 2 for a in arms), case),
    )


def export_traces(study, output, *, name, condition, policies):
    """Write one JSON per policy for the representative day of a finished study."""
    study = Path(study)
    config = json.loads((study / "config.json").read_text())["config"]
    rows = json.loads((study / "rows.json").read_text())
    arms = {arm["id"]: arm for arm in expand_arms(config)}
    shown = [f"{condition}/{policy}" for policy in policies]
    case = representative_case(rows, shown)
    recorded = {row["arm"]: row for row in rows if row["case"] == case}
    torch.set_num_threads(1)
    index = {
        "schema": SCHEMA,
        "name": name,
        "study": study.name,
        "case_index": config["start"] + case,
        "split": config["split"],
        "selection": "closest to the mean makespans of the shown policies",
        "days": [],
    }
    for arm_id in shown:
        arm = arms[arm_id]
        scenario, orders = resolve_case(
            config["split"], config["start"] + case, arm["condition"]
        )
        policy = build_policy(arm["policy"], arm["condition"], orders, case, config["planner"])
        result, trace = run_operation(
            scenario,
            orders,
            policy,
            visible=arm["condition"].get("visible"),
            trace=True,
        )
        if result["digest"] != recorded[arm_id]["digest"]:
            raise ValueError(f"trace_differs_from_study: {arm_id}")
        check_motion({**result, **trace})
        file = f"{name}/{arm['policy']['id'].replace(':', '-')}.json"
        publish_json(
            Path(output) / file, {"schema": SCHEMA, "arm": arm, **result, **trace}
        )
        index["days"].append({"arm": arm_id, "file": file, **day_metrics(result)})
    publish_json(Path(output) / name / "index.json", index)
    return index


class ReturnElsewhereOnce(RulePolicy):
    """Return every target to the cheapest stack, except for one chosen order."""

    def __init__(self, order=None, stack=None):
        super().__init__("fifo", "nearest", "cheapest")
        self.id += "" if order is None else f":order{order}->S{stack}"
        cheapest = self.place

        def place(view, source, target):
            if len(view.history) - 1 == order:
                return stack
            return cheapest(view, source, target)

        self.place = place


def covering_moments(scenario, orders):
    """Orders whose cheapest return lands on the bin that the next order needs."""
    result = run_operation(scenario, orders, ReturnElsewhereOnce())
    rows = result["rows"]
    return [
        now["order"]
        for now, following in zip(rows, rows[1:])
        if now["returned_to"] == following["source"] and now["bin"] != following["bin"]
    ]


def one_return_changed(scenario, orders, order, *, trace=False):
    """The same day until `order`, returned to the cheapest or to the best other stack.

    Both versions stop after the next order. `extra_now` is the added time of the longer
    return; `saved_after_next` is the net gain once the next order is finished.
    """
    day = orders[: order + 2]
    cheapest = run_operation(scenario, day, ReturnElsewhereOnce(), trace=trace)
    base = cheapest[0] if trace else cheapest
    options = []
    for stack in range(9):
        if f"S{stack}" == base["rows"][order]["returned_to"]:
            continue
        try:
            other = run_operation(
                scenario, day, ReturnElsewhereOnce(order, stack), trace=trace
            )
        except Rejected:  # The stack is full.
            continue
        options.append((other[0] if trace else other, other))
    result, other = min(options, key=lambda option: option[0]["completion_ms"])
    summary = {
        "order": order,
        "blockers": [base["rows"][order]["blockers"]]
        + [run["rows"][order + 1]["blockers"] for run in (base, result)],
        "extra_now": (
            result["rows"][order]["finished_ms"] - base["rows"][order]["finished_ms"]
        )
        / 1000,
        "saved_after_next": (base["completion_ms"] - result["completion_ms"]) / 1000,
    }
    return (summary, cheapest, other) if trace else summary


class SwapOnce(RulePolicy):
    """First in, first out, except that one order lets the following order go first."""

    def __init__(self, order=None):
        super().__init__("fifo", "nearest", "cheapest")
        self.id += "" if order is None else f":order{order + 1}-before-{order}"
        self.next_order = lambda view: int(len(view.history) == order)


def orders_under_the_next(scenario, orders):
    """Orders whose bin lies under the bin that the following order needs."""
    result, trace = run_operation(scenario, orders, SwapOnce(), trace=True)
    moved = [
        (motion["start"], motion["bin"])
        for motion in trace["intervals"]
        if motion["phase"] == "Grip" and motion["purpose"] == "blocker"
    ]
    rows = result["rows"]
    return [
        now["order"]
        for now, following in zip(rows, rows[1:])
        if any(
            bin_id == following["bin"] and now["start_ms"] <= start < now["finished_ms"]
            for start, bin_id in moved
        )
    ]


def one_pair_swapped(scenario, orders, order, *, trace=False):
    """The same day until `order`; then that order and the next in either sequence.

    Both versions serve the same orders, so `saved` compares equal work.
    """
    day = orders[: order + 2]
    first_in = run_operation(scenario, day, SwapOnce(), trace=trace)
    swapped = run_operation(scenario, day, SwapOnce(order), trace=trace)
    base, other = (first_in[0], swapped[0]) if trace else (first_in, swapped)
    summary = {
        "order": order,
        "blockers_first_in_first_out": [r["blockers"] for r in base["rows"][order:]],
        "blockers_swapped": [r["blockers"] for r in other["rows"][order:]],
        "saved": (base["completion_ms"] - other["completion_ms"]) / 1000,
    }
    return (summary, first_in, swapped) if trace else summary


def write_moment(output, name, runs, report):
    """Write both versions of one changed decision for a close-up."""
    for run, (result, trace) in runs.items():
        check_motion({**result, **trace})
        publish_json(
            Path(output) / name / f"{run}.json",
            {"schema": SCHEMA, **result, **trace},
        )
    report = {"schema": SCHEMA, **report}
    publish_json(Path(output) / name / "index.json", report)
    return report


def export_moment(output, *, split, index, order):
    """One target returned to the cheapest or to the best other stack."""
    scenario, orders = resolve_case(split, index, {"demand": "uniform"})
    summary, cheapest, other = one_return_changed(scenario, orders, order, trace=True)
    return write_moment(
        output,
        "return-moment",
        {"cheapest": cheapest, "farther": other},
        {
            "case_index": index,
            "split": split,
            "selection": "earliest case that equals the median cost and net gain of all "
            "returns that cover the next order, where the change leaves nothing to dig",
            **summary,
        },
    )


def export_sequence_moment(output, *, split, index, order):
    """Two orders of one stack, the lower or the upper bin first."""
    scenario, orders = resolve_case(split, index, {"demand": "uniform"})
    summary, first_in, swapped = one_pair_swapped(scenario, orders, order, trace=True)
    return write_moment(
        output,
        "sequence-moment",
        {"first-in-first-out": first_in, "upper-bin-first": swapped},
        {
            "case_index": index,
            "split": split,
            "selection": "earliest case that equals the median gain of all orders that "
            "have only the next order's bin on top, where the swap leaves nothing to dig",
            **summary,
        },
    )
