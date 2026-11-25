#!/usr/bin/env python3
"""Reproduce baseline parity and profiles; generated inputs/actions live in output."""

import argparse
import json
import time
from pathlib import Path

from asrs.scenarios.controlled import resolve_case
from asrs.simulation.domain import digest
from asrs.simulation.persistent import make_spec, run_trajectory, runtime_info
from asrs.strategies.relocation import POLICIES, create_strategy
from asrs.training.environment import RelocationEnvironment, replay_actions


def check(label, resolved, policy, output):
    scenario, workload = resolved["scenario"], resolved["workload"]
    canonical, trace = run_trajectory(
        make_spec(scenario=scenario, workload=workload, policy=policy), trace=True
    )
    decisions = [r for r in trace["records"] if r["kind"] == "decision"]
    adapter = create_strategy(policy)
    env = RelocationEnvironment(adapter.id)
    started = time.perf_counter()
    t = env.reset(scenario, workload)
    steps, step_seconds = 0, 0
    while t.context:
        c = t.context
        action = adapter(c)
        expected = decisions[steps]
        assert (c.time_ms, c.revision, action) == (
            expected["t"],
            expected["observation_revision"],
            expected["proposal"],
        )
        legal = {x["stack"] for x in expected["candidates"]}
        assert set(c.legal_candidates) == legal
        assert c.legal_mask == tuple(s in legal for s in c.action_ids)
        tick = time.perf_counter()
        t = env.step(action)
        step_seconds += time.perf_counter() - tick
        steps += 1
    wall_seconds = time.perf_counter() - started
    result = env.result
    assert t.outcome == "completed" and result["summary"]["completed"] == len(workload)
    assert (
        result["tasks"] == canonical["tasks"]
        and result["summary"] == canonical["summary"]
    )
    assert result["digests"] == canonical["digests"]
    assert result["final_state"] == trace["records"][-1]["snapshot"]
    assert steps == len(decisions)
    ledger = result["ledger"]
    assert (
        ledger["prefix_ms"]
        + sum(ledger["decision_interval_ms"])
        + ledger["terminal_tail_ms"]
        == canonical["summary"]["completion_ms"]
    )
    assert replay_actions(result)["digests"] == result["digests"]
    stem = f"{label}-{policy}"
    for suffix, value in [
        ("episode", result),
        ("canonical", canonical),
        ("resolved", resolved),
    ]:
        (output / f"{stem}-{suffix}.json").write_text(
            json.dumps(value, indent=2) + "\n"
        )
    row = {
        "scenario": label,
        "policy": policy,
        "tasks": len(workload),
        "scenario_hash": digest(scenario),
        "workload_hash": digest(workload),
        "completion_ms": result["summary"]["completion_ms"],
        "relocations": steps,
        "digests": result["digests"],
        "exact_parity": True,
        "recorded_action_replay": True,
        "ledger": ledger,
        "profile": {
            "full_trace": False,
            "step_seconds": step_seconds,
            "steps_per_second": steps / step_seconds if step_seconds else None,
            "episode_wall_seconds": wall_seconds,
        },
    }
    print(
        f"{label} {policy}: {row['completion_ms']} ms, {steps} decisions, exact parity",
        flush=True,
    )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", choices=["controlled", "all"], default="all")
    parser.add_argument("--output", type=Path, default=Path("artifacts/environment"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {
        "schema": "asrs-environment-evidence-v1",
        "runtime": runtime_info(),
        "metric": "Persistent trajectory completion_ms; full trajectory is the replicate",
        "controlled": [],
        "randomized": [],
    }
    for case in ("Reference", "O50", "Skew"):
        for seed in (0, 1, 7):
            resolved = resolve_case(case, seed)
            for policy in POLICIES:
                report["controlled"].append(
                    check(f"{case}-d{seed}", resolved, policy, args.output)
                )
    if args.scenarios == "all":
        from asrs.scenarios.randomized import resolve_scenario

        for occupancy, demand, inventory_seed, demand_seed in (
            ("O50", "uniform", 0, 0),
            ("Reference", "uniform", 1, 7),
            ("Reference", "hotspot", 7, 1),
            ("O86", "uniform", 19, 23),
        ):
            resolved = resolve_scenario(
                inventory_seed=inventory_seed,
                demand_seed=demand_seed,
                occupancy=occupancy,
                demand=demand,
            )
            label = f"{occupancy}-{demand}-i{inventory_seed}-d{demand_seed}"
            for policy in POLICIES:
                report["randomized"].append(check(label, resolved, policy, args.output))
    paired = []
    for group in ("controlled", "randomized"):
        rows = report[group]
        for a, b in zip(rows[::2], rows[1::2]):
            assert (
                a["scenario_hash"] == b["scenario_hash"]
                and a["workload_hash"] == b["workload_hash"]
            )
            paired.append(
                {
                    "scenario_group": group,
                    "scenario": a["scenario"],
                    "emptiest_minus_nearest_ms": b["completion_ms"]
                    - a["completion_ms"],
                }
            )
    report["paired"] = paired
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Saved {args.output / 'report.json'}", flush=True)


if __name__ == "__main__":
    main()
