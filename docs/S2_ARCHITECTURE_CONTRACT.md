# S2 — Persistent single-robot experiment: architecture review and contract

**2026-11-09 · Proposed design / Not Implemented.** Owner requested continuation after ABC merged. This delivers the S2-driven architecture review described in the handoff: coupling inventory, necessary refactor boundaries and experiment contract. Runtime implementation follows review of these boundaries/defaults. It does not declare S2 results or M1 owner acceptance.

## 1. Decision and verified baseline

**Recommendation: Go for the bounded S2 design below.** Use S2 to separate task lifecycle from physical transfers and run termination. Keep one Domain writer and one salabim execution core for M1 and S2. A general simulation framework, configurable geometry and new optimization algorithms are unnecessary for this question.

Integration PR #12 is merged. `git fetch origin` and `gh pr view 12 --json state,mergedAt,url` confirmed `origin/main` at `91d2981` and merge time 2026-11-09 10:00:28 Taipei. This design branches from that commit. The source references below describe that baseline, before refactoring.

Research question A01: **For the same initial inventory and external sequence of bin requests, how do Nearest and Emptiest relocation choices change inventory trajectories and cumulative retrieval/return cost?** M1's 27 independent target pairs cannot answer this question.

The agreed direction is persistent state, one robot, retrieval followed by return to the task's source stack, and matched external demand. Numerical defaults below are proposed reproducible starting values, not measured research conclusions.

## 2. Coupling inventory — confirmed as built

| Source at baseline | Observed behavior | S2 consequence / required action |
| --- | --- | --- |
| [`World.__post_init__`](../src/asrs/domain.py#L48) | Requires nine stacks of capacity four, fixed coordinates/start/dock and model ID. | Keep this validation for the first S2 fixture. Arbitrary layouts are not necessary to test persistence. |
| [`World.complete`](../src/asrs/domain.py#L158) | WS Release sets `terminal='completed'`; `start` rejects phases after terminal. | Physical release must cease deciding the whole run's outcome. An explicit M1 lifecycle still ends at that same boundary. |
| [`World.reserve` / `start` / `complete`](../src/asrs/domain.py#L80) | Source must be a stack; Grip reads/pops stack membership. There is no WS pickup. | Add validated WS-source claims, Grip and lock cleanup. Clearing `terminal` alone cannot implement return. |
| [`run_trial`](../src/asrs/runner.py#L35) | Creates World, clock, nested DES component, recorder, decisions, metrics and terminal evidence together. `source` is captured once. | Extract shared transfer/phase execution and recording; resolve source and depth anew at each task start while retaining World, clock, revisions and robot pose. |
| [`proposal(world, ordered)`](../src/asrs/runner.py#L141) | Injection hook receives the mutable World; built-in policies sort copies with fixed IDs. | Policy gets detached immutable observations; Domain revalidates proposal revision and legality before reserving. Preserve existing sorting keys. |
| [`phase` / `metrics`](../src/asrs/runner.py#L80) | Intervals close over trial source; metrics have one completion reference and `m1-metrics-v1`. | Pass each operation's actual source/destination explicitly; attach task IDs and add separate S2 metric definitions. |
| [`evaluate` / `pair_key`](../src/asrs/evaluation.py#L18) | 54 calls each create a fresh world; source/depth must match across each M1 pair. | S2 compares entire trajectories; realized source/depth are outcomes and can differ across treatments. Preserve M1 evaluator behavior. |
| [`validate_artifact`](../src/asrs/artifacts.py#L15) | Only `asrs-run-v1`; successful run requires target at WS and sum of phases equal completion time. | Introduce an explicit S2 schema and validator. A returned target cannot be represented honestly as an M1 successful artifact. Reuse exclusive atomic publication. |
| [`api.py`](../src/asrs/api.py#L28), [`main.ts`](../web/src/main.ts#L7), [`evidence.ts`](../web/src/evidence.ts#L7) | M1-only inputs, one target per artifact and v1-only replay validation. | Keep M1 consumers compatible; later add explicit S2 entry, task-aware artifact types, inspection and validation. Never label an S2 artifact v1 just to load it. |

The existing domain conservation checks, reservation capacity checks, X-then-Y paths, per-phase evidence and exclusive artifact publication are useful foundations. Their presence does not establish WS pickup or persistent-task correctness.

## 3. Necessary refactor boundaries — proposed

```mermaid
flowchart TD
    E[Experiment definition: scenario, workload, treatments, stops] --> L[Task lifecycle: M1 retrieval or S2 retrieval and return]
    L --> X[Shared salabim transfer and phase executor]
    X --> D[Domain: validation and only state writer]
    D --> W[(Persistent world and custody)]
    D --> O[Detached immutable current observation]
    O --> P[Relocation policy]
    P -->|revision and destination proposal| D
    X --> R[Recorder: task events, decisions, intervals, snapshots]
    R --> A[Versioned immutable run evidence]
    A --> C[Comparison and analysis]
    A --> V[Read-only replay and inspection]
```

| Boundary | Authority / minimum change | Preserve |
| --- | --- | --- |
| Physical state | Domain alone changes stack/robot/WS custody and claims at validated phase completions. Support stack→stack, stack→WS and WS→stack transfers. | Exactly-one bin custody, capacity/pose checks, source locks and rejection before mutation. |
| Execution | One shared salabim phase/transfer implementation; parameterized operation endpoints and task context. One environment per trajectory. | Timing parameters, dock path, positive-duration phases, partial interval truth. No second S2 simulator. |
| Task lifecycle | M1 completes on WS Release. S2 records retrieval at WS, performs return and finishes each task ready for the next one. Run controller owns final outcome. | M1 terminal snapshot and completion reference remain at WS Release; no extra M1 retract. |
| Policy | `select(observation) → proposal`; detached immutable candidate tuples containing stack/free/distance/rank and current revision. Optional current task/bin metadata; no World reference, DES handle or future workload. | Nearest key `(distance, rank)`; Emptiest key `(-free, distance, rank)`. Domain validates membership/revision, then claims capacity. |
| Experiment | Stores scenario, exact workload, treatments, definitions and stops; launches independent treatment trajectories. | Fresh World per policy/seed; no state sharing between treatments or replications. |
| Evidence/metrics | Recorder captures authoritative events; metric projections reference events. M1 and S2 validators dispatch on explicit schema. | Existing v1 files remain readable; immutable run IDs and exclusive publication. |

Module names are implementation choices. A small `policies` module and shared executor can express these boundaries without introducing registries, generalized resource managers or a plugin SDK. The M1 wrapper must call the extracted executor; implementing a parallel S2 loop while leaving duplicated M1 phase logic would fail the reuse objective.

## 4. S2 experiment contract — proposed

### Scenario, demand and treatments

- Initial scenario: exact `m1-grid27-v1` mapping, all 27 stable bin IDs, 3×3×4 grid, R0 and W0, existing synthetic physical timing/path parameters. Record full scenario and hash. Inventory membership and robot pose persist between tasks.
- Demand: closed sequential requests, all ready at t=0, served in list order. Start request i+1 only when i's return and final retract complete. No service delay, arrivals, replenishment, SKU substitution or idle scheduling.
- Starting workload: 1,000 requests per trajectory, independent uniform sampling with replacement over sorted initial bin IDs; proposed seeds 0–9. Resolve all lists before either treatment starts using a locally owned `random.Random(seed)` and `randrange(len(bin_ids))`. Store generator ID, Python version, full resolved lists and hashes. Saved lists, not the seed alone, are authoritative replay inputs. Do not expose lists or RNG state to Policy.
- Treatments: `nearest_stack_v1` and `emptiest_stack_v1`, same definitions as M1. Return uses a fixed rule and never consults relocation Policy.
- Proposed stops: 600,000,000 simulated ms and 120 wall seconds per trajectory, recorded identically for both treatments. These are protective limits, not operating targets. The 600,000 ms M1 default must not silently truncate a long run. Short deterministic workloads are used for correctness tests.
- Pair unit: scenario + exact workload + model/lifecycle/metric definitions + stop rules + implementation/dependency identity, excluding policy and unique run IDs. Ten seeds yield ten matched trajectory pairs, not 10,000 independent observations. Seed sensitivity alone does not establish robustness across layouts or occupancy.

### Task lifecycle and return semantics

At task start, find the requested bin in the **current** stack membership. Capture that stack as `source_at_start`, its current depth and start event/time. It is unrelated to where the bin lived in the initial fixture. The returned bin goes on top of this captured stack. Blockers remain in their relocation destinations.

1. Relocate blockers using the current observation and the selected policy; each blocker transfer includes its existing retract phase.
2. Retrieve target to WS. WS Release transfers custody to WS and records `retrieval_delivered`; it does not end S2.
3. With robot still at dock, empty and gripper at z=1, claim the captured source stack's return slot and lock WS. Grip at WS transfers custody from WS to robot at completion. No service delay or invented zero-duration lowering phase is added; Grip itself retains its physical duration.
4. RaiseLoaded to z=5; travel via the dock edge and X-then-Y grid path; LowerLoaded to the captured stack's current height+1; Release onto its top. Return Release clears destination claim, then RetractEmptyGripper to z=5 clears the WS source lock.
5. Record `task_completed` after retract. Robot remains above the source stack, raised and empty; WS, claims, locks and active operation are empty. All 27 bins are in the grid. This is the next task's exact starting state; no robot teleport or world reset.

M1 still stops at step 2. S2 counts final retract even on the last task so all completed tasks have the same boundary. Use globally unique operation/phase IDs within a trajectory; do not restart `o0` / `p0` per task because Domain rejects repeated phase completion IDs.

At every physical boundary, all bins have exactly one custody across grid/robot/WS. During WS or robot custody, grid occupancy can be 26; at every task completion it is 27. Return capacity is available because target left its captured source and no new task runs concurrently; Domain must nevertheless validate the claim and release. This argument depends on the fixed single-robot lifecycle and is not a generic capacity guarantee.

### Timing and metric definitions

Define task i timestamps `s_i` (start), `w_i` (WS Release), `r_i` (return Release) and `e_i` (final retract complete). Store event references as well as timestamps.

| Metric | Definition |
| --- | --- |
| Retrieval latency | `w_i - s_i`, nullable until WS Release completes. |
| Return leg | `e_i - w_i`, includes WS Grip, return motion, Release and final retract. Nullable until task completion. |
| Task cycle cost | `e_i - s_i`, nullable until completion. This is the primary full-cycle cost. |
| Cumulative elapsed time at k | `e_k - s_1`; equals sum of completed cycle costs because there is no idle/service time. Trajectory completion time exists only when all requested tasks finish. |
| Blocker relocations | Completed blocker Release count with task/event references. Return transfer is a distinct purpose, excluded from blocker counts. |
| Components | Completed empty/loaded XY, vertical and grip/release durations and distances, attributed to task and retrieval/return purpose. On successful trajectories their durations sum to final elapsed time. |
| Distribution / evolution | Retrieval and cycle mean, median, p90, p95 and max over completed tasks; quantiles use sorted rank `ceil(p*n)` (1-based). Also record ten fixed windows 1–100,…,901–1000, cumulative costs and relocations. No warm-up is discarded. Partial windows retain actual counts. |
| Matched delta | Emptiest minus Nearest cumulative cycle time and blocker relocations for each complete trajectory pair. Show every pair plus aggregate descriptive statistics; task observations are correlated. |

Record initial depth once as scenario metadata and **task-start depth** for each task. The latter is treatment-dependent; grouping by it is descriptive, not a matched baseline. Do not reuse M1's source/depth equality requirement for S2 pairing. A 1-task S2 retrieval prefix should match M1's normalized physical trace through WS Release, while its total cycle necessarily also includes return.

Analytical acceptance oracle (not an executed S2 result): a single B03 request from the initial scene has an 11,000 ms M1 retrieval prefix plus 10,000 ms return/retract, so its S2 cycle should be 21,000 ms for either policy. The return consists of WS Grip 1,000 + RaiseLoaded 4,000 + two XY edges 2,000 + LowerLoaded 1,000 + Release 1,000 + final Retract 1,000 ms. This also detects a missing final retract or an artificial extra WS lowering phase.

### Stops, failures and denominators

Use explicit run outcomes: completed, invalid_input, infeasible, policy_error, censored, timed_out, stalled or model_error. Publication/read/validation failures are `artifact_error` in the experiment index, even when execution finished. Preserve last trustworthy snapshots and pending phase; never pretend partial handling completed or roll custody back for a clean display.

After the first non-completed task, stop that trajectory: no task skipping, automatic retries, reseeding or reset. Store planned, started, delivered-to-WS, fully completed, failed/interrupted and not-started task counts separately, with outcome/reason. A task interrupted in return can count as delivered but not completed. Report task failure/interruption count over started tasks and non-completed trajectory count over all planned trajectories; include explicit denominators and distinguish artifact errors from physical/model failures.

A valid cost pair requires two published, validated, fully completed trajectories with matching controls. Exclude incomplete pairs from full-horizon delta, retain them in planned-pair and failure counts, and show exclusion reasons. Prefix metrics may be inspected only with explicit observed horizon/count; they cannot be silently substituted into the primary comparison. Evidence integrity and research eligibility are separate fields; a trustworthy censored artifact is still ineligible for a complete-pair delta.

## 5. Immutable evidence and replay contract — proposed

Use a separate schema such as `asrs-trajectory-v1`, with S2-specific lifecycle/metrics version IDs, rather than changing the meaning of `asrs-run-v1` or reusing M1 `completion_ms` for a return cycle.

A trajectory artifact contains:

- Manifest: run ID, experiment/pair identity, full scenario and hash, full resolved workload and hash, generator provenance, treatment ID, lifecycle/return rule, physical model, units, stops, implementation/dependency identity.
- One ordered ledger from t=0, monotonic time/revision and globally unique sequence/operation/phase IDs. Each task/operation/decision includes `task_id` or index; events distinguish task start, retrieval delivery, return delivery, task completion and run terminal.
- Physical intervals with actual source/destination, purpose (`blocker`, `target`, `return`), pose/custody boundaries, planned due time, actual completion and event references. Snapshot copies remain detached from the mutable World.
- Per-task and whole-trajectory metrics, validity/outcome/reason, pending phase and final trustworthy event. Hashes cover workload, task boundaries and metrics as well as physical records.

Publish a whole terminal trajectory once using the existing exclusive atomic store primitive; do not mutate an M1 artifact to append tasks. Comparison index links each policy/seed slot to its exact run ID/digest, outcome and availability. Resolve schema before dispatching validators and replay; old M1 import continues to work and unsupported S2 must be rejected explicitly until supported.

Research UX must show task selection, captured source/depth, retrieval versus return, cumulative costs/windows and matched run links. It reads recorded task boundaries and snapshots. Seeking to an arbitrary task must not regenerate the preceding workload or run a frontend simulation. Headless delivery should already carry this information to avoid costly evidence rework when replay is added.

## 6. Implementation sequence and acceptance evidence

1. **Shared core + M1 regression:** extract phase/transfer execution, detached Policy observation and explicit lifecycle ownership. Preserve all existing M1 tests, normalized B00 ledger/metrics and old artifact validation. M1 wrapper uses the same executor intended for S2.
2. **S2 headless end to end:** add WS pickup, persistent task lifecycle, saved workload, trajectory recorder/validator, CLI entry and paired evaluator. Produce actual success and partial-return evidence, including replay-ready task references; no claim of complete research UX yet.
3. **Research replay + comparison:** add explicit S2 API/controls, task navigation, inventory evolution and matched cumulative/window analysis to the existing viewer. Validate real rendered WS return and cross-task custody. S2 end-to-end acceptance includes this consumer work.

| Necessary check | Evidence required before claiming the corresponding capability |
| --- | --- |
| M1 compatibility | Existing Python tests; unchanged normalized M1 artifacts including B00 55,000 / 67,000 ms and 54-slot evaluation; frontend build and existing browser workflows after runtime refactor. |
| Shared execution | Source inspection plus trace comparison showing M1 and S2 use the same phase/transfer executor; no copied timing/legality implementation. |
| Lifecycle/conservation | At least two requests, including repeated B00: only one world/clock, current source/depth, no reset, WS→robot→source custody, all 27 bins and no active claims at task completion. Use B00 then B03 to prove task-start source is resolved after relocation, and hand-check one short cycle against the phase ledger. |
| Decisions | Immutable observation rejects attempted nested mutation; stale/illegal proposals cause typed failure before custody mutation; no future list/World exposed; original policy keys unchanged. |
| Censor/failure truth | Stops during WS Grip and return motion preserve actual custody/pose and pending phases; completed boundary at exact horizon succeeds; no tasks after first failure. Index retains corrupt/unavailable publication and incomplete-pair denominators. |
| Pairing/reproducibility | Repeated/reversed treatment execution has identical normalized evidence on successful trajectories; independent worlds; tampered workload/model/stops rejected; source/depth divergence allowed. IDs/wall measurements excluded from normalized digest, deterministic evidence retained. |
| Analysis reconciliation | Ledger counts equal blocker counts; successful phase durations equal trajectory time; per-task costs sum to cumulative time; delta sign, windows, partial denominators and quantiles checked on short known data. |
| Research UX | Real backend S2 artifact → task navigation → return/next-task replay, immutable seek/reset and saved-run links; existing M1 browser flows still pass. |

Fixed geometry and synthetic timing remain limitations. Occupancy/layout sweeps, skewed demand, inferential confidence intervals, return-placement optimization, SKU/order semantics, multiple robots and generalized frameworks are deferred. An initial ten-seed comparison supports only this recorded fixture and demand distribution; no policy ranking is asserted before experiments run.

## 7. Checks performed for this review

At the unchanged runtime tree based on `91d2981`:

- `uv run --locked pytest -q`: **43 passed**, one existing Starlette/AnyIO deprecation warning. This establishes the current Python regression baseline, not S2 correctness.
- `npm run build --prefix web`: TypeScript/Vite passed, with the existing ~533 kB bundle advisory. Local Markdown links and code line anchors checked; `git diff --check` passed. No new browser execution or S2 experiment is claimed by this design document.

Skills used: `engineering-scope-review` and `semantic-boundary-review`. Actual observations: fixed geometry need not be generalized for A01; WS pickup is missing; source/depth become treatment outcomes; physical release and run completion need distinct owners. These skills helped narrow the necessary design changes; this task produced no concrete evidence that their instructions themselves need revision.
