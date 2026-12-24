# Training environment and decision episodes

`RelocationEnvironment` advances the shared persistent simulator until a blocker
needs a destination. A workload is one episode; each task includes retrieval,
return to its starting source and final retract. The environment owns stepping;
the strategy owns destination selection.

## Minimal use

```python
from asrs.scenarios.randomized import resolve_scenario
from asrs.strategies.relocation import Random
from asrs.training.environment import RelocationEnvironment, replay_actions

resolved = resolve_scenario(inventory_seed=1, demand_seed=7)
strategy = Random(seed=42)  # Nearest() and Emptiest() have the same call interface.
env = RelocationEnvironment(strategy.id, policy_seed=strategy.seed)
transition = env.reset(resolved['scenario'], resolved['workload'])
while transition.context is not None:
    transition = env.step(strategy(transition.context))
print(env.result['summary'])
assert replay_actions(env.result)['digests'] == env.result['digests']
```

`run_strategy(scenario, workload, strategy, *, horizon_ms=10_000_000, wall_seconds=60)`
provides this loop and rejects illegal strategy outputs. Explicit stopping settings
allow paired custom-policy evaluations under the same budgets.
`run_baseline(..., policy_id, policy_seed=0)` is a convenience for callers with a CLI/API policy ID. Custom strategies need a string `id` and
`__call__(context) -> stack_id`; future NN adapters use the same interface.

## Context and actions

`DecisionContext` contains revision/time, target, blocker, source, a detached
World snapshot, `stack_positions`, `stack_distances` and frozen `Candidate` records
(stack, distance, free slots, rank). `stack_positions` maps every action stack ID
to a grid `(x, y)` tuple copied from scenario geometry, including source and illegal
destinations.
`stack_distances` maps the same nine stack IDs to raw Manhattan grid distances
from source (source distance is zero), including illegal destinations. The simulator
owns this calculation, shared with Candidate distance; consumers do not need to
recompute it. Iterate `action_ids` to align values with the action mask. Normalization
and feature selection belong to a future encoder.
Candidates continue to contain only legal destinations.
`legal_candidates`, `action_ids` and `legal_mask` expose the fixed nine-stack
action space. Candidates are ordered by stack rank, independently of strategy.
Snapshot, position and distance dictionaries can be read or edited locally without
mutating the World, scenario geometry or subsequent contexts.
The context carries no future requests, workload seed or simulator reference.
Persistent contexts additionally supply zero-based `task_index` and planned `task_count`.
Task index tracks retrieval tasks rather than relocation decisions; tasks without relocation
produce no context. Independent Retrieval leaves both values `None`.
The raw record codec preserves absent historical metadata as unknown. These optional fields
do not alter existing BC encoders. The experimental PPO encoder requires known progress;
see [the current-state study contract](../experiments/neural/PPO_CURRENT_STATE.md).

`reset` returns a decision or a terminal outcome. An episode without relocations
runs to completion without inventing decisions. `step(destination_stack_id)`
validates legality before scheduling or changing the World. An illegal action
returns `illegal_action`, zero elapsed time and the same pending context; an
interactive caller may retry. Stepping without a pending decision raises
`RuntimeError`.

The supplied policy ID is a label for the experiment. The environment does not
hash code, authenticate the caller or recompute a baseline to check attribution.
A caller implementing different behavior should choose a distinct ID.

Transitions contain elapsed milliseconds, outcome and reason. Outcomes include
`decision`, `completed`, `no_legal_move`, `illegal_action`, `simulated_horizon`,
`wall_time_interruption`, `model_error`, `stalled` and `policy_error`. The wall
budget includes time spent choosing an action; resume stepping to observe expiry.
RL reward, discount and terminated/truncated mapping remain future training work.

The raw time ledger reconciles exactly:

```
prefix_ms + sum(decision_interval_ms) + terminal_tail_ms = summary.stop_t
```

For completed episodes this equals `completion_ms`. The tail includes remaining
retrieval/return/retract. Without relocation decisions, the tail is the whole run.

## Random strategy

`Random(seed)` uses Python `random.Random(seed).choice(context.candidates)`.
Create one instance per episode. Its RNG advances once per relocation and keeps
its state across tasks, independently of inventory/demand RNGs and other episodes.
The policy ID is `random_legal_stack_v2`; changing from the old custom hash RNG
changes exact seeded trajectories. Runtime versions are recorded with results.

## Scenario generation

`resolve_scenario(inventory_seed=..., demand_seed=..., occupancy=..., demand=..., tasks=100)`
returns exact starting inventory, workload and provenance. Geometry is 3×3×4.
Occupancy accepts `O50` (18 bins), `Reference` (27), `O86` (31), or counts 1–36.
Demand is uniform or an 80% hotspot draw over the fixed HOT bin set. With no cold
bins, demand is uniform. Full occupancy remains a valid input and may yield
`no_legal_move`; hard cases are not filtered or retried.

The generator `asrs-scenario-python-random-v1` uses separate standard RNGs seeded
with `inventory:<seed>` and `demand:<seed>`. Inventory shuffles bins and capacity
slots, then appends bins bottom-to-top. Demand uses `randrange` and `choice`.
Changing only one factor's seed leaves the other factor unchanged. Exact resolved
inputs are saved, so replay does not depend on regenerating them from seeds.

`scenario_partition('train'|'validation'|'test', count, start=0, ...)` produces data
with disjoint seed namespaces `(3*index+rank, 3*index+rank)`, using split ranks
0/1/2. Different seeds can still resolve identical physical inputs; this does not
claim unseen-geometry generalization. The optional neural experiment path implements
Nearest BC on these episode splits; see [Neural experiments](NEURAL_EXPERIMENTS.md).

## Results and replay

Episodes save `policy_id`, `policy_seed`, runtime versions, exact inputs, action
log, time ledger, tasks, summary and final state. Data digests detect corrupt files
and compare replay results. There is no policy implementation fingerprint.
`replay_actions` validates action times, revisions, legality and resulting data;
it never invokes a policy or model. Wall interruptions replay their recorded
logical cutoff. Separate environments own separate Worlds and salabim instances.

## Reproduce

```bash
uv run --locked pytest -q
uv run --locked python scripts/check-environment.py
```

The script checks 18 fixed-fixture and eight randomized trajectories, comparing
normal execution with step execution and recorded-action replay. It writes fresh
inputs, outputs and step profiles under `artifacts/environment/`. Profiles exclude
policy calls/reset/replay and are host-dependent; they are not hardware throughput.
See [Code structure](CODE_STRUCTURE.md) for the model integration path.

The validation script accepts `--scenarios controlled` for controlled cases or
`--scenarios all` (default) to include randomized inventories. Its generated
report uses `controlled` and `randomized` groups; these names describe the inputs,
not historical project stages.

## Execution cost

The step environment uses the headless persistent process. It does not run the
Workbench's profiling pass, collect a full replay trace, or enable `tracemalloc`.
Event integrity hashes are computed directly from the current World state;
retained observations and replay snapshots remain detached copies. This avoids
copying the whole state solely to hash it at every physical event.

For throughput measurements, time `reset`, repeated `step` calls and final result
access separately from model inference and diagnostic profiling. Use the actual
scenario, workload, policy and stopping rules intended for training. A slow
traced Workbench comparison is not a measurement of headless environment speed.
