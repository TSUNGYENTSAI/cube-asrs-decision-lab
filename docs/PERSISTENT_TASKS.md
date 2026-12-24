# Persistent Tasks — Persistent single-robot experiment: architecture review and contract

Shared execution, persistent retrieval/return, compact results and verified re-simulation are implemented. The [current comparison workspace](COMPARISON_WORKSPACE.md) is the interface contract. New factors and geometry remain future research.

## 1. Decision and verified baseline

**Implemented scope:** Use Persistent Tasks to separate task lifecycle from physical transfers and run termination. Keep one Domain writer and one salabim execution core for Independent Retrieval and Persistent Tasks. A general simulation framework, configurable geometry and new optimization algorithms are unnecessary for this question.

Research question A01: **For the same initial inventory and external sequence of bin requests, how do Nearest and Emptiest relocation choices change inventory trajectories and cumulative retrieval/return cost?** Independent Retrieval's 27 independent target pairs cannot answer this question.

The agreed direction is persistent state, one robot, retrieval followed by return to the task's source stack, and matched external demand. The initial study size and controlled return rule are owner-directed. The CLI study defaults to Seeds 0–9 with uniform demand; conclusions remain fixture-conditional.

## 2. Native runtime contracts

Independent Retrieval independent trials end at workstation Release. Persistent Tasks owns persistent task sequencing, return to the source at task start and final retract. Both use the shared transfer executor, domain custody checks, current policies and phase evidence. The frontend reads each native result through its mode-specific adapter; it does not reinterpret a one-task persistent trajectory as Independent Retrieval or introduce a shared simulator schema.

## 3. Shared runtime boundaries

```mermaid
flowchart TD
    E[Experiment definition: scenario, workload, treatments, stops] --> L[Task lifecycle: Independent Retrieval retrieval or Persistent Tasks retrieval and return]
    L --> X[Shared salabim transfer and phase executor]
    X --> D[Domain: validation and only state writer]
    D --> W[(Persistent world and custody)]
    D --> O[Detached immutable current observation]
    O --> P[Relocation policy]
    P -->|revision and destination proposal| D
    X --> R[Online metrics and normalized digest reducer]
    R --> A[Durable run specification and compact result]
    A --> C[Comparison and analysis]
    A --> B[Backend re-simulation with current code]
    B --> X
    X --> T[Transient authoritative animation trace]
    T --> V[Read-only viewer]
    A --> G[Digest verification]
    T --> G
    G --> V
```

| Boundary | Authority / minimum change | Preserve |
| --- | --- | --- |
| Physical state | Domain alone changes stack/robot/WS custody and claims at validated phase completions. Support stack→stack, stack→WS and WS→stack transfers. | Exactly-one bin custody, capacity/pose checks, source locks and rejection before mutation. |
| Execution | One shared salabim phase/transfer implementation; parameterized operation endpoints and task context. One environment per trajectory. | Timing parameters, dock path, positive-duration phases, partial interval truth. No second Persistent Tasks simulator. |
| Task lifecycle | Independent Retrieval completes on WS Release. Persistent Tasks records retrieval at WS, performs return and finishes each task ready for the next one. Run controller owns final outcome. | Independent Retrieval terminal snapshot and completion reference remain at WS Release; no extra Independent Retrieval retract. |
| Policy | `select(observation) → proposal`; detached immutable candidate tuples containing stack/free/distance/rank and current revision. Optional current task/bin metadata; no World reference, DES handle or future workload. | Nearest key `(distance, rank)`; Emptiest key `(-free, distance, rank)`. Domain validates membership/revision, then claims capacity. |
| Experiment | Stores scenario, exact workload, treatments, definitions and stops; launches independent treatment trajectories. | Fresh World per policy/seed; no state sharing between treatments or replications. |
| Evidence/metrics | An online reducer consumes authoritative events for metrics and digests; an optional runtime trace sink captures transient intervals for replay. Persist Run Specification and compact results. Independent Retrieval and Persistent Tasks validators dispatch on explicit schema. | Existing v1 files remain readable; immutable run IDs and exclusive result publication. No mandatory Persistent Tasks event store or full snapshot archive. |

Module names are implementation choices. A small `policies` module and shared executor can express these boundaries without introducing registries, generalized resource managers or a plugin SDK. The Independent Retrieval wrapper must call the extracted executor; implementing a parallel Persistent Tasks loop while leaving duplicated Independent Retrieval phase logic would fail the reuse objective.

## 4. Persistent Tasks experiment contract

### Scenario, demand and treatments

- Initial scenario: exact `top-access-grid27-v1` mapping, all 27 stable bin IDs, 3×3×4 grid, R0 and W0, existing synthetic physical timing/path parameters. Record full scenario and hash. Inventory membership and robot pose persist between tasks.
- Demand: closed sequential requests, all ready at t=0, served in list order. Start request i+1 only when i's return and final retract complete. No service delay, arrivals, replenishment, SKU substitution or idle scheduling.
- Workload: the Persistent mode accepts **1–100 requests and 1–10 seeds**, running both policies as matched trajectory pairs. The existing CLI study defaults to 100 requests × 10 seeds (0–9) × 2 policies = 20 trajectories / 10 matched pairs. Sampling is independent uniform with replacement over sorted initial bin IDs; Resolve all lists before either treatment starts using a locally owned `random.Random(seed)` and `randrange(len(bin_ids))`. Store generator ID, Python version, full resolved lists and hashes. Saved lists, not the seed alone, are authoritative replay inputs. Do not expose lists or RNG state to Policy.
- Treatments: `nearest_stack_v1` and `emptiest_stack_v1`, same definitions as Independent Retrieval. Return uses a fixed rule and never consults relocation Policy.
- Stops and profiling: first run 2–10-task correctness workloads, then profile a complete 100-task trajectory for both policies and backend replay (wall time, peak memory, trace size and seek latency). Select and record a common simulated horizon and wall safety budget with documented headroom before launching the 20-trajectory study; no fixed 120-second limit or 1,000-task infrastructure requirement. Do not inherit the 600,000 ms Independent Retrieval horizon silently. If limits change, version the study controls and rerun both members of affected pairs. Wall compute time is diagnostic, not the research cost metric.
- Pair unit: scenario + exact workload + model/lifecycle/metric definitions + stop rules + recorded runtime versions, excluding policy and unique run IDs. Ten seeds yield ten matched trajectory pairs, not 1,000 independent task samples per policy. Seed sensitivity alone does not establish robustness across layouts or occupancy.

### Task lifecycle and return semantics

At task start, find the requested bin in the **current** stack membership. Capture that stack as `source_at_start`, its current depth and start event/time. It is unrelated to where the bin lived in the initial fixture. The returned bin goes on top of this captured stack. This `return_to_source_at_task_start_v1` rule is a controlled treatment assumption for Persistent Tasks, not a general return-placement rule. Blockers remain in their relocation destinations.

1. Relocate blockers using the current observation and the selected policy; each blocker transfer includes its existing retract phase.
2. Retrieve target to WS. WS Release transfers custody to WS and records `retrieval_delivered`; it does not end Persistent Tasks.
3. With robot still at dock, empty and gripper at z=1, claim the captured source stack's return slot and lock WS. Grip at WS transfers custody from WS to robot at completion. No service delay or invented zero-duration lowering phase is added; Grip itself retains its physical duration.
4. RaiseLoaded to z=5; travel via the dock edge and X-then-Y grid path; LowerLoaded to the captured stack's current height+1; Release onto its top. Return Release clears destination claim, then RetractEmptyGripper to z=5 clears the WS source lock.
5. Record `task_completed` after retract. Robot remains above the source stack, raised and empty; WS, claims, locks and active operation are empty. All 27 bins are in the grid. This is the next task's exact starting state; no robot teleport or world reset.

Independent Retrieval still stops at step 2. Persistent Tasks counts final retract even on the last task so all completed tasks have the same boundary. Use globally unique operation/phase IDs within a trajectory; do not restart `o0` / `p0` per task because Domain rejects repeated phase completion IDs.

At every physical boundary, all bins have exactly one custody across grid/robot/WS. During WS or robot custody, grid occupancy can be 26; at every task completion it is 27. Return capacity is available because target left its captured source and no new task runs concurrently; Domain must nevertheless validate the claim and release. This argument depends on the fixed single-robot lifecycle and is not a generic capacity guarantee.

### Timing and metric definitions

Define task i timestamps `s_i` (start), `w_i` (WS Release), `r_i` (return Release) and `e_i` (final retract complete). Persist timestamps and stable logical event references as compact metric provenance; their referenced phase records are regenerated for replay and need not be stored.

| Metric | Definition |
| --- | --- |
| Retrieval latency | `w_i - s_i`, nullable until WS Release completes. |
| Return leg | `e_i - w_i`, includes WS Grip, return motion, Release and final retract. Nullable until task completion. |
| Task cycle cost | `e_i - s_i`, nullable until completion. This is the primary full-cycle cost. |
| Cumulative elapsed time at k | `e_k - s_1`; equals sum of completed cycle costs because there is no idle/service time. Trajectory completion time exists only when all requested tasks finish. |
| Blocker relocations | Completed blocker Release count with task/event references. Return transfer is a distinct purpose, excluded from blocker counts. |
| Components | Completed empty/loaded XY, vertical and grip/release durations and distances, attributed to task and retrieval/return purpose. On successful trajectories their durations sum to final elapsed time. |
| Distribution / evolution | Retrieval and cycle mean, median, p90, p95 and max over completed tasks; quantiles use sorted rank `ceil(p*n)` (1-based). Also record task-by-task cumulative costs and relocations, ten fixed windows 1–10,…,91–100 and trailing 10-task means (first nine use available prefix counts). Report across-seed paired mean, sample standard deviation, median and min/max with n. Task distributions are descriptive, not independent replicates. No warm-up is discarded. Partial windows retain actual counts. |
| Inventory evolution | At each task boundary, persist compact stack-height/free-capacity vectors and a depth histogram over all bins; top-accessible bin count equals nonempty-stack count. Include task-start source/depth. These observables describe inventory evolution without storing full bin membership snapshots; exact membership is regenerated by replay. |
| Matched delta | Emptiest minus Nearest cumulative cycle time and blocker relocations for each complete trajectory pair. Show every pair plus aggregate descriptive statistics; task observations are correlated. |

Record initial depth once as scenario metadata and **task-start depth** for each task. The latter is treatment-dependent; grouping by it is descriptive, not a matched baseline. Do not reuse Independent Retrieval's source/depth equality requirement for Persistent Tasks pairing. A 1-task Persistent Tasks retrieval prefix should match Independent Retrieval's normalized physical trace through WS Release, while its total cycle necessarily also includes return.

Analytical acceptance oracle (not an executed Persistent Tasks result): a single B03 request from the initial scene has an 11,000 ms Independent Retrieval retrieval prefix plus 10,000 ms return/retract, so its Persistent Tasks cycle should be 21,000 ms for either policy. The return consists of WS Grip 1,000 + RaiseLoaded 4,000 + two XY edges 2,000 + LowerLoaded 1,000 + Release 1,000 + final Retract 1,000 ms. This also detects a missing final retract or an artificial extra WS lowering phase.

### Stops, failures and denominators

Use explicit run outcomes: completed, invalid_input, infeasible, policy_error, censored, timed_out, stalled or model_error. Publication/read/validation failures are `artifact_error` in the experiment index, even when execution finished. Persist last trustworthy logical boundary/time, outcome/reason and pending phase ID/elapsed progress as compact stop metadata; keep snapshots transient during execution/replay; never pretend partial handling completed or roll custody back for a clean display.

After the first non-completed task, stop that trajectory: no task skipping, automatic retries, reseeding or reset. Store planned, started, delivered-to-WS, fully completed, failed/interrupted and not-started task counts separately, with outcome/reason. A task interrupted in return can count as delivered but not completed. Report task failure/interruption count over started tasks and non-completed trajectory count over all planned trajectories; include explicit denominators and distinguish artifact errors from physical/model failures.

A valid cost pair requires two published, validated, fully completed trajectories with matching controls. Exclude incomplete pairs from full-horizon delta, retain them in planned-pair and failure counts, and show exclusion reasons. Prefix metrics may be inspected only with explicit observed horizon/count; they cannot be silently substituted into the primary comparison. Evidence integrity and research eligibility are separate fields; a trustworthy censored artifact is still ineligible for a complete-pair delta.

## 5. Durable results and deterministic re-simulation

Use an explicit Persistent Tasks result schema such as `asrs-persistent-result-v1` with versioned lifecycle, return, metric and digest definitions. Existing `asrs-independent-run-v1` Independent Retrieval ledger artifacts, validation, storage and replay remain compatible. Do not migrate Independent Retrieval onto Persistent Tasks storage as part of this work.

### Durable record

Persist a complete **Run Specification**: full resolved initial scenario/state and hash; ordered requests and hash (seed alone is insufficient); generator provenance; relocation and return strategy IDs/configuration; all physical/timing parameters; stop rules; Python/salabim runtime versions. Policies are identified by their declared IDs. There is no source tree fingerprint or historical code checkout.

Persist the **result**: per-task timestamps/costs, blocker counts, compact inventory observables from §4, aggregate metrics, all outcomes/denominators, eligibility, stop metadata and normalized metrics/state/event digests. The terminal-state digest covers authoritative custody, pose, claims, locks and active phase state. The event digest covers canonical ordered logical events, decisions/proposals and physical phase boundaries from t=0; task boundary state digests can be retained as compact localization aids, without storing states. Specify canonical serialization, digest algorithm/version and field exclusions. Stream the digest and metric reduction during ordinary headless execution; retaining the complete ledger in memory or on disk is not required.

Result hashes bind specification and metrics. Atomically publish the compact immutable record; comparison index links every policy/seed slot to run ID, result digest, availability and outcome. No persisted full event ledger, per-step snapshots, animation frames or checkpoints are baseline requirements. A failed publication remains an explicit index failure.

### Replay and verification

1. Load and validate the exact saved specification/result, then rerun with the current implementation. Verify actual metrics, state and event digests before exposing an animation trace.
2. Re-run the **same backend simulator** from the saved initial state and requests, enabling a transient trace sink. It emits task boundaries, decisions, authoritative phase intervals/poses and custody needed for inspection. No policy, timing, legality or simulation logic is duplicated in the viewer.
3. Compare normalized per-task/aggregate metrics, terminal state and ordered event digests with the saved result. Ignore run IDs and wall-clock metadata; keep simulated times, task order, decisions and physical effects. A mismatch is **not verified**, with expected/actual digests and reason; never rewrite the original result or display it as a verified reproduction.
4. On a verified trace, interpolate between authoritative phase boundaries and seek/select tasks in the regenerated trace. Trace generation may run from t=0 for each replay session; within-session navigation uses that transient trace. A task-aware viewer shows captured source/depth, retrieval versus return, inventory evolution and matched cumulative/window costs.

Determinism acceptance: identical resolved specification and current implementation reproduce normalized metrics, state and event digests across repeated runs and reversed treatment execution. Include negative tests for changed inputs and mismatched replay outputs. Original result integrity, simulation reproduction status and study eligibility are separate concepts.

**Wall-budget interruption:** host timing is nondeterministic. Persist the observed simulated cutoff (completed logical event ordinal/time and partial phase elapsed progress) alongside the original safety-stop rule. Re-simulation of such a result is bounded by that recorded cutoff and validates only its observed prefix digests/metrics/state. It does not claim to reproduce when the host timeout would fire. If the prefix cannot be regenerated or metadata is insufficient, mark replay not verified. No checkpoint or stored full state is needed to regenerate the prefix. Determinism gates for completed/horizon-censored runs use their deterministic task/horizon stop boundary. Wall-interrupted runs remain excluded from full-study paired cost.

Trade-off: compact durable evidence reduces storage coupling but requires replay compute and may fail verification after behavior changes. Record actual re-simulation/seek cost when profiling; propose optional trace caching or checkpoints only if these measurements justify them. Do not build an Event Store or checkpoint subsystem upfront.

## 6. Current integration and checks

The [comparison workspace](COMPARISON_WORKSPACE.md) is the browser entry point. `POST /api/persistent/comparisons` accepts a seed list and 1–500 tasks and calls the existing paired evaluator. All selected policies share the same saved workload and physical controls. Optional `include_random` adds `random_legal_stack_v2` with an independent nonnegative `policy_seed`; Random − Nearest eligibility/statistics are separate from the original heuristic pair. Independent Retrieval and the controlled sensitivity matrix remain two-policy studies. The existing multi-seed CLI/API study remains available. The browser starts multi-seed results at Study Overview, displaying paired mean and SD across valid trajectories, then opens one trajectory for task diagnostics.

The focused browser check runs a real 100-task comparison, reads paired rows and both curves, verifies desktop viewport fit, replays the selected task under both policies to its recorded end, and reopens the saved result. Existing Python checks cover runtime determinism, pairing, failures, denominators and backend replay. [README](../README.md) lists the current commands. Old standalone-page browser checks and instructions have been removed.

## Extension boundaries

The return rule in this lifecycle is return-to-source-at-task-start. Order release,
sequencing and other return placements belong to the separate
[operating-day lifecycle](OPERATING_DAYS.md). Variable geometry, SKU/order models and
multiple robots are future research, not current capabilities. Any new action must define its legality,
observation and completion boundary before it becomes an experiment treatment.

Controlled occupancy/demand/horizon comparisons are implemented; see
[Controlled study](CONTROLLED_STUDY.md) for configuration and reproduction.
The [training environment](TRAINING_ENVIRONMENT.md) uses the same executor and
raw timing. The [code structure](CODE_STRUCTURE.md) separates policy inference
from episode orchestration without introducing a second simulator.

Relocation algorithms live in `src/asrs/strategies/relocation.py`. The fixed return
decision is `ReturnToTaskSource` in `src/asrs/strategies/return_placement.py`; the
lifecycle resolves its destination and the executor performs the transfer. See
[Code structure](CODE_STRUCTURE.md) for the shared heuristic/NN strategy interface.
