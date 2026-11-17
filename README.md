# Cube-ASRS Decision Lab

A personal research lab for comparing policies in a synthetic top-access storage
system. Python/salabim owns simulation; the TypeScript Workbench compares matched
runs and displays backend-verified 3D traces.

## Experiment modes

- **Independent Retrieval:** each target/policy starts from a fresh 27-bin World
  and ends at workstation Release, without return or final retract. Compare one
  target or all 27 targets under Nearest and Emptiest.
- **Persistent Tasks:** inventory evolves across retrieval/return/retract tasks.
  The Workbench supports 1–500 requests and 1–10 seeds, comparing Nearest,
  Emptiest and optional seeded Random on the same ordered workload.
- **Controlled sensitivity study:** five fixed occupancy/demand/horizon cases
  compare the heuristic pair using matched seeds and explicit resolved inputs.

A persistent trajectory is the paired comparison unit; tasks are correlated
observations. A one-task persistent trajectory is not an independent retrieval.
Incomplete results retain failure reasons and do not imply an overall winner.
The current controls are implemented scope, not permanent product boundaries.

## Start

Requires Python 3.12+, uv and Node 22.12+.

```bash
./scripts/start-review.sh
```

Open [ASRS Research Lab](http://localhost:5173). The script starts the backend on
loopback port 8000 and Vite on port 5173. Ctrl-C stops the backend it started.
Separate terminals can instead run:

```bash
uv sync --locked --extra dev --extra web
uv run uvicorn asrs.interfaces.api:app --host 127.0.0.1 --port 8000
```

```bash
npm ci --prefix web
npm run dev --prefix web
```

For remote use, connect to port 5173 over a trusted VPN, restricted firewall or
SSH forwarding. Vite proxies `/api`; this personal interface has no login and
must not be exposed directly to the public Internet.

## Compare and inspect

Choose an experiment mode and execute all selected policies together. For
multiple seeds, start at Study Overview, then select a trajectory and task.
Task differences are diagnostic because policy inventories can diverge. Open
3D on demand to replay the selected case at its recorded boundaries; failed
verification blocks animation while saved costs remain readable.

Save an unexecuted definition locally or reopen its detached execution snapshot.
Current result references are `?retrieval=`, `?targets=`, `?comparison=` and
`?matrix=`. Only current schemas and routes are supported; regenerate old results.

[Workbench specification](docs/COMPARISON_WORKSPACE.md) describes the full flow.

## Observation exploration

Open [the exploration notebook](notebooks/observation_exploration.ipynb) in VS Code
with the Python and Jupyter extensions. Run `uv sync --locked --extra notebook`
and select this project's `.venv/bin/python` kernel, then Run All. The notebook
samples real early/middle/late relocation decisions and displays raw stack state,
candidate features and legal masks. Observation V0 design is left as a worksheet;
the notebook does not perform model training.

## Neural decision experiments

A config-driven Distance V0 + Tiny MLP + Nearest behavior-cloning path reuses the
existing simulator. It preserves raw decision records for representation research,
selects checkpoints on validation loss and evaluates both held-out action agreement
and paired full trajectories after reloading the checkpoint.

```bash
uv run --locked --extra neural asrs-neural run \
  --config experiments/neural/distance_bc.json \
  --dataset artifacts/neural/datasets/nearest.json \
  --output artifacts/neural
```

[Neural experiment contracts and commands](docs/NEURAL_EXPERIMENTS.md) explain
separate collect/train/evaluate steps, data splits, artifacts and interpretation.
[Model comparison notebook](notebooks/model_comparison.ipynb) compares a fixed
Nearest linear rule (0 trainable parameters), learned Linear(9, 9) (90), and Tiny
MLP (617) on the same data, including learning curves, weights and action agreement.
Use `asrs-neural compare` for the same comparison without Jupyter.

## Headless commands

```bash
uv run asrs --target B00 --policy nearest_stack_v1
uv run asrs --evaluate
uv run asrs --persistent --seed 0 --tasks 100 --policy nearest_stack_v1
uv run asrs --persistent-study
uv run asrs --replay-persistent RUN_ID
uv run asrs --controlled --output artifacts/controlled
```

See [Controlled study](docs/CONTROLLED_STUDY.md) for report generation and limits.
Generated data belongs under ignored `artifacts/`; historical tables, screenshots
and result archives are not retained in the repository.

## Training and model inference

The model-agnostic training environment exposes current context with detached state, legal
actions and raw time/lifecycle data. Relocation strategies return a destination
stack; they do not receive future workloads or own simulator state. Nearest,
Emptiest and Random adapters exist. NN models, learned observations, rewards and
training algorithms remain future work.

[Code structure](docs/CODE_STRUCTURE.md) maps simulation, experiments, strategies, training,
inference and transport responsibilities. [Training environment](docs/TRAINING_ENVIRONMENT.md)
defines stepping, provenance, randomized scenarios and action replay.

## Checks

```bash
uv run --locked pytest -q
npm run build --prefix web
npm test --prefix web
# Full reproducible fixed-fixture and randomized parity/profile checks:
uv run --locked python scripts/check-environment.py
```

Install Chromium once with `cd web && npx playwright install chromium`.
Browser checks generate their own native fixtures and cover both modes, saved
definitions/results, partial failures, rejected replay and viewport fit. Routine
backend tests use representative seeds; the environment check owns the full
fixed-fixture seed matrix and writes reports under `artifacts/environment/`.

## Contracts and research

- [Independent retrieval](docs/INDEPENDENT_RETRIEVAL.md) and its [artifact contract](docs/INDEPENDENT_ARTIFACT.md).
- [Persistent tasks](docs/PERSISTENT_TASKS.md).
- [Optimization questions](docs/research/OPTIMIZATION_RESEARCH_CATALOG.md),
  [neural model research](docs/research/NEURAL_DECISION_MODEL_RESEARCH.md), and
  [platform principles](docs/research/EXPERIMENT_FIRST_PLATFORM_PRINCIPLES.md).
- [Dependency notices](docs/DEPENDENCIES.md); exact resolutions are in the lockfiles.

Original synthetic scenarios, geometry and timing; no former-employer code,
confidential material, customer inputs or commercial performance constants.
These simulations do not establish hardware throughput or general policy superiority.
