# M1 Engineering Handoff

**Status:** Phase 0 review package. A/B/C are drafts, not created GitHub Issues. M1 scope/defaults have owner Go; design merge and runtime acceptance remain separate gates.

**Technical authority:** [M1 architecture](TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md), especially §§2–9. These drafts allocate the approved requirements; they do not introduce another model. [Tracking Issue #3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3) tracks the complete milestone.

## Review and execution gates

| Step | Executor / reviewer / decision | Required result |
| --- | --- | --- |
| Phase 0 | Codex prepares; ChatGPT reviews | Current docs and all three drafts reviewed together; corrections stay in PR #1 |
| Design baseline | Owner decides Merge; Codex executes authorized merge | PR #1 specification on `main`; then create A/B/C Issues and fill #3 links; no extra per-Issue owner approval within approved scope |
| A | Codex implements; ChatGPT reviews evidence; owner decides Merge | Domain/DES PR based on approved `main`, with real headless artifacts |
| UX before B | Codex revises as needed; ChatGPT reviews UI/UX; owner decides Merge | PR #2 M1 alignment and scope Review are complete at `b6d3bdb`; B preserves that baseline; design merge is separately authorized |
| B | Codex implements on merged A; ChatGPT reviews; owner decides Merge | Real single-trial 3D/replay PR |
| C | Codex implements on merged A/B; ChatGPT reviews; owner decides Merge | Paired evaluation and integrated workflow PR; C1–C9 evidence reconciled |

PR #2 already has an M1 alignment revision at `b6d3bdb` (fixed 27-bin scene, exact policies, retrieval metrics and pending-artifact replay). [UX scope Review](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2#pullrequestreview-5813143623) is complete with no blocking design changes; it remains Draft pending owner Merge decision. No additional redesign is required. This does not block A. Its SVG prototype is **Concept / Not Implemented**, not C8/C9 evidence.

## Drafts and responsibility boundaries

| Draft / one delivery PR each | Owns | Consumes / excludes |
| --- | --- | --- |
| [A — Domain / DES](issues/M1_A_DOMAIN_DES.md) | Fixture, state/claims, policies, DES phases, single-trial runner, target resolution, recorder, per-run metrics, versioned artifact contract | No HTTP, renderer, Compare All aggregator or comparison UI |
| [B — 3D / Replay](issues/M1_B_3D_REPLAY.md) | Thin trial/artifact HTTP bridge, single-workspace 3D, target controls, single-trial results, artifact validation and playback | Calls A runner/target resolution; reads A metrics/intervals; no second policy, timing model or evaluator |
| [C — Experiment / UX Integration](issues/M1_C_EXPERIMENT_UX.md) | 27-target evaluator, pair index/aggregates, comparison endpoint/UI, result-to-run linkage, full M1 demo | Calls A runner for every slot and B viewer for every replay; no duplicate simulation or per-run metric formulas |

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

## Review checklist for the three drafts together

- Responsibilities and A → B → C dependencies are clear; only C aggregates experiments.
- A's evidence is enough to drive B without frontend simulation logic.
- C uses A's runner and per-run summaries; all 54 slots and invalid/failed outcomes remain visible.
- C1–C9 each have an accountable delivery and evidence; A/B alone do not complete M1.
- No service/return, surface staging, multi-robot, throughput KPI, layout editor, occupancy sweep or generic framework has entered M1.

All acceptance items remain unexecuted. Phase 0 document checks do not prove simulator, browser or experimental behavior.
