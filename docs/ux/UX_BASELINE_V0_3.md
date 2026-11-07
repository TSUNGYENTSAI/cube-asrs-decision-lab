# ASRS Research Lab — UX Baseline v0.3

**Date:** 2026-11-07  
**Status:** Owner-endorsed **visual / workflow direction for design review**. UX details and architecture integration are **proposed**, not an implementation approval.  
**Artifact:** [Open the self-contained HTML + SVG prototype](../../prototypes/asrs-research-lab-v0.3.html) (download and open locally for interaction).  
**Architecture review:** [Draft PR #1 — Top-access architecture proposal](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1) remains separate and unmerged.

## Product intent

Build a **research lab for comparing operating decisions in an abstract top-access ASRS**, not a live warehouse operations dashboard.

Primary research journey:

**Select a preset scenario → choose one candidate policy → run a comparison → select an example run → inspect its recorded events in the same spatial scene.**

The initial UI deliberately exposes few decisions. It should not require users to configure simulation internals to begin a study.

## Single-workspace interaction

| Area | v0.3 interaction | Why it exists |
| --- | --- | --- |
| **Left — Setup** | Warehouse preset; occupancy (60 / 75 / 90%); candidate relocation policy; compare action | Three decisions, no advanced configuration |
| **Center — Scene** | Original SVG-based 2.5D representation of top-access storage grid, robots and ports; select stack or robot | Spatial interpretation, not control of live equipment |
| **Right — Results** | Baseline vs candidate summary after mock comparison; throughput, extra relocations, completion; select an illustrative run | Quickly identify meaningful differences |
| **In-place Replay** | Selected run, event timeline, play/pause/step and context inspector within the same workspace | Explain a run without navigating to another product area |

**States:** setup → comparison → selected-run replay. No separate Design / Analyze / Inspect pages are necessary for this first UX.

Editing a scenario or policy after comparison **does not rewrite past displayed results**. The prototype displays a stale-results notice until a new comparison is generated. A production design must make immutable run/config references explicit rather than relying on browser-local state.

## Deliberate simplifications

- Warehouse layout, robot count, order-generation assumptions, time model, seed/workload controls and experiment repetitions are hidden behind presets.
- Advanced experiment matrix, sensitivity analysis, multiple decision families, customizable policy bundles, large tables, live KPIs and elaborate analytics are deferred.
- The 2.5D scene is a **concept visualization**. It does not claim physically validated robot routes, safe multi-robot traffic or commercial AutoStore fidelity.
- Desktop-only. No mobile or account/infrastructure workflow.
- **No persistent storage or actual DES integration.**

## Evidence boundary — do not misrepresent the demo

The HTML is a **standalone UX mock**: its scenarios, metrics, paired-input wording, run entries, decisions and replay events are authored illustrative values. Clicking “compare” does **not** run a simulation, and replay does **not** read a real event trace. No throughput, policy superiority, validity or statistical result can be inferred from those numbers.

Before real experiments are labeled as such, the product must support:
- An immutable scenario/model/policy/workload identity for every run; actual exogenous-input pairing rather than matching seed labels alone.
- Results with defined metric units/denominators and **completed / failed / infeasible / censored / invalid** outcome handling. A completed-only summary must not hide unsuccessful samples.
- Replay using **recorded state/evidence**, ordered by simulation-time and event sequence, not rerunning policy logic.
- Policy proposals checked against domain legality by the simulation state owner.
- Clear distinction among **DES simulation time**, UI playback position and wall-clock runtime.

These are **cross-team semantic requirements for review**, not approved endpoint names, schemas or implementation work.

## Handoff to architecture review (not API design)

| UX need | Information the architecture must eventually supply | Decision boundary |
| --- | --- | --- |
| Scenario preset / occupancy | Identified scenario definition, configuration version, storage topology, derived scene projection | Which controls are actually changeable in the first real slice? |
| Compare baseline / candidate | Frozen scenario, policy identity/configuration, realized workload identity, run origin and outcome | Is comparison available in P1, or a later slice after correct single-run replay? |
| Results | Metrics with units, definitions, observation horizon and valid denominators; per-run statuses | Which one or two metrics are first available honestly? |
| Select run | Stable run ID and reference to immutable run artifacts | How are mock items replaced by real runs? |
| Scene and timeline | Scene projection; recorded operation/event/decision records with t, seq and entity identities | What is the minimal replay granularity and viewer fidelity? |

**Do not assume the visual prototype dictates backend ownership or technology.** The first technical slice may support one preset, one robot and one deterministic policy before comparison. In that case, the UI should progressively reveal only available actions; it must not quietly use synthetic metrics as a fallback for missing real capabilities.

After the Architecture Draft PR review, reconcile this UX with the approved **R1 / P1** boundaries and capture any UI changes in this UX PR before asking for merge.

## Review checklist

- [ ] Owner confirms the single-workspace navigation and three-input setup.
- [ ] Owner confirms which first real slice must be user-visible before adding experiments.
- [ ] Codex maps scenario / run / metrics / recorded replay semantics to approved architecture without copying the mock's fake data contracts.
- [ ] UX review addresses failure, censored and invalid run representation before live comparisons.
- [ ] Owner explicitly approves scope, provenance and merge; **this Draft PR must not be treated as implementation authorization**.

## Reproduction / current validation

1. Download `prototypes/asrs-research-lab-v0.3.html` and open it in a desktop browser (no server, dependencies or network calls).
2. Change Warehouse, Occupancy or Candidate Policy; press the compare button.
3. View the illustrative comparison, select a run and open Replay.
4. Step or play the sample event timeline, and select a stack/robot.
5. Change a setting after comparison and verify that previous results indicate their stale configuration.

The artifact contains inline HTML/CSS/JS/SVG with **no external runtime dependencies**. The JavaScript was syntax-checked locally. Browser interaction was previously exercised as a mock; this is not an automated product test suite.

## Clean-room note

This PR includes only original generic UX copy, synthetic example values and a new text-based SVG concept. It does not attach former-employer source, internal audit material, private benchmarks, customer configurations, proprietary design diagrams or historical data. Visual direction is a high-level aesthetic choice; no third-party Dribbble assets are embedded.
