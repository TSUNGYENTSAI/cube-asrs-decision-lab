# Relocation destination environment (Issue #22, Phases 1–2)

`asrs.environment.RelocationEnvironment` advances the existing persistent S2
salabim Executor/World. A full workload is one episode. It pauses only after
moving to a blocker's source, before claiming/transferring that blocker. Target
retrieval, fixed return-to-task-start-source, final retract, timing, legality,
custody, metrics and event hashing remain in the shared simulation.

## Minimal use

From the repository root, install the locked runtime with `uv sync --locked --extra dev`.
The same interface runs either heuristic (change `POLICIES[0]` to `POLICIES[1]`);
`BaselinePolicy("random_legal_stack_v1", policy_seed=0)` runs the third baseline:

```python
from asrs.domain import POLICIES
from asrs.environment import BaselinePolicy, RelocationEnvironment, replay_actions
from asrs.scenarios import resolve_scenario

resolved = resolve_scenario(inventory_seed=1, demand_seed=7)  # 100 requests
policy = BaselinePolicy(POLICIES[0])
env = RelocationEnvironment(policy.identity)
transition = env.reset(resolved['scenario'], resolved['workload'])
while transition.context is not None:
    transition = env.step(policy(transition.context))
episode = env.result
assert transition.outcome == 'completed'
print(episode['summary']['completion_ms'])
assert replay_actions(episode)['digests'] == episode['digests']
```

`run_baseline(scenario, workload, policy_id, policy_seed=0)` is the equivalent convenience
function. Heuristic adapters call the existing `ordered_candidates` / `observe` /
`select` functions, including their original deterministic tie-breaks. Random uses the shared
`select_policy` function in both the environment and canonical S2.

For a custom caller, supply `PolicyIdentity('my-policy-v1', 'implementation-hash')`
and choose a legal destination from each context. The optional
`checkpoint_digest` records a future frozen checkpoint identity; it performs no
inference. Reserved baseline IDs require the baseline implementation identity and the exact
policy-selected action at every step. A different legal destination returns
`policy_mismatch` with the original context, zero elapsed time, and no World or
action-log mutation. This applies to Nearest, Emptiest and seeded Random.
Custom choices must use an independent ID. Replay also enforces this constraint,
so rehashing a legal but misattributed action cannot make it valid.

## Current observable contract

`DecisionContext` is frozen, with detached recursively immutable state: ordered
bottom-to-top stack contents, robot pose/cargo and current World snapshot,
revision/time, current target, source and blocker. `legal_candidates` is in stable
`S0…S8` order; `action_ids` and its boolean `legal_mask` always have nine entries.
Legality comes from Domain candidates. No seed, future request, full workload,
policy ranking key, simulator or mutable World handle is passed to the policy.
Current raw physical facts are not a learned-policy feature schema.

`reset` returns either a real decision or a terminal outcome. In particular it
runs an episode with no relocations to completion without inventing a decision.
`step(destination_stack_id)` validates before any scheduling, recording, clock
advance or World mutation. An invalid action returns `illegal_action`, zero
elapsed time and the same pending context; callers may retry. Calling step
without a pending decision raises `RuntimeError`.

Transitions expose elapsed **milliseconds**, outcome and reason. Outcomes are
`decision`, `completed`, `no_legal_move`, `illegal_action`, `simulated_horizon`,
`wall_time_interruption`, `policy_mismatch`, `model_error`, or the underlying `stalled` /
`policy_error` if encountered. Invalid resolved inputs raise Domain `Rejected`.
The wall deadline spans reset through execution, including time spent choosing
action; a paused caller must resume to observe expiry. It creates no background
watchdog. RL `terminated`/`truncated`, bootstrapping, reward and discount semantics
are deliberately not mapped here.

The raw ledger reconciles exactly:

```
prefix_ms + sum(decision_interval_ms) + terminal_tail_ms = summary.stop_t
```

For completed episodes this also equals S2 `completion_ms`, the primary policy
evaluation metric. Prefix runs from reset to first decision, intervals run
between decisions, and tail runs from the last decision to the stop (including
retrieval/return/retract). With no decisions, prefix and intervals are empty/zero
and tail is the entire episode. `['B03']` in the original fixture has tail 21,000
ms; `['B03','B00']` has prefix 21,000 ms. No reward mapping is imposed.

## Random legal-stack baseline

`random_legal_stack_v1` samples uniformly among current Domain candidates, in
stable S0–S8 order. It has its own nonnegative `policy_seed`, independent of
inventory/demand seeds, saved as `selection_seed` in policy identity and
`policy_seed` in the native S2 spec. The version pins SHA-256 of canonical JSON
`[policy_id, policy_seed, world_revision, rejection_counter]`, big-endian 256-bit
rejection sampling, followed by the legal-candidate index. Revision identifies
each decision; selection is stateless so attribution checks and recorded-action
replay never advance or share RNG state. It receives no future workload.

The Workbench includes Random by default in ordinary Persistent Tasks and saves
its seed in experiment definitions/results. The existing paired evaluator adds
one trajectory per demand seed and a separately validated Random − Nearest
contrast. The original Nearest/Emptiest pair retains its own eligibility and
statistics. M1 and S2.5 matrices keep their original two treatments.

## Saved episodes and replay

`env.result` is a detached JSON-compatible `asrs-destination-episode-v1` artifact:
policy/checkpoint identity, implementation/dependency identity, exact resolved
inputs and hashes, action time/revision/destination log, raw time ledger, S2 tasks
and summary, normalized event/state/metric digests, final ordered physical state
and observed stop cutoff. It contains private episode inputs for reproducibility;
only contexts may be passed to a policy. There is no trace retained in the step
environment; phase events are hashed online. Action and task ledgers are retained.

Environment episodes have their own schema and never masquerade as native S2
results. Baseline events serialize identically to canonical S2. Custom events
identify the supplied policy and label decisions `external_destination`; private
candidate serialization uses the stable Nearest ordering, without applying its
selection. A custom action is never saved under a Nearest policy identity.
`replay_actions` consumes the recorded destinations, verifies action contexts and
normalized outputs, and never invokes a policy/model. It rejects corrupt inputs,
missing/extra/illegal actions and unavailable source/dependency identities. Wall
interruptions replay the saved logical event cutoff with the host deadline
disabled, as historical S2 replay does. Native S2 save/read/replay remains intact.

Instances have separate Worlds and salabim environments; interleaved stepping is
verified. Parallel workers, thread safety and GPU execution are not provided.

## Scenario resolution and partitions

`resolve_scenario(inventory_seed=…, demand_seed=…, occupancy=…, demand=…, tasks=100)`
returns exact starting stack contents, workload and private provenance. Geometry
stays 3×3 with capacity four. Occupancy supports `O50` (18 bins), `Reference`
(27), `O86` (31), or an explicit count 1–36. These randomized occupancy names
select bin count; they do not reproduce the balanced S2.5 placement fixtures.
Demand is `uniform` or `hotspot` (80% in the existing fixed HOT bin set, 20% in
its complement, uniformly within each group; with no cold bins it is uniform).
Bin IDs are determined by occupancy, independently of inventory placement.

RNG/mapping ID: `asrs-scenario-sha256-counter-fisher-yates-v1`. Each factor has an
independent SHA-256 counter stream over canonical JSON
`[generator_id, factor_name, nonnegative_integer_seed, counter]`. Big-endian
256-bit values use rejection sampling for unbiased indices. Descending
Fisher–Yates shuffles bins and 36 capacity slots separately; shuffled bins are
appended bottom-to-top to their selected slot's stack. Demand draws uniform bin
indices, or a five-way draw (0–3 hot, 4 cold) then an index within that group.
The version and golden hashes pin encoding and order across Python versions.

Changing only inventory seed preserves demand exactly; changing only demand seed
preserves inventory exactly. Changing demand regime preserves inventory. Invalid
inputs fail explicitly; full occupancy is allowed to resolve and later report
`no_legal_move` when appropriate. Nothing retries, drops or filters hard cases.
Provenance includes inventory/demand seeds, regimes, exact scenario, ordered
inventory and workload hashes. Persist resolved data together with episodes.

`scenario_partition('train'|'validation'|'test', count, start=0, …)` returns data
only. Split ranks 0/1/2 use seed pairs `(3*index+rank, 3*index+rank)`; factor stream
names keep inventory and demand independent even with equal integer seeds.
Namespaces are disjoint across splits; chunks reproduce via `start`. Different
seeds may coincidentally resolve duplicate physical inputs, particularly for tiny
occupancies. There is no deduplication or unseen-geometry claim, training setup,
learned observation, reward shaping or PPO decision.

## Reproduce acceptance and profiles

```bash
uv run --locked pytest -q
# Gate A alone (18 trajectories, each with 100 persistent tasks):
uv run --locked python scripts/check-environment.py --gate a
# Gate A must succeed before Gate B starts (8 more randomized trajectories):
uv run --locked python scripts/check-environment.py
```

The check saves the report, exact resolved scenario/workload/provenance, canonical
native S2 results and environment episodes under ignored
`artifacts/rl-environment/`. Every trajectory checks completion, full task/summary
and ordered final state equality, decision times/revisions/destinations/legal
masks, event/state/metric digests, ledger reconciliation and recorded-action
replay. Nonsemantic native UUIDs, wall durations and specification provenance are
not compared. Paired results report Emptiest minus Nearest in milliseconds using
the same resolved inputs. Tasks are correlated observations, not replicates.

Per-row profiles time environment `step` calls with no retained full trace in the
environment, excluding policy calls/reset/replay. They include terminal
finalization; wall throughput varies with host load and is not training/hardware
throughput. Canonical trace capture is used separately as the acceptance oracle.
Measured handoff results follow below.

## Initial Gate A/B handoff evidence — 2026-11-15

These baseline/profile measurements belong to the initial handoff at `68c4e61`,
before the subsequent attribution guard and Random addition; they are not a new
throughput claim for the updated code. Current regression checks revalidate
parity, and the local three-policy example below uses the updated implementation.

Gate A passed before randomization was implemented (commit `2ed5be7`); the final
runner again executed Gate A before Gate B. Both policies completed every one of
the 26 trajectories below, each containing 100 persistent tasks. Every row
passed exact decision/task/final-state/normalized-digest parity and action replay.

| Gate | Scenario / seeds | Nearest ms | Emptiest ms | Emptiest − Nearest ms |
| --- | --- | ---: | ---: | ---: |
| A | Reference-d0 | 4,601,000 | 4,692,000 | +91,000 |
| A | Reference-d1 | 4,620,000 | 4,585,000 | -35,000 |
| A | Reference-d7 | 4,401,000 | 4,517,000 | +116,000 |
| A | O50-d0 | 3,851,000 | 4,121,000 | +270,000 |
| A | O50-d1 | 3,999,000 | 4,173,000 | +174,000 |
| A | O50-d7 | 3,902,000 | 3,988,000 | +86,000 |
| A | Skew-d0 | 3,811,000 | 4,241,000 | +430,000 |
| A | Skew-d1 | 4,031,000 | 4,285,000 | +254,000 |
| A | Skew-d7 | 4,111,000 | 4,546,000 | +435,000 |
| B | O50-uniform-i0-d0 | 4,215,000 | 4,367,000 | +152,000 |
| B | Reference-uniform-i1-d7 | 4,471,000 | 4,580,000 | +109,000 |
| B | Reference-hotspot-i7-d1 | 3,764,000 | 3,654,000 | -110,000 |
| B | O86-uniform-i19-d23 | 4,518,000 | 4,643,000 | +125,000 |

Fixed fixture labels use paired demand seeds; randomized labels include both
inventory (`i`) and demand (`d`) seeds. These are regression/evidence scenarios,
not samples supporting a general policy ranking. Exact inputs, hashes and all
three normalized digests per trajectory are in the generated report/episodes.

Measured source digest: `91add81b0187ac5d078d5c7efd081741997a3707e61d9c0cd81a96b488ec8ce6`. Python
`3.12.3`, salabim `26.0.8`; lock digest
`2327b3931f18e74e7ba0b84e334f66775056a1f7cafe545cff813ceca8afb6b0`. Source digest identifies the executable
working tree, including changes following the Gate A commit.

- `nearest_stack_v1`: 1,216 decisions / 3.716 measured step seconds = **327 steps/s**.
- `emptiest_stack_v1`: 1,063 decisions / 3.630 measured step seconds = **293 steps/s**.

Profiles ran on this host alongside regression checks and vary with contention;
there is no performance acceptance threshold. No full event trace is retained
in the measured environment. The complete validation run passed 112 Python tests,
7 focused Playwright checks and the production web build. The existing build
chunk-size and dependency deprecation warnings do not fail these checks.


## Review correction and three-policy preview — 2026-11-15

The reserved-policy guard now verifies actual destinations before recording or
mutating execution. Negative tests cover both heuristic IDs, forged rehashed
recorded actions, and Random's own declared seed. Custom-ID action streams stay
usable. Three seeded randomized 100-task Random trajectories match canonical S2
in tasks, ordered final state and all normalized digests, with both native and
recorded-action replay verified. Existing Gate A/B parity tests also pass.

The existing full Python suite plus these additions passed **121 tests**. The
seven existing browser workflows passed with the main workflow extended to all
three policies; focused follow-up checks also passed saved definitions and the
new Random-failure case. The production web build passed. These are local
executions, not independent GitHub CI results. No large benchmark matrix was
added or rerun for the review correction.

Local preview: Reference, demand seed 0, Random policy seed 0, 100 tasks, all
three completed. Nearest **4,601,000 ms**, Emptiest **4,692,000 ms**, Random
**4,713,000 ms**; Random − Nearest **+112,000 ms**. This is one paired scenario,
not evidence of a general ranking. Saved native runs and the study index live
under ignored `artifacts/review-three-policies/`; change controls in the running
Workbench to execute another comparison.
