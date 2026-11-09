# S2 — Persistent single-robot experiment: architecture review and contract

**2026-11-09 · Implemented / Review Pending.** Owner authorized end-to-end S2 execution after the [plan review direction](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/14#issuecomment-6731196844). Shared execution, persistent 100×10 study, compact results and verified re-simulation research UX are implemented. [Actual results, commands, profiling and rendered evidence](../evidence/S2_RESULTS.md). This does not declare owner acceptance or authorize automatic Merge; S3/S4/DOE remain future research.

## 1. Decision and verified baseline

**Implemented scope:** Use S2 to separate task lifecycle from physical transfers and run termination. Keep one Domain writer and one salabim execution core for M1 and S2. A general simulation framework, configurable geometry and new optimization algorithms are unnecessary for this question.

Integration PR #12 is merged. This branch incorporates latest `main` at `6e66dd9`, including PR #13 and removal of retired local Issue drafts. The inventory below describes the pre-refactor baseline; pinned source links retain its meaning. Current implementation and validation are documented in the results report.

Research question A01: **For the same initial inventory and external sequence of bin requests, how do Nearest and Emptiest relocation choices change inventory trajectories and cumulative retrieval/return cost?** M1's 27 independent target pairs cannot answer this question.

The agreed direction is persistent state, one robot, retrieval followed by return to the task's source stack, and matched external demand. The initial study size and controlled return rule are owner-directed. Seeds 0–9 and uniform demand produced the first recorded study: 20 completed trajectories, ten valid pairs, verified normalized digests; conclusions remain fixture-conditional.

## 2. Coupling inventory — confirmed as built

| Source at baseline | Observed behavior | S2 consequence / required action |
| --- | --- | --- |
| [`World.__post_init__`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/domain.py#L48) | Requires nine stacks of capacity four, fixed coordinates/start/dock and model ID. | Keep this validation for the first S2 fixture. Arbitrary layouts are not necessary to test persistence. |
| [`World.complete`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/domain.py#L158) | WS Release sets `terminal='completed'`; `start` rejects phases after terminal. | Physical release must cease deciding the whole run's outcome. An explicit M1 lifecycle still ends at that same boundary. |
| [`World.reserve` / `start` / `complete`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/domain.py#L80) | Source must be a stack; Grip reads/pops stack membership. There is no WS pickup. | Add validated WS-source claims, Grip and lock cleanup. Clearing `terminal` alone cannot implement return. |
| [`run_trial`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/runner.py#L35) | Creates World, clock, nested DES component, recorder, decisions, metrics and terminal evidence together. `source` is captured once. | Extract shared transfer/phase execution and recording; resolve source and depth anew at each task start while retaining World, clock, revisions and robot pose. |
| [`proposal(world, ordered)`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/runner.py#L141) | Injection hook receives the mutable World; built-in policies sort copies with fixed IDs. | Policy gets detached immutable observations; Domain revalidates proposal revision and legality before reserving. Preserve existing sorting keys. |
| [`phase` / `metrics`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/runner.py#L80) | Intervals close over trial source; metrics have one completion reference and `m1-metrics-v1`. | Pass each operation's actual source/destination explicitly; attach task IDs and add separate S2 metric definitions. |
| [`evaluate` / `pair_key`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/evaluation.py#L18) | 54 calls each create a fresh world; source/depth must match across each M1 pair. | S2 compares entire trajectories; realized source/depth are outcomes and can differ across treatments. Preserve M1 evaluator behavior. |
| [`validate_artifact`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/artifacts.py#L15) | Only `asrs-run-v1`; successful run requires target at WS and sum of phases equal completion time. | Introduce an explicit S2 schema and validator. A returned target cannot be represented honestly as an M1 successful artifact. Reuse exclusive atomic publication for compact results, not mandatory full traces. |
| [`api.py`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/src/asrs/api.py#L28), [`main.ts`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/web/src/main.ts#L7), [`evidence.ts`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/6e66dd9/web/src/evidence.ts#L7) | M1-only inputs, one target per artifact and v1-only replay validation. | Keep M1 consumers compatible; later add explicit S2 entry, task-aware artifact types, inspection and validation. Never label an S2 artifact v1 just to load it. |

The existing domain conservation checks, reservation capacity checks, X-then-Y paths, per-phase evidence and exclusive artifact publication are useful foundations. Their presence does not establish WS pickup or persistent-task correctness.

## 3. Shared runtime boundaries

```mermaid
flowchart TD
    E[Experiment definition: scenario, workload, treatments, stops] --> L[Task lifecycle: M1 retrieval or S2 retrieval and return]
    L --> X[Shared salabim transfer and phase executor]
    X --> D[Domain: validation and only state writer]
    D --> W[(Persistent world and custody)]
    D --> O[Detached immutable current observation]
    O --> P[Relocation policy]
    P -->|revision and destination proposal| D
    X --> R[Online metrics and normalized digest reducer]
    R --> A[Durable run specification and compact result]
    A --> C[Comparison and analysis]
    A --> B[Backend re-simulation with pinned implementation]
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
| Execution | One shared salabim phase/transfer implementation; parameterized operation endpoints and task context. One environment per trajectory. | Timing parameters, dock path, positive-duration phases, partial interval truth. No second S2 simulator. |
| Task lifecycle | M1 completes on WS Release. S2 records retrieval at WS, performs return and finishes each task ready for the next one. Run controller owns final outcome. | M1 terminal snapshot and completion reference remain at WS Release; no extra M1 retract. |
| Policy | `select(observation) → proposal`; detached immutable candidate tuples containing stack/free/distance/rank and current revision. Optional current task/bin metadata; no World reference, DES handle or future workload. | Nearest key `(distance, rank)`; Emptiest key `(-free, distance, rank)`. Domain validates membership/revision, then claims capacity. |
| Experiment | Stores scenario, exact workload, treatments, definitions and stops; launches independent treatment trajectories. | Fresh World per policy/seed; no state sharing between treatments or replications. |
| Evidence/metrics | An online reducer consumes authoritative events for metrics and digests; an optional runtime trace sink captures transient intervals for replay. Persist Run Specification and compact results. M1 and S2 validators dispatch on explicit schema. | Existing v1 files remain readable; immutable run IDs and exclusive result publication. No mandatory S2 event store or full snapshot archive. |

Module names are implementation choices. A small `policies` module and shared executor can express these boundaries without introducing registries, generalized resource managers or a plugin SDK. The M1 wrapper must call the extracted executor; implementing a parallel S2 loop while leaving duplicated M1 phase logic would fail the reuse objective.

## 4. S2 experiment contract

### Scenario, demand and treatments

- Initial scenario: exact `m1-grid27-v1` mapping, all 27 stable bin IDs, 3×3×4 grid, R0 and W0, existing synthetic physical timing/path parameters. Record full scenario and hash. Inventory membership and robot pose persist between tasks.
- Demand: closed sequential requests, all ready at t=0, served in list order. Start request i+1 only when i's return and final retract complete. No service delay, arrivals, replenishment, SKU substitution or idle scheduling.
- Starting workload: **100 requests per trajectory × 10 seeds × 2 policies = 20 trajectories / 10 matched pairs**, independent uniform sampling with replacement over sorted initial bin IDs; seeds 0–9. Resolve all lists before either treatment starts using a locally owned `random.Random(seed)` and `randrange(len(bin_ids))`. Store generator ID, Python version, full resolved lists and hashes. Saved lists, not the seed alone, are authoritative replay inputs. Do not expose lists or RNG state to Policy.
- Treatments: `nearest_stack_v1` and `emptiest_stack_v1`, same definitions as M1. Return uses a fixed rule and never consults relocation Policy.
- Stops and profiling: first run 2–10-task correctness workloads, then profile a complete 100-task trajectory for both policies and backend replay (wall time, peak memory, trace size and seek latency). Select and record a common simulated horizon and wall safety budget with documented headroom before launching the 20-trajectory study; no fixed 120-second limit or 1,000-task infrastructure requirement. Do not inherit the 600,000 ms M1 horizon silently. If limits change, version the study controls and rerun both members of affected pairs. Wall compute time is diagnostic, not the research cost metric.
- Pair unit: scenario + exact workload + model/lifecycle/metric definitions + stop rules + implementation/dependency identity, excluding policy and unique run IDs. Ten seeds yield ten matched trajectory pairs, not 1,000 independent task samples per policy. Seed sensitivity alone does not establish robustness across layouts or occupancy.

### Task lifecycle and return semantics

At task start, find the requested bin in the **current** stack membership. Capture that stack as `source_at_start`, its current depth and start event/time. It is unrelated to where the bin lived in the initial fixture. The returned bin goes on top of this captured stack. This `return_to_source_at_task_start_v1` rule is a controlled treatment assumption for S2, not a general return-placement rule. Blockers remain in their relocation destinations.

1. Relocate blockers using the current observation and the selected policy; each blocker transfer includes its existing retract phase.
2. Retrieve target to WS. WS Release transfers custody to WS and records `retrieval_delivered`; it does not end S2.
3. With robot still at dock, empty and gripper at z=1, claim the captured source stack's return slot and lock WS. Grip at WS transfers custody from WS to robot at completion. No service delay or invented zero-duration lowering phase is added; Grip itself retains its physical duration.
4. RaiseLoaded to z=5; travel via the dock edge and X-then-Y grid path; LowerLoaded to the captured stack's current height+1; Release onto its top. Return Release clears destination claim, then RetractEmptyGripper to z=5 clears the WS source lock.
5. Record `task_completed` after retract. Robot remains above the source stack, raised and empty; WS, claims, locks and active operation are empty. All 27 bins are in the grid. This is the next task's exact starting state; no robot teleport or world reset.

M1 still stops at step 2. S2 counts final retract even on the last task so all completed tasks have the same boundary. Use globally unique operation/phase IDs within a trajectory; do not restart `o0` / `p0` per task because Domain rejects repeated phase completion IDs.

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

Record initial depth once as scenario metadata and **task-start depth** for each task. The latter is treatment-dependent; grouping by it is descriptive, not a matched baseline. Do not reuse M1's source/depth equality requirement for S2 pairing. A 1-task S2 retrieval prefix should match M1's normalized physical trace through WS Release, while its total cycle necessarily also includes return.

Analytical acceptance oracle (not an executed S2 result): a single B03 request from the initial scene has an 11,000 ms M1 retrieval prefix plus 10,000 ms return/retract, so its S2 cycle should be 21,000 ms for either policy. The return consists of WS Grip 1,000 + RaiseLoaded 4,000 + two XY edges 2,000 + LowerLoaded 1,000 + Release 1,000 + final Retract 1,000 ms. This also detects a missing final retract or an artificial extra WS lowering phase.

### Stops, failures and denominators

Use explicit run outcomes: completed, invalid_input, infeasible, policy_error, censored, timed_out, stalled or model_error. Publication/read/validation failures are `artifact_error` in the experiment index, even when execution finished. Persist last trustworthy logical boundary/time, outcome/reason and pending phase ID/elapsed progress as compact stop metadata; keep snapshots transient during execution/replay; never pretend partial handling completed or roll custody back for a clean display.

After the first non-completed task, stop that trajectory: no task skipping, automatic retries, reseeding or reset. Store planned, started, delivered-to-WS, fully completed, failed/interrupted and not-started task counts separately, with outcome/reason. A task interrupted in return can count as delivered but not completed. Report task failure/interruption count over started tasks and non-completed trajectory count over all planned trajectories; include explicit denominators and distinguish artifact errors from physical/model failures.

A valid cost pair requires two published, validated, fully completed trajectories with matching controls. Exclude incomplete pairs from full-horizon delta, retain them in planned-pair and failure counts, and show exclusion reasons. Prefix metrics may be inspected only with explicit observed horizon/count; they cannot be silently substituted into the primary comparison. Evidence integrity and research eligibility are separate fields; a trustworthy censored artifact is still ineligible for a complete-pair delta.

## 5. Durable results and deterministic re-simulation

Use an explicit S2 result schema such as `asrs-s2-result-v1` with versioned lifecycle, return, metric and digest definitions. Existing `asrs-run-v1` M1 ledger artifacts, validation, storage and replay remain compatible. Do not migrate M1 onto S2 storage as part of this work.

### Durable record

Persist a complete **Run Specification**: full resolved initial scenario/state and hash; ordered requests and hash (seed alone is insufficient); generator provenance; relocation and return strategy IDs/configuration; all physical/timing parameters; stop rules; simulator/policy code revision and dependency/runtime identity. Require an identifiable reproducible implementation for verified historical replay; a dirty flag alone is insufficient to identify changed code.

Persist the **result**: per-task timestamps/costs, blocker counts, compact inventory observables from §4, aggregate metrics, all outcomes/denominators, eligibility, stop metadata and normalized metrics/state/event digests. The terminal-state digest covers authoritative custody, pose, claims, locks and active phase state. The event digest covers canonical ordered logical events, decisions/proposals and physical phase boundaries from t=0; task boundary state digests can be retained as compact localization aids, without storing states. Specify canonical serialization, digest algorithm/version and field exclusions. Stream the digest and metric reduction during ordinary headless execution; retaining the complete ledger in memory or on disk is not required.

Result hashes bind specification and metrics. Atomically publish the compact immutable record; comparison index links every policy/seed slot to run ID, result digest, availability and outcome. No persisted full event ledger, per-step snapshots, animation frames or checkpoints are baseline requirements. A failed publication remains an explicit index failure.

### Replay and verification

1. Load and validate the exact saved specification/result. Resolve the pinned implementation and dependency/runtime identity. If unavailable, report **historical replay not verified**; do not silently substitute latest code or automatically execute arbitrary referenced revisions.
2. Re-run the **same backend simulator** from the saved initial state and requests, enabling a transient trace sink. It emits task boundaries, decisions, authoritative phase intervals/poses and custody needed for inspection. No policy, timing, legality or simulation logic is duplicated in the viewer.
3. Compare normalized per-task/aggregate metrics, terminal state and ordered event digests with the saved result. Ignore run IDs and wall-clock metadata; keep simulated times, task order, decisions and physical effects. A mismatch is **not verified**, with expected/actual digests and reason; never rewrite the original result or display it as a verified reproduction.
4. On a verified trace, interpolate between authoritative phase boundaries and seek/select tasks in the regenerated trace. Trace generation may run from t=0 for each replay session; within-session navigation uses that transient trace. A task-aware viewer shows captured source/depth, retrieval versus return, inventory evolution and matched cumulative/window costs.

Determinism acceptance: identical resolved specification and pinned implementation reproduce normalized metrics, state and event digests across repeated runs and reversed treatment execution. Include negative tests for changed workload/model/code identity and unavailable dependencies. Original result integrity, simulation reproduction status and study eligibility are separate concepts.

**Wall-budget interruption:** host timing is nondeterministic. Persist the observed simulated cutoff (completed logical event ordinal/time and partial phase elapsed progress) alongside the original safety-stop rule. Re-simulation of such a result is bounded by that recorded cutoff and validates only its observed prefix digests/metrics/state. It does not claim to reproduce when the host timeout would fire. If the prefix cannot be regenerated or metadata is insufficient, mark replay not verified. No checkpoint or stored full state is needed to regenerate the prefix. Determinism gates for completed/horizon-censored runs use their deterministic task/horizon stop boundary. Wall-interrupted runs remain excluded from full-study paired cost.

Trade-off: compact durable evidence reduces storage coupling but requires historical implementation availability and replay compute. Record actual re-simulation/seek cost in stages 2–3; propose optional trace caching or checkpoints only if these measurements justify them. Do not build an Event Store or checkpoint subsystem upfront.

## 6. Bounded delivery sequence and acceptance evidence

Tracking: [S2 #4](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/4). Deliveries: [shared core #15](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/15) → [headless study #16](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/16) → [research replay/UX #17](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/17). These Issues allocate work under this contract. Owner subsequently authorized implementation; the three deliveries are implemented and ready for review.

1. **Shared core + M1 regression:** extract shared phase/transfer execution, detached Policy observation and lifecycle ownership. Provide reducer/optional transient trace seams without rewriting M1 storage. Preserve existing M1 normalized artifacts/metrics, validation and viewer flows. Keep fixed geometry validation for S2.
2. **S2 headless evidence + first study:** add WS pickup, persistent tasks, exact saved specification, compact result/validator, online metrics/digests, CLI and paired evaluation. Pass 2–10-task correctness and determinism gates, including repeated B00 and B00→B03 source changes. Profile both policies and replay, freeze documented common stop settings, then execute **100 tasks × 10 seeds × 2 policies**. Deliver all 20 result slots, 10 pair denominators and a fixture-conditional analysis, with failures retained. No complete research UX claim yet.
3. **Research UX / replay:** add explicit S2 API/controls, backend re-simulation, digest verification states, task navigation and inventory/cumulative comparison in the existing viewer. Reuse M1 rendering and preserve its artifact import. Validate actual WS return and cross-task custody rendering, and report replay/seek profiling. S2 end-to-end acceptance includes this work.

| Necessary check | Required evidence |
| --- | --- |
| M1 compatibility | Existing Python tests, unchanged normalized artifacts including B00 55,000 / 67,000 ms and 54-slot evaluation, frontend build and existing browser workflows after runtime refactor. |
| Shared execution | Source and transient trace comparison show M1 and S2 use the same executor with no copied timing/legality implementation. |
| Lifecycle/conservation | 2–10-task cases: repeated target, relocated future target, WS pickup, current source/depth, no reset/teleport, exactly-one custody at all physical boundaries and 27 grid bins with cleared claims at task completion. Check the 21,000 ms analytical B03 cycle against actual phases. |
| Decisions | Deep immutable observations; no World/future list exposed; stale/illegal proposal rejected before custody mutation; exact original sorting keys. |
| Failure/censoring | Interrupt WS Grip and return motion; preserve compact stop boundary and regenerate correct custody/pose; exact horizon completion succeeds. No task after first failure. Unavailable/corrupt publication retained in denominators. |
| Determinism | Repeated/reversed successful runs match normalized metrics/state/events. Tampered spec, changed code/dependencies, missing pinned version and digest mismatch fail verification explicitly. Wall-stop replay validates the recorded observed prefix only. |
| Storage separation | Headless compact result validates and supports study analysis without persisted ledger/snapshots; replay regenerates a transient trace from the specification. M1 files still load unchanged. |
| Study/analysis | All 20 planned slots /10 planned pairs visible, exact shared requests per pair, independent worlds, phase/component reconciliation, cycle sums and delta sign. Ten seeds are ten replicates; report task distributions, seed dispersion, trends, depths, stack observables and all exclusions. |
| Research UX | Actual compact S2 result → backend re-simulation → digest status → task navigation/return/next task; unverified state visible on mismatch/unavailable version; original result unchanged; existing M1 browser flows pass. |
| Profiling | Measure wall time/memory/trace size and replay/seek latency; justify stop settings and any later cache/checkpoint proposal using measurements. No invented timing threshold. |

## 7. Incremental single-robot research roadmap

| Study | Research question / controlled factors | Entry and deliverable |
| --- | --- | --- |
| **S2 — Long-horizon relocation** | Nearest vs Emptiest; fixed initial scene, paired saved uniform workload, fixed return-to-source-at-task-start. | Short correctness gate → first 100×10 study → discussable fixture-conditional results and verified replay. |
| **S2.5 — Experimental robustness** | Fixed 3×3×4 geometry/return rule; vary occupancy, demand skew and 100/500-task horizon separately with paired workload seeds. | [Research Issue #19](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/19) records the source-grounded entry-point investigation, balanced-layout reference, finite five-cell matrix and uncertainty plan. Plan only; complete S2.5 before designing S3 combinations. |
| **S3 — Return strategy** | Vary return placement under independent return treatment IDs/configuration; hold relocation/scenario/demand controls fixed within comparisons. Define legal destinations/capacity, observations and comparable task completion boundaries before experiments. | Start from S2.5 sensitivity evidence; design alternatives and admissibility before implementing them. Report retrieval and full cycle costs so return effort is counted. No alternative strategy implementation now. |
| **S4 — Geometry and scale** | Vary grid dimensions, stack height/capacity and occupancy in explicit separate factors. Hold return/relocation and demand distributions controlled for each comparison. | Produce scenario matrix and feasible equivalent-demand protocol before generalizing geometry. Identify conditions where each strategy helps or fails. |
| **Interaction / DOE** | Relocation × return × scenario interactions after one-factor studies. | Define crossed factors, paired workload blocks and multiple seeds; separate main effects and interactions. No universal policy winner inferred from one fixture. |

For S4, changing grid size while fixing bin count changes occupancy and confounds the size effect. Define occupancy as bins / total storage slots and record realized ratios after integer rounding. In size comparisons hold the intended occupancy ratio, initial spatial/depth distribution rule, demand skew/distribution, request horizon and physical timing assumptions controlled; vary occupancy separately when it is the experimental factor. Stack height/capacity affects both storage and vertical handling and must be declared explicitly.

When bin counts differ, literal bin IDs cannot supply equivalent requests across scenarios. Predefine a common saved demand-generating draw/quantile sequence and a deterministic mapping to each scenario's eligible bins under the same distribution; persist both the common draws and resolved per-scenario lists. Within each scenario both policies receive exactly the same resolved list. Validate eligibility/feasibility before launch; never drop requests to repair one policy's failures. Report raw cost and declared normalized measures (cost/relocations per completed task, depth/accessibility distributions and occupancy); larger travel distances remain a size effect. If visits-per-bin coverage is the question, use a separate declared horizon design rather than changing task count silently. Occupancy and workload equivalence do not make all scenario effects identical; conclusions remain conditional on the controlled matrix.

Minimum future seams: carry an explicit return strategy ID/configuration in specification and isolate the fixed destination rule from relocation selection; operation executor accepts resolved endpoints. Keep scenario data at the fixture/geometry boundary so a future scenario validator/path/drive-plane change can be made coherently. Current 3×3 coordinates, capacity four, raised z=5, dock edge and fixed validation may remain for S2; do not scatter new copies in policy, analysis or viewer. S4 will need a new geometry/model version and validation of those assumptions, not a falsely generic parameter added now. No SDK, generic grid framework, SKU/order model or multiple robots is in this revision.

## 8. Implementation and review evidence

- Failure attribution: explicit rejected proposals use `StopRun(policy_error)`; unexpected Domain/custody/capacity/pose validation failures are `model_error` with their original reason. Injected boundary tests cover this distinction.
- Shared physical execution: `src/asrs/runtime.py`; immutable observations: `src/asrs/policies.py`; unchanged M1 wrapper: `src/asrs/runner.py`.
- Persistent tasks, streaming digests/metrics, compact result validation and verified replay: `src/asrs/s2.py`; measured budgets and paired study: `src/asrs/s2_study.py`.
- Thin S2 endpoints and CLI share that backend. `/s2.html` reuses the existing Three.js Viewer and phase interpolation, with task navigation, verification status, paired curves and inventory inspection.
- [Actual study results and reproducibility evidence](../evidence/S2_RESULTS.md): 20 completed trajectories, ten valid pairs; all twenty reruns and reversed-order digests match. Original 54 normalized M1 run digests match preserved evidence. Python and actual browser regression checks are recorded there.
- S2 headless execution does not retain the complete trace. It streams canonical event/state hashes and metric reduction; `trace=True` is only used for transient replay/diagnostics. JSON wire normalization preserves integral numeric values across Python and JavaScript.
- Wall-interrupted historical playback verifies the recorded logical prefix, not the time at which a host deadline triggers. A source/dependency mismatch never receives a verified trace. Current replay checks loaded source identity and recorded commit availability; automatic historical checkout/install is outside this delivery.

The implementation remains fixed to S2's approved geometry and return rule. Full ledgers/checkpoints, alternative return placement and generic geometry have not been introduced. Reviewer/owner acceptance remains separate from successful self-checks.
