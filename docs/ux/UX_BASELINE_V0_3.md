# ASRS Research Lab — UX v0.3 / M1 Alignment

**Date:** 2026-11-07

**Status:** Owner-endorsed visual/workspace direction; M1 content revised for review. **Concept / Not Implemented.** This is not simulator, frontend-integration or merge authorization.

**Artifact:** [Standalone HTML + SVG prototype](../../prototypes/asrs-research-lab-v0.3.html). Download and open locally; no server, installation or network dependency is required.

**Architecture baseline:** [PR #1 M1 proposal at `4f41f52`](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/blob/4f41f52b55bbb433d1c9d30768676e9f7b3a7cbf/docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md). [PR #2 joint UX review](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2#pullrequestreview-5812981075) requests this bounded alignment on the existing UX branch. Neither PR is merged by this revision.

## Scope of this revision

Retain the desktop light UI, one workspace, compact left setup, central spatial view, right results/decision context and in-place replay. Update M1 research content rather than redesigning the product.

**Journey:** select any bin / Random Target → Nearest or Emptiest → Run Trial → result → replay in the same scene. A secondary **Compare All 27 Targets** opens paired results; selecting either policy's run leads to that run's inspection context.

M1 is one complete milestone: domain correctness, genuine interactive 3D, independent trials and basic controlled policy comparison. The old R1/P1 sequence and generic preset/workload platform assumptions no longer define this UX.

## Fixed scene and controls

Use architecture fixture **`m1-grid27-v1`**, not a configurable warehouse:

- 3×3 stacks, maximum height 4; 27 bins / 36 capacity = 75% occupancy; 9 free stack positions.
- Stack heights row-major: `[4,4,4;4,3,3;2,2,1]`.
- S0–S8 follow row-major coordinates. B00–B26 are assigned bottom-to-top within each stack, exactly as in PR #1.
- One original single-cell robot R0 starts at (1,0). One WS W0 is at (1,-1), connected through the (1,0) edge access.
- All bins start in stacks. Each independent trial uses the same full initial scene; selecting a target does not remove it or mutate the fixture.

| Area | M1-aligned interaction | Current prototype boundary |
| --- | --- | --- |
| Left — fixed summary | Display scene identity, capacity, occupancy, robot and WS counts | No Warehouse / Occupancy selectors |
| Left — target | Select B00–B26, including buried bins, or seeded Random Target; show stack and original depth | SVG click / layer cutaway and a keyboard-accessible select demonstrate selection; no simulated picking |
| Left — policy | `nearest_stack_v1` / `emptiest_stack_v1` | Labels and semantics only; no policy execution |
| Left — actions | Primary Run Trial; secondary Compare All 27 Targets | Create browser-local **request previews**, not runs or artifacts |
| Center | Initial fixture / selected run, layer cutaway, one robot and WS | Original SVG concept only; **not** an implemented 3D renderer |
| Right | Retrieval metrics, typed outcome, per-target pairs and original-depth grouping | Pending values; no manufactured performance or policy ranking |
| In-place replay | Selected run's immutable artifact, simulation time, decisions/custody and playback controls | Layout preview shows “awaiting artifact”; playback is disabled and the scene remains explicitly initial-state-only |

**Policy meaning:** Nearest minimizes Manhattan distance from the target's source stack, ties by numeric Stack ID. Emptiest maximizes current free capacity, then minimizes that same distance, then uses numeric Stack ID. Both exclude the source stack and illegal/full destinations, and re-evaluate after each placement. The UI does not implement those rules or serve as their validator.

Random Target is deliberately a small UI affordance: a fixed seed `20261107`, recorded draw index and resolved bin ID. The mock uses `ui-lcg32-v1` solely for reproducible selection (first three draws B12, B26, B10). **This is not a required simulator RNG algorithm.** M1 must save the actual resolved target/provenance and use the same target under both policies, regardless of the chosen implementation RNG.

## Results and comparison semantics

A trial ends only at **WS Release completion**, when custody transfers from robot to WS. Arrival at the dock is insufficient. No WS service, SKU/order quantity, target return, restore, surface staging or continuous order stream belongs in M1.

The right panel reserves these results:

| Result | Meaning |
| --- | --- |
| Single Retrieval Completion Time | Simulated trial start to completed WS Release; excludes user think time, HTTP, rendering, reset and wall compute time |
| Robot XY distance | Empty + loaded travel, including initial travel, blocker return trips and WS edge |
| Handling time | Vertical motion plus grip/release; real results must expose those component times separately |
| Blocker transfers | Completed blocker placements; expected to equal target original depth on a successful trial, **not** an expected optimization improvement |
| Typed outcome | Completed, infeasible, policy_error, model_error, stalled, censored, timed_out or artifact_error; retain partial/failing runs |

The mock's `not_executed` / “Awaiting execution” is a **UI state**, not a domain outcome or failure. Dashes are unavailable measurements, never zero. The old throughput / completion-% numbers, automatically improved candidate values and fabricated outlier runs have been removed. Even architecture's B00 55s/67s hand calculations are not displayed as measured results.

**Compare All** means 27 targets × 2 policies = **54 independent runs / 27 target pairs**, each reconstructed from the same initial scene, target, robot start, WS, timing model and stop conditions. It does not simulate 54 successive deliveries in one world. The UI identifies both policies for each target rather than using generic baseline/candidate labels.

Depth groups use initial blocker count: d0=9, d1=8, d2=6, d3=4 targets. In the real UI, summarize completion time/distance/handling by these groups and show matched-valid denominators alongside failure/partial counts. Only pairs with two successful, valid artifacts contribute time differences; exclusions remain visible. No invented confidence intervals or continuous workstation throughput.

The concept creates 54 **planned request slots** and displays `0 / 54 executed`, `0 / 27 paired-valid`, with all measurements pending. Those counters describe the mock's absence of execution, not an experiment result. The per-target table is scrollable; clicking either policy's pending slot demonstrates its individual inspection context.

## Same-run 3D and replay handoff

**Actual M1 requires Three.js + TypeScript 3D:** rotatable/zoomable scene, selectable buried bins through cutaway, robot movement on the top XY plane, gripper/cargo vertical phases, and delivery at the edge WS. The current SVG is concept art and interaction scaffolding; it cannot satisfy that acceptance criterion. No Three.js, backend or simulator is added in this UX-only revision.

The layer control only hides higher layers; it does not relocate blockers or change custody. SVG bins are individually labeled and keyboard-selectable. Decorative robot/WS lines do not intercept bin picking. Camera orbit and real 3D cutaway remain M1 implementation work, not hidden capabilities of this mock.

For production integration:

1. A result row identifies **its own immutable run ID and artifact**. Changing setup creates a new request; it never rewrites a prior run.
2. Scene state, simulation timestamp/sequence, decision inspector, bin custody and action intervals all come from that artifact. Do not rerun policies during replay.
3. Grip completion transfers stack→robot custody; Release transfers robot→stack/WS. A bin must not appear twice or teleport because the view independently guesses state.
4. Playback speed changes viewing pace, not simulation time or metrics. Reset Replay reopens the same artifact at its beginning; Run creates a new run from the fixed initial scene.
5. Failure/partial artifacts stop at their last trustworthy state. Unsupported/corrupt artifacts show an explicit error; never substitute authored mock events or metrics.

In this prototype, immutable browser-local request contexts have IDs prefixed `preview-request-`, **not fabricated run IDs**. After editing target/policy, a notice distinguishes the retained request from current setup. Opening replay keeps that request's target/policy, shows no simulation time/events, and disables play/step/reset/speed until real evidence exists. The old fixed mock event sequence was removed entirely; it is not an integration fallback.

## Contract readiness versus UI review

| Fixed by M1 architecture | Still flexible in UX review |
| --- | --- |
| Exact fixture identity, 27 targets, policy IDs, fresh-world reset, terminal WS receipt | Layout spacing, color, typography, camera presets and cutaway styling |
| Metric definitions, outcome types and matched-valid denominators | Chart/table presentation of actual measurements; no new analytics requirements |
| Run/decision/phase identity, boundary states, action intervals and custody timing | Inspector emphasis and timeline visual treatment |
| Real selectable 3D and comparison both required inside M1 | Exact endpoint names and asset organization; mock request objects are not API schemas |

The accepted one-workspace design does not require separate Design / Analyze / Inspect pages, occupancy sweeps, scenario editors, multiple robots, a live dashboard or additional research. These are not prerequisites for the M1 implementation decision.

## Review response / traceability

| Joint review item | Revision |
| --- | --- |
| Scene mismatch | Replaced 10×8/14×10 multi-robot concepts with exact 3×3×4, 27-bin, R0/W0 scene; SVG/3D distinction is explicit |
| Setup mismatch | Removed warehouse/occupancy choices and unsupported policies; added Target, seeded Random, exact two policies, primary Trial and secondary Compare All |
| Metrics mismatch | Removed fabricated throughput/improvement values; added pending retrieval/XY/handling/blocker/outcome fields and failure semantics |
| Comparison mismatch | 27 explicit target pairs, 54 planned request slots, original-depth grouping, valid-pair denominator, fresh initial scene per run |
| Replay mismatch | Removed fixed fake events; immutable request context retained; pending artifact state and disabled playback; actual same-run 3D contract documented |

## Reproduction and validation

1. Download/open `prototypes/asrs-research-lab-v0.3.html` in a desktop browser. The page stays labeled **Concept / Not Implemented**.
2. Use Show layers to expose lower bins and click B00, or select any bin in the target list. All 27 IDs are available; selecting a lower bin from the list reveals its layer.
3. Choose either policy and press Run Trial. Confirm the right panel has a captured request and **no measured results**.
4. Change target/policy; confirm the earlier request retains its identity and a differing-setup notice appears.
5. Preview in-place replay; confirm the captured target/policy remain, the scene is initial-fixture-only, and playback is disabled.
6. Compare All 27 Targets; inspect the 27 rows, depth groups, 54 pending requests and zero executed/valid-pair counts. Click either policy's slot; return to pairs.
7. Reload, then press Random Target three times. Confirm B12, B26, B10 and the displayed seed/draw count. This checks the UI selection preview only.

Validation for this revision: inline JavaScript syntax check; Chromium at desktop viewport; all **27** layer-cutaway bin labels checked for pointer reachability and selection; captured-request immutability across setup changes; **27 pairs / 54 request slots**; pair→inspection→return; pending replay controls; reproducible random target sequence; no external runtime dependencies or browser JavaScript errors in the exercised flows. A decorative dock line originally intercepted B07 and was corrected during this check.

These are prototype interaction checks, **not** simulator tests, real 3D acceptance, policy execution, DES timing, experiment results or usability-study evidence. Screenshots inspected locally depict this concept only. No dependency installation, backend wiring, simulation execution, Implementation Issue, new PR, deployment or merge was performed.

## Clean-room

Only this repository's original prototype, PR #1's synthetic fixture/contracts and the explicit PR #2 review were used. No third-party assets, commercial CAD/performance constants, former-employer materials, historical audits, customer configurations or unapproved reports were imported. All visual assets remain inline original text-based SVG.
