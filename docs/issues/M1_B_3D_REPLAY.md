# [M1-B] Real 3D single-trial workflow and same-run replay

**Created: [Issue #6](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/6). Owner authorized stacked implementation.** Parent: [M1 Tracking Issue #3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3). One delivery PR. Depends on tested A checkpoint and completed M1 alignment/UI-UX Review of [PR #2](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2). The [Review of `b6d3bdb`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2#pullrequestreview-5813143623) already meets that UX scope gate with no blocking design changes. Owner decides design merges separately. Record the reviewed UX revision used in the implementation PR; A does not depend on UX merge.

## Outcome and authority

A user selects any initial bin, executes one real retrieval through A and inspects that exact artifact in a rotatable 3D workspace. Follow [architecture §§7–9](../TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md), A's versioned contract and the reviewed M1 UX. The existing SVG concept guides layout only; it is not a runtime source or acceptance substitute.

## Scope

- TypeScript + Three.js + Vite scene: fixed stacks/bins, one robot, gripper/cargo and edge WS; orbit/zoom/pan, layer cutaway and ray picking for all B00–B26, including buried targets. Cutaway changes visibility, not domain state.
- One workspace with manual/seeded Random Target (A's resolution/provenance), exact two-policy selection, Run Trial, recorded per-run metrics/outcome and an inspector. Preserve captured run identity when setup changes.
- Thin localhost FastAPI bridge: validate fixture/target/policy, invoke A's runner, read its immutable artifact by run ID. Headless and HTTP share A. One execution request at a time with busy response/UI disable; no jobs, live streaming or queue.
- Playback from A's boundary snapshots/intervals: play/pause, step by sequence, seek, speed, reset; show simulation t/seq, candidates, validation, phase and custody. Interpolate recorded poses only; do not recompute route, legality, timing, policy or per-run metrics.
- Reject unsupported schema, broken sequence/hash and inconsistent phase evidence. Stop partial runs at recorded stop/last trustworthy state; no fabricated completion or mock fallback.
- Expose a simple viewer entry for opening a selected immutable run ID/artifact so C can link comparison rows to the same viewer.

## Acceptance and independent evidence

- [ ] C8: headless and HTTP runs with identical input have equal normalized evidence (distinct run IDs allowed). Play/seek/reset never invoke runner/policy or change artifact digest/metrics.
- [ ] C8: actual 3D at pre/post Grip, mid-RaiseLoaded, pre/post blocker Release, dock arrival and terminal WS Release matches A snapshots/intervals. Each bin is drawn once; moving cargo remains inspectable with cutaway. No automatic terminal retract.
- [ ] C8: corrupted seq/hash/unsupported schema fails clearly; real terminal-partial evidence retains true custody and stops at the recorded bound.
- [ ] C9 single-trial portion: all 27 initial bins can be selected with 3D cutaway; camera drag does not select accidentally; at least one target from each depth is exercised. Entering replay keeps the selected buried target discoverable even when cutaway changes. Seeded Random Target preserves resolved ID and provenance.
- [ ] C9 single-trial portion: choose B00 and each policy, Run, read genuine metrics/outcome, inspect decisions, replay/reset, edit setup and verify the earlier artifact remains selected/unchanged. Run after replay always creates a fresh A world.
- [ ] The UI distinguishes pending/error/partial/completed data; there are no invented measurements, throughput KPIs or mock event fallback. Busy/error behavior is visible.

PR evidence: actual localhost setup/reproduction commands, pinned frontend/backend versions and source commit, A artifact IDs/hashes, headless/HTTP equivalence and focused projection/integration results, real 3D screenshots or short GIFs with corresponding t/seq and plain-text custody checks. Include corrupt and partial behavior, not only a successful animation.

## Boundaries and completion

A owns all domain/policy/runner/metrics/evidence production. Request a focused A contract correction if renderer data is missing; never derive a second simulation in the browser. C owns evaluation, Compare All controls/results and result-row integration. Do not present a fake working Compare All in B. B claims C8 and its single-trial portion of C9; full C9 remains pending C.

No layout editor, occupancy/robot controls, extra policies, service/return, multi-robot, cloud or UI redesign. Close B's created Issue after accepted merge and link evidence from #3; M1 remains open.
