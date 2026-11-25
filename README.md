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

## Research stages

[Experiment index](experiments/README.md) links each stage to its settings and execution entry.
[Research log](experiments/RESEARCH_LOG.md) records observed results, evidence references and limitations.
Study execution lives in Python modules; notebooks explain and inspect it.

Learning notes (concepts, not experimental evidence):
- [DQN — from Behavior Cloning to Value-based RL](docs/learning/DQN.md).
- [PPO — from Policy Gradient to stable Actor-Critic Training](docs/learning/PPO.md).

## Observation exploration

Open [the exploration notebook](notebooks/observation_exploration.ipynb) in VS Code
with the Python and Jupyter extensions. Run `uv sync --locked --extra notebook`
and select this project's `.venv/bin/python` kernel, then Run All. The notebook
samples real early/middle/late relocation decisions and displays raw stack state,
candidate features and legal masks. Observation V0 design is left as a worksheet;
the notebook does not perform model training.

[Observation representation exercise](notebooks/observation_representation.ipynb)
starts from three real training DecisionContexts. Relative-position encoders compare grouped
`[dx0..dx8,dy0..dy8]` and interleaved `[dx0,dy0,..]` inputs, both divided by 2.
Both coordinate orders use the same `18 → 32 → 9` MLP.
The notebook also explains masked cross-entropy with a runnable numeric example.
The prepared comparison uses the existing BC loop for Distance V0 and your V1
with three matched training seeds, learning curves and validation diagnostics.
Optional `ALIGN_V1_INITIALIZATION` also permutes the first-layer weight columns
to compare both coordinate orders from the same initial function.
Section 5 adds a 2×2 comparison with approximately matched parameter counts:
Distance H32 / Relative XY grouped H22, and Distance H47 / Relative XY grouped H32.
It reuses the completed H32 baseline and adds only the two new widths for seeds
42/43/44 at 200 epochs. Compatible saved results are reused on Run All;
`FORCE_BASELINE_RERUN` and `FORCE_PARAMETER_RERUN` control fresh runs.
Tables retain unmet thresholds and include gradient updates and validation CE.
Test and closed-loop evaluation are opt-in.
Install the `neural` and `notebook` extras and use the same Python kernel.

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
Training defaults to CUDA when available and falls back to CPU. Install with
`uv sync --locked --extra neural --extra notebook`, then select the environment
in Jupyter. The notebook prints the device and reuses only comparisons from that
training device. The notebook also adds a longer Linear run, controlled by `LINEAR_LONG_EPOCHS`
(default 2,000), while reusing the original three runs. Set
`FORCE_LINEAR_RERUN=True` to rerun only this extra Linear experiment.
Use `asrs-neural compare` for the baseline three-model comparison without Jupyter.
For installations where `/tmp` is small, set `TMPDIR` to an existing directory
on a filesystem with enough space for the CUDA packages.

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
Emptiest and Random adapters exist. Distance encoding, frozen neural inference and behavior cloning are implemented.
Rewards and long-horizon learning methods remain future research.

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
