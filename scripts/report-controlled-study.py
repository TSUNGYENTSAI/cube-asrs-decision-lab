"""Render the saved native matrix; never rerun or alter research observations."""

import argparse
import json
from collections import Counter
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("matrix", type=Path)
parser.add_argument(
    "--output", type=Path, default=Path("artifacts/controlled/report.md")
)
args = parser.parse_args()
from asrs.experiments.persistent import read_study

m = read_study(args.matrix.stem, args.matrix.parent.parent)
a = m["analysis"]
cases = m["plan"]["cases"]
planned_pairs = sum(
    entry["study"]["summary"]["planned_pairs"] for entry in m["studies"]
)


def seconds(v):
    return f"{v / 1000:+.3f}" if v is not None else "unavailable"


def interval(v):
    return " / ".join(seconds(x) for x in v) if v else "insufficient n"


lines = [
    "# Controlled sensitivity results",
    "",
    f"Native matrix: `{m['experiment_id']}`; digest `{m['artifact_digest']}`.",
    "",
    "Geometry, timing, one robot/WS and return-to-source-at-task-start remain fixed. Reference is balanced (3 bins per stack), distinct from the uneven original fixture. The planned seeds share exact external draw ranks across cases and exact resolved requests within each policy pair. Occupancy estimates inventory-regime performance at fixed requests, with different per-bin coverage.",
    "",
    f"Planned trajectories: {m['summary']['planned_trajectories']}; eligible policy pairs: {m['summary']['valid_pairs']}/{planned_pairs}; outcomes: `{m['summary']['outcomes']}`.",
    f"Creation-time deterministic replay checks: `{dict(Counter(v['status'] for v in a['verification']))}`. Reference/H500 exact task-metric and inventory prefixes: {sum(p['metrics_inventory_match'] for p in a['prefix_checks'])}/{len(a['prefix_checks'])}. Historical eligibility and replay availability remain distinct.",
    "",
    f"Δ = Emptiest − Nearest. Positive values favor Nearest. Intervals are conditional 95% percentile bootstrap intervals from {m['plan']['bootstrap_resamples']:,} whole-seed block resamples, fixed seed {m['plan']['bootstrap_seed']}; all cross-case contrasts use the same sampled seed indices. Tasks are correlated diagnostics, never independent replicates.",
    "",
    "| Case | n | Mean total Δ (s) | Mean Δ / request (s) | 95% CI / request (s) | Mean relative Δ (%) |",
    "| --- | ---: | ---: | ---: | --- | ---: |",
]
for c in cases:
    relative = a["relative_percent"][c]["mean"]
    relative_text = "unavailable" if relative is None else f"{relative:+.2f}"
    v = a["effects_ms"][c]
    p = a["per_request_ms"][c]
    lines.append(
        f"| {c} | {v['n']} | {seconds(v['mean'])} | {seconds(p['mean'])} | {interval(p['ci95'])} | {relative_text} |"
    )
lines += [
    "",
    "## Matched-seed sensitivity against shared Reference",
    "",
    "Reference appears once. Occupancy and demand contrasts use total trajectory effects; H500 compares per-request effects. Task counts come from each saved study.",
    "",
    "| Case − Reference | n | Mean contrast (s) | 95% CI (s) | Unit |",
    "| --- | ---: | ---: | --- | --- |",
]
for c, v in a["sensitivity"].items():
    lines.append(
        f"| {c} | {v['n']} | {seconds(v['mean'])} | {interval(v['ci95'])} | {'per request' if c == 'H500' else 'trajectory total'} |"
    )
lines += [
    "",
    "## Horizon windows",
    "",
    "| H500 window | n | Mean Δ / request (s) | 95% CI (s) |",
    "| --- | ---: | ---: | --- |",
]
for w, v in a["windows_per_request_ms"].get("H500", {}).items():
    lines.append(f"| {w} | {v['n']} | {seconds(v['mean'])} | {interval(v['ci95'])} |")
lines += [
    "",
    "## Every seed effect",
    "",
    "| Seed | " + " | ".join(f"{case} Δ (s)" for case in cases) + " |",
    "| ---: | " + " | ".join("---:" for _ in cases) + " |",
]
for seed in m["plan"]["seeds"]:
    values = [
        next(p["delta_ms"] for p in e["study"]["pairs"] if p["seed"] == seed)
        for e in m["studies"]
    ]
    lines.append(
        "| " + str(seed) + " | " + " | ".join(seconds(v) for v in values) + " |"
    )
lines += [
    "",
    "## Protective stops and profiling",
    "",
    f"Shared controls: `{m['stops']}`. Limits are safety controls, not treatment performance targets. Common simulated horizon is three times the maximum measured case/policy duration; wall guard is ten times the maximum traced replay wall duration (minimum five seconds). Profiles use the actual case fixtures and resolved workloads before freezing controls.",
    "",
    "| Case | Policy | Headless wall (s) | Profile traced wall (s) | Peak Python MiB |",
    "| --- | --- | ---: | ---: | ---: |",
]
for e in m["studies"]:
    for p in e["study"]["profiling"]["measurements"]:
        lines.append(
            f"| {e['case_id']} | {p['policy']} | {p['headless_wall_seconds']:.3f} | {p['replay_wall_seconds']:.3f} | {p['replay_peak_python_bytes'] / 2**20:.1f} |"
        )
lines += [
    "",
    "## Reproduce and inspect",
    "",
    "Run `.venv/bin/asrs --controlled --output artifacts/controlled` with the current implementation. Run `.venv/bin/python scripts/report-controlled-study.py artifacts/controlled/persistent-studies/<matrix-id>.json` to render measured tables without re-execution. Native results preserve all tasks, summaries, statuses, runtime versions and scene/workload provenance. Common draws use exact integer numerators over 2^53.",
    "",
    "Start the existing Workbench with `ASRS_ARTIFACT_ROOT=artifacts/controlled ./scripts/start-review.sh`, then open `/?matrix="
    + m["experiment_id"]
    + "`. Select Case → Seed → Task → on-demand 3D in the same interface. A copied index without its referenced native child results is insufficient for replay; re-simulation must reproduce the saved event/state/metric digests.",
    "",
    "Generated report and index stay beside the native child-run bundle under ignored `artifacts/controlled`.",
    "",
]
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text("\n".join(lines))
evidence = args.output.with_suffix(".json")
evidence.write_text(json.dumps(m, sort_keys=True, separators=(",", ":")) + "\n")
