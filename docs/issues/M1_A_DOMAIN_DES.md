# [M1-A] Domain / DES runner and replay-ready run evidence

**Created: [Issue #5](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/5). Owner authorized stacked implementation.** Parent: [M1 Tracking Issue #3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3). One delivery PR. Depends on reviewed, owner-authorized PR #1 merge; branch from `main` containing that design. Create A/B/C Issues together after the handoff gate.

## Outcome and authority

Produce a real deterministic single-target-to-WS run whose committed state, action intervals, decisions and metrics are sufficient for B's 3D replay and C's evaluation. [Architecture §§2–7 and §9](../TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) define the model; [handoff](../M1_IMPLEMENTATION_HANDOFF.md) assigns responsibility. This headless delivery is part of M1, not M1 completion.

## Scope

- Exact `m1-grid27-v1` fixture: 3×3×4, 27 stable bins, R0=(1,0), W0=(1,-1), exclusive dock edge; fresh world/clock/recorder for every invocation.
- Python domain as sole state writer: ordered stacks, exactly-one bin custody, capacity/incoming claims, top-only transfer, robot/WS exclusivity, world revision and proposal validation.
- One salabim explicit-yield driver for `m1-motion-v1`: X-then-Y edge travel, vertical phases, Grip completion custody transfer, blocker retract and WS Release terminal without terminal retract. Preserve declared simultaneous-event/horizon order and typed failures.
- `nearest_stack_v1` and `emptiest_stack_v1` exact candidate keys, source exclusion, capacity revalidation per blocker and no fallback. Policy receives only current trial observation, not the future target list.
- Single-trial callable runner plus minimal CLI reproduction. Resolve manual/seeded Random Target consistently, retaining seed, generator/version, draw index and resolved target; no required seeded sample-k feature.
- Recorder and per-run metric projection from committed evidence. Produce versioned completed/terminal artifacts, including partial truth, validity and last trustworthy sequence. One run ID per invocation; immutable published artifacts.

## Contract delivered to B and C

Version and document architecture §7 serialization in this PR, including a real successful and terminal-partial artifact. Supply manifest with full initial config/hash, target/source/original depth, policy/model/schema versions, stops/units and reproducibility metadata; ordered records with revisions/causes and boundary snapshots; decision candidates and validation; planned/actual intervals with robot/gripper/bin pose endpoints, attachment and snapshot references; typed outcome and per-run metrics with event references.

B needs enough evidence to render motion and custody without computing policy, route or duration. C needs this same runner, initial-state identity, target identity, artifact validity and metric definitions to build pairs. Expose the callable runner and artifact-reading interface without requiring HTTP. Implementing the trial/artifact bridge belongs to B; experiment aggregation belongs to C.

## Acceptance and independent evidence

- [ ] C1/C2: actual top-bin and B00 runs; B03→B02→B01; Nearest destinations `[S4,S6,S6]`, Emptiest `[S8,S6,S7]`; success only at WS Release completion.
- [ ] B00 totals reconcile to analytical **55s / 67s**, decomposed into empty/loaded XY, vertical and Grip/Release. These are expectations until observed; do not alter costs to fit them.
- [ ] C3/C4: architecture F=3 and F=2 synthetic fixtures, exact ties, changed free capacity, stale/noncandidate proposals and no legal destination; retain reasons and typed outcome.
- [ ] C5/C6: exactly-one custody at Grip/Release; success=26 grid+1 WS, empty robot, no claims; mid-phase stop preserves active cargo; competing last-slot claims tested independently of robot-busy rejection; non-top/full/repeated completion cannot mutate twice.
- [ ] Horizon boundary ordering, invalid input and interrupted execution are covered with focused tests. Partial artifact cannot masquerade as successful complete evidence.
- [ ] Same input in a new invocation starts from identical initial state and produces normalized deterministic evidence, with distinct run identity. Random target provenance resolves reproducibly.
- [ ] Real artifacts include all B/C contract fields and demonstrate state/interval continuity. No UI/rendering acceptance is claimed here.

PR evidence: actual CLI commands, pinned dependencies/source commit/fixture and hashes, focused automated results, complete B00 ledger plus readable success and failure/partial artifacts. Document commands after implementation; no invented invocation or test result in this draft.

## Boundaries and completion

No frontend, HTTP server, experiment aggregator, service/return/restore, surface staging, multiple robots, continuous throughput, database or framework abstraction. Choose simple file/module organization during implementation. Close A's created Issue after its PR is accepted and merged; update #3 with evidence and keep M1 open. B builds on tested A checkpoint.
