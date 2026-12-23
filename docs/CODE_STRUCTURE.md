# Code structure and strategy integration

Start with `src/asrs/strategies/relocation.py`. It contains three strategies:

| Class | Rule |
| --- | --- |
| `Nearest` | Minimum distance, then stack rank |
| `Emptiest` | Most free slots, then distance, then rank |
| `Random(seed)` | Uniform choice with its own Python `random.Random` instance |

Each has a string `id` and `__call__(context) -> destination_stack_id`.
`create_strategy` translates CLI/API IDs into these classes. Python callers can
construct the classes directly. No strategy reads files or computes fingerprints.

## Execution flow

1. `simulation/domain.py`: calculate legal candidates with distance, free slots and rank.
2. `simulation/executor.py`: build one `DecisionContext` and call the strategy.
3. `strategies/relocation.py`: choose a destination from those candidates.
4. `simulation/domain.py`: validate the destination; the executor performs the physical transfer.

`strategies/contracts.py` defines the context and a small `RelocationStrategy`
protocol. Candidate records are frozen dataclasses. The World snapshot is a
plain detached dictionary; changing it does not change the simulation. Contexts
contain current physical facts and detached `stack_positions` for all nine action
stacks, plus raw source-relative `stack_distances` computed by the same World
method used for Candidate distances, without future workload or simulator handles.
The step environment receives the same context used by normal simulation.

`strategies/return_placement.py` contains `ReturnToTaskSource`: after workstation
delivery, return the target to its stack at task start. Return placement is a
separate decision from blocker relocation; physical movement stays in the executor.

`strategies/operations.py` contains the rules for [operating days](OPERATING_DAYS.md), where
a policy also chooses the next released order and where the target returns.

## Training and NN inference

| Location | Responsibility |
| --- | --- |
| `strategies/` | Relocation and return decisions; shared context and strategy IDs |
| `simulation/` | World, legality, custody, motion timing and task lifecycles |
| `training/` | Episode `reset/step`, raw demonstrations, BC updates and validation selection |
| `inference/` | Structured observation encoding, MLP, masks, checkpoints and frozen execution |
| `scenarios/` | Shared controlled/randomized world and workload generation, provenance validation |
| `experiments/` | Dataset collection, study settings, treatments, paired comparisons and analysis |
| `interfaces/` | CLI and HTTP entry points |
| `storage.py` | Atomic JSON publication |
| `web/src/` | Workbench, saved definitions, evidence validation and read-only 3D |

```python
from asrs.scenarios.randomized import resolve_scenario
from asrs.strategies.relocation import Nearest, Emptiest, Random
from asrs.training.environment import run_strategy

resolved = resolve_scenario(inventory_seed=1, demand_seed=7)
for strategy in (Nearest(), Emptiest(), Random(seed=42)):
    episode = run_strategy(resolved['scenario'], resolved['workload'], strategy)
    print(strategy.id, episode['summary']['completion_ms'])
```

Construct a fresh Random instance for each episode: its stream advances once per
relocation decision and continues across tasks. Seeds for inventory, demand and
policy selection are separate.

`strategies/neural.py` supplies a frozen `NeuralStrategy` with an `id` and
`__call__(context)` using the same interface. It calls model code in `inference/`
and returns a legal stack ID.
For example, `id = 'mlp-relocation-run-001'` can identify a trained checkpoint.
The caller owns that naming; there is no source hash, checkpoint digest or
runtime policy authentication. Use a new ID when changing a policy you compare.
The Workbench currently exposes the three built-in strategies. Config-driven BC
runs and checkpoint comparisons use the separate `asrs-neural` CLI; see
[Neural experiments](NEURAL_EXPERIMENTS.md) for responsibilities and artifact contracts.

## Results and replay

Episodes save policy ID, optional RNG seed, exact inputs, actions and results.
Replay consumes recorded actions without invoking a strategy or model. Native
baseline replay reruns the current implementation and compares event/state/metric
digests; mismatches block verified animation. Runtime versions are diagnostic.

Digests remain at the artifact boundary to detect changed data and compare replay
results. They are not policy selection logic. No source tree scanning, historical
Git checkout or compatibility layer is involved. Regenerate data after changes.
Generated reports live under ignored `artifacts/`; documents retain contracts and
reproduction commands rather than historical result bundles.

## Reading the implementation

- Start with the three strategy classes, then follow `Executor.retrieve` →
  `transfer` → `phase`. Decisions and physical actions are separate.
- `phase_group` names the same motion-cost categories for both experiment modes.
- Both experiment evaluators index results by target/seed and policy before
  building pairs. Execution order does not determine pairing or output order.
- `resolve_case` has explicit uniform and hotspot demand branches. Both use
  common draws across controlled cases; this pairing is part of the experiment.
- CLI modes are mutually exclusive, dispatch directly, and print one result.
  API routes keep their HTTP error handling visible.
- Frontend policy labels live in a single table. Rendering, evidence validation
  and Three.js scene ownership remain separate files.

Prefer explicit branches and ordinary collections. Format Python and TypeScript
as multi-line source; avoid packing multiple operations onto one line. Extract a
function when it names a shared domain rule, not just to forward an argument.
Physical validation, interrupted-run handling and missing-result handling remain
explicit because removing them changes experiment meaning.

## Research ownership and Context evolution

The dependency direction is study → environment / trainer / inference → simulator / strategy contracts.
Shared scenario definitions live in `scenarios/`; neither runtime nor training imports study orchestration.
`tests/test_package_boundaries.py` guards that direction.

- `training/environment.py` adapts the authoritative persistent simulator to reset/step episodes.
- `training/records.py` serializes and validates observable contexts; it has no model or study settings.
- `experiments/demonstrations.py` owns collection cases, episode splits and dataset validation.
- `training/behavior_cloning.py` optimizes supplied models and encoders without choosing a study.
- `experiments/neural.py` owns configured runs and offline / closed-loop evaluation.
- `experiments/representation_models.py` contains the experimental coordinate encoder and MLP.
  These are not registered deployable checkpoint formats.
- `experiments/representation.py` owns representation and parameter-budget studies, saved controls,
  checkpoint reload and explicit final evaluation. `model_comparison.py` owns model/budget comparisons.
- `experiments/` at repository root saves checked-in research settings and the stage log;
  `notebooks/` reads contexts, exposes actual model source, draws figures and records interpretation.

When expanding `DecisionContext`, add authoritative facts in the executor, keep them detached,
and update the explicit raw record roundtrip and its tests. No future workload enters a current-only
context. Preserve the existing raw schema only for compatible changes; version incompatible changes
and regenerate datasets. Do not silently fill unknown historical information with invented values.

Each encoder explicitly chooses fields, normalization, shapes and action order in its contract.
Adding observable facts does not automatically add model inputs or change older study information sets.
A new information set needs its own named encoder and study setting. Architecture comparisons keep
that information set fixed. Exact resolved scenarios/workloads, dataset digests and checkpoint weights
preserve evidence; source metadata reports revision/dirty state and does not reconstruct dirty code.

See [experiment index](../experiments/README.md) for stage creation and reproduction, and
[research log](../experiments/RESEARCH_LOG.md) for actual observations.
