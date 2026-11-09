# [M1-C] Paired evaluation and complete M1 UX integration

**Created: [Issue #7](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/7). Owner authorized stacked implementation.** Parent: [M1 Tracking Issue #3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3). One delivery PR. Depends on tested A and B checkpoints. Build on their shared runner, artifacts, metrics, bridge and 3D viewer; link created child Issues after the handoff gate.

## Outcome and authority

Compare Nearest and Emptiest on every target in the approved fixture, retain every attempted outcome and inspect either policy's exact recorded run from the result row. Follow [architecture §6 and §§8–9](../TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) and [handoff coverage](../M1_IMPLEMENTATION_HANDOFF.md). This completes the comparison portion of M1 without introducing another simulator.

## Scope

- Enumerate B00–B26 in numeric order; for each target invoke **A's single-trial runner** once per policy, from fresh identical world/clock/recorder: 54 attempted slots, 27 target pairs. Keep policy observations limited to the current target.
- Store experiment target list, pair identity, run IDs/artifact references, typed outcome/validity and summary. Failed/censored/invalid artifacts remain accounted for; later slots still execute from fresh state. An artifact read/write failure must remain visible as a typed slot outcome even if no replayable artifact exists.
- Validate common initial hash, target/occurrence, motion config, robot/WS start and stop conditions before pairing. Policy is the only treatment. Aggregate A's recorded per-run metrics; do not recalculate phase durations or use another execution path.
- Report per-target and original-depth summaries with valid-pair denominators and excluded outcomes. Time differences `Emptiest−Nearest` include only two valid successes; never substitute 0/horizon for failed completion time. No invented confidence intervals or throughput/inverse-time KPIs.
- Add the thin comparison endpoint to B's bridge and Compare All controls/results in its existing workspace. Every successful or replayable partial run opens B's viewer by its exact immutable run ID; unavailable artifacts show a clear reason. Setup changes never mutate old results.

## Acceptance and independent evidence

- [ ] C7: all 54 slots/27 pairs exist and share the approved initial state for each invocation. Original-depth counts are 9/8/6/4 per policy; all-success blocker totals are 32 per policy, not a claimed policy advantage.
- [ ] C7: reverse execution order/repeat runs and compare normalized per-target evidence and aggregates. Run IDs may differ; no world/clock/recorder state leaks between trials.
- [ ] Inject one typed run failure and one invalid/unavailable artifact; keep all slots, continue subsequent fresh runs, exclude affected time pairs with explicit denominator/reason and preserve available partial evidence. Do not alter the product fixture to manufacture UI results.
- [ ] Pair validation rejects mismatched initial state/model/target/stops. Aggregates reconcile to A's per-run summaries and metric references; no second timing formula.
- [ ] C9 comparison portion: Compare All → target/depth results → either policy's exact run → decisions and 3D replay → return to results. Test a replayable partial run and unavailable-artifact row as well as success.
- [ ] Full C9 demo: manually select buried B00, seeded Random Target, real single-policy run, reset replay, Compare All and row-to-replay. Captured identities, simulation t/seq, outcomes and metrics remain consistent.
- [ ] Final evidence index links A's C1–C6/B00 ledger, B's C8/single-trial C9, and C's C7/integrated C9 to actual commits/artifacts. Report remaining failures honestly; design approval is not acceptance.

PR evidence: actual batch/localhost commands, source/dependency/fixture/model identity, complete 54-slot result artifact and readable 27-pair/depth summaries, order-independence and failure-denominator checks, real integrated 3D screenshots/GIF plus trace/run references. No favorable policy ranking is required; correctness and fair comparison are the acceptance target.

## Boundaries and completion

No new runner, domain, policy, per-run metric definition, renderer, statistical platform, required sample-k mode, layout/occupancy sweep, service/return/continuous workloads or throughput claims. Use A/B interfaces; fix contract defects at their owning boundary.

Close C's created Issue after its accepted merge. Mark Tracking Issue #3 complete only once all three deliveries are merged with owner authorization and all C1–C9 evidence is accepted. Do not declare completion from a 54-row mock or aggregate table alone.
