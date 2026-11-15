# Controlled sensitivity study

This implemented five-case comparison reuses the persistent paired evaluator and
Workbench. It compares Nearest and Emptiest with a fixed return-to-source rule,
one robot/workstation, fixed 3×3×4 geometry and identical resolved requests within
each policy pair. Randomized inventory placement is a separate generator; these
cases use balanced fixed placement.

| Case | Bins | Demand | Tasks |
| --- | ---: | --- | ---: |
| O50 | 18 | Uniform | 100 |
| Reference | 27 | Uniform | 100 |
| O86 | 31 | Uniform | 100 |
| Skew | 27 | 80% fixed-bin hotspot | 100 |
| H500 | 27 | Uniform | 500 |

Seeds 0–9 share exact external draw ranks across cases. The matrix stores resolved
scenarios/workloads and the comparison plan. A trajectory is the comparison
unit; its tasks are correlated diagnostics. Missing/failed results retain their
outcomes and cannot become zero costs or valid policy pairs.

The analysis uses paired differences (Emptiest − Nearest), per-request horizon
comparisons, and 20,000 common whole-seed bootstrap resamples. Reference appears
once; using it in multiple contrasts does not create independent replicates.
Every run is replay-verified and Reference/H500 task-100 prefixes are checked.
Profile-derived common stopping limits are recorded with results.

## Reproduce

```bash
uv run asrs --controlled --output artifacts/controlled
# Use the experiment_id printed by the command above:
uv run python scripts/report-controlled-study.py artifacts/controlled/persistent-studies/<experiment_id>.json
ASRS_ARTIFACT_ROOT=artifacts/controlled ./scripts/start-review.sh
```

Open `/?matrix=<experiment_id>` in the Workbench, then select Case → Seed → Task
and open 3D on demand. Reports default to `artifacts/controlled/report.md` and
`report.json`; native child files must remain together for reading and replay.
No historical result bundle is committed. Re-execute after implementation changes.

These fixed synthetic cases measure conditional sensitivity, not real warehouse
throughput, a general policy ranking, a full factorial interaction estimate or
steady-state convergence. Any further study should define its own hypothesis,
controls and independent sampling units.
