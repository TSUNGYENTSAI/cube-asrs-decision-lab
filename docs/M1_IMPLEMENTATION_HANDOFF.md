# M1 Engineering Handoff

**Status (2026-11-09):** A/B/C are integrated into `main` through merged corrective PR #12 (`91d2981`), preserving the runtime tree from `acc2f9a1`. [Re-run verification and frontend evidence](../evidence/MAIN_INTEGRATION.md). Owner acceptance remains separate from Merge. Owner agreed to continue S2; the next review deliverable is the [S2 coupling inventory, refactor boundaries and experiment contract](S2_ARCHITECTURE_CONTRACT.md). The revised S2 plan specifies 100 tasks × 10 seeds, fixed return-to-source and deterministic re-simulation replay from compact durable results; S3/S4/DOE are incremental research directions. Current work updates the plan and [S2 tracking #4](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/4) with delivery Issues #15–#17 only; S2 is not implemented.

## Checkpoints

| Delivery | Issue / delivery PR | Implemented | Remaining |
| --- | --- | --- | --- |
| A | [#5](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/5) / [#8](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/8), `f6c57e0` | Domain/claims, salabim phases, exact policies, immutable evidence, C1–C6 tests and real B00 ledger | Reviewer verification and owner acceptance |
| B | [#6](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/6) / [#9](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/9), `ad37c5a` | Real Three.js picking/robot/gripper/WS, local bridge, same-run replay, C8 and single-trial C9 browser checks | Visual/UX review and owner acceptance |
| C | [#7](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/7) / [#10](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/10), `af01df4` | 54-run evaluation, valid-pair/depth summaries, Results → exact Replay, failure accounting, C7/integrated C9 checks | Reviewer verification and owner acceptance |

Integration verification passed: 43 Python tests, 7 Chromium workflows and the production frontend build. No known failing checks remain in this verified tree. This is an implementation handoff, not M1 acceptance. Tracking [#3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3) remains open.

## Start and review

From repository root: `./scripts/start-review.sh`, then open [localhost:5173](http://localhost:5173). Separate terminals: `uv run uvicorn asrs.api:app --host 127.0.0.1 --port 8000` and `npm run dev --prefix web` after locked installs. Full setup and saved-evaluation restoration: [README](../README.md).

Review: Top view → cutaway layer 1 → click B00 → Nearest Run (55 s) → inspect/seek/reset → Emptiest Run (67 s) → Compare All → open either policy run from a row → Return to comparison. Try Random Target and import the saved partial run. Setup edits never rewrite the captured run. On a remote development host, forward port 5173.

## Actual verification

- Python: `uv run pytest -q` — **43 passed**, including C1–C7, bridge equivalence, corrupted evidence, malformed input and injected failures.
- Frontend: `npm run build --prefix web` — TypeScript/Vite passed; advisory bundle size warning (~533 kB / 137 kB gzip).
- Browser: `npm test --prefix web` — **7 Chromium workflows passed**, actual WebGL rendering, all 27 ray picks, boundary/partial playback, unchanged evidence, seeded/busy flow, real 54 runs and row-to-replay.
- A: [ledger and typed success/partial/failure artifacts](../evidence/A_RESULTS.md). B: [browser/custody evidence](../evidence/B_RESULTS.md). C: [27-pair/depth result table, complete artifact bundle and failure denominator evidence](../evidence/C_RESULTS.md).

B includes a focused A storage correction: directory/tempfile failures become typed artifact errors. C includes a focused A malformed-fixture correction and a rehashed broken-phase regression check. Neither changes policy, timing or custody semantics.

## Limits for review

Browser checks use software WebGL on Chromium 141; manual UX review and other-browser/GPU qualification are pending. Three.js bundle size is an advisory, and Starlette's test client reports an upstream AnyIO deprecation warning. Synthetic durations are uncalibrated; the 27-pair mean difference (Emptiest−Nearest) is 4.963 s only for this fixed fixture. Neither throughput nor general policy superiority is claimed.

The UI has a deliberately compact scrollable right panel. Orbit and Top view help select bins that overlap in the oblique camera. Artifacts are local files; there is no database, live job control, remote deployment or automatic merge.

## Responsibility boundaries

| Contract / one delivery PR each | Owns | Consumes / excludes |
| --- | --- | --- |
| [A — Domain / DES](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/5) | Fixture, state/claims, policies, DES phases, single-trial runner, target resolution, recorder, per-run metrics, versioned artifact contract | No HTTP, renderer, Compare All aggregator or comparison UI |
| [B — 3D / Replay](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/6) | Thin trial/artifact HTTP bridge, single-workspace 3D, target controls, single-trial results, artifact validation and playback | Calls A runner/target resolution; reads A metrics/intervals; no second policy, timing model or evaluator |
| [C — Experiment / UX Integration](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/7) | 27-target evaluator, pair index/aggregates, comparison endpoint/UI, result-to-run linkage, full M1 demo | Calls A runner for every slot and B viewer for every replay; no duplicate simulation or per-run metric formulas |

A versions its serialization and supplies real artifacts sufficient for B's renderer and C's metrics. At minimum this includes manifest/config/identity, ordered boundary snapshots, decisions/candidates, planned/actual phase intervals and pose endpoints, typed outcomes, validity, per-run metrics and event references (§7). B must not infer missing paths, durations, custody or completion from policy names. If evidence is insufficient, fix A's recorder/contract with a focused correction before accepting B; do not add a frontend simulator.

Exact HTTP paths and source-file layout are implementation choices. Keep one runner, one artifact format and one set of per-run metric definitions. C's only calculations beyond A are pair validation and aggregation of those recorded results.

## C1–C9 coverage and independent evidence

| Criterion | Primary delivery | Evidence required before that PR is accepted |
| --- | --- | --- |
| C1 Top target | A | Real top-bin trace: zero blockers, identical normalized operations/time under both policies, WS Release terminal |
| C2 Buried three | A | B00 blocker order and exact destinations; 55s/67s analytical oracle reconciled to event ledger |
| C3 Capacity boundary | A | F=3 success and F=2 infeasible counterexamples; no source/WS buffer |
| C4 Revalidation/tie-break | A | Candidate keys, capacity changes, numeric rank, proposal validation; stale/illegal rejection |
| C5 Custody/terminal | A | Grip/Release boundaries, 26 grid +1 WS success, mid-phase censoring and preserved cargo |
| C6 Claims/invalid action | A | Last-slot competing claims, non-top Grip, full Release and duplicate completion rejected without extra mutation |
| C7 Pair isolation | C | 54 attempted slots /27 pairs; fresh initial hash, order independence, depth 9/8/6/4 and 32 blocker moves per policy when all succeed; failures retained |
| C8 Evidence/3D | B, consuming A artifacts | Headless/UI normalized evidence match; actual 3D seek/step at Grip/Release and mid-raise; corrupt/partial artifacts handled honestly |
| C9 Single-trial interaction | B | All 27 bins selectable through 3D cutaway; seeded Random Target; real run/results/replay/reset with original artifact unchanged |
| C9 Comparison integration | C | Compare All → either policy's exact run → B replay; changing setup cannot rewrite selected run; full workflow demo |

A publishes replay inputs but cannot claim rendered C8 passed. B proves its single-trial C9 portion and explicitly leaves Compare All to C. C references A/B evidence at their commits and runs the final integrated flow; it need not reimplement their tests. Each PR closes only its own child Issue. Keep #3 open until all deliveries are merged with owner authorization and all C1–C9 evidence is accepted; do not use `Closes #3` in A/B.
