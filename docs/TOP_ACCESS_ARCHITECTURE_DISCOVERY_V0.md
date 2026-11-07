# Top-access ASRS Research Workbench — Architecture Discovery Brief v0

**Date:** 2026-11-07  
**Status:** Proposed design input for owner review; **not** approved implementation architecture.  
**Audience:** Codex (architecture proposal), ChatGPT (architecture/UX review), project owner (decisions).  
**Repository:** `TSUNGYENTSAI/cube-asrs-decision-lab` (personal, clean-room research).  

> **IP and provenance:** This is a new, generic research problem specification written for this independent project. Use public research and original synthetic examples only. Do **not** import, quote, summarize, translate, or reimplement any former-employer documents, code, algorithms, diagrams, scenarios, traces, metrics, or confidential designs, even in this private repository. An internal historical audit and any sanitized-but-not-approved reports are **not** implementation sources and must not be uploaded here. If a fact cannot be independently justified, mark it as an assumption or open decision.

## 0. How this brief relates to existing instructions

Read `AGENTS.md` and `docs/CODEX_DESIGN_BRIEF.md` first. Those documents remain relevant for **clean-room restrictions, owner Go, proposal-only work, GitHub review flow, minimal vertical slices and visual quality**.

This document **proposes a change in research emphasis and implementation ordering** relative to the previous visual/robot-movement-first brief. It is not an approved supersession until the owner explicitly accepts it.

- Previous starting emphasis: visible 1/N robot movement, then containers/top-access, then experiments.
- Proposed research emphasis: reliable top-access **bin retrieval, blocker relocation and dynamic return placement**, supported by executable evidence and a research workbench.
- Architecture exploration and interactive UX design should proceed **in parallel**. Neither a polished UI nor a chosen DES framework is a prerequisite for architecture *proposals*. Neither may prematurely dictate the other.

**Codex should identify the conflict, recommend a reconciliation, and flag it as an owner decision—not silently assume either sequence is approved.**

## 1. Product / research objective

Build an independent **Research Workbench** for comparing how operational policies change long-run behavior in an abstract, top-access, stacked-bin warehouse. It is **not** an industrial control system, a throughput predictor already calibrated to physical hardware, or a clone of a commercial warehouse.

Core research question:

> Under the same scenario, workload and declared physical assumptions, how do retrieval selection, blocker relocation, return placement and restoration decisions interact to affect current orders, future accessibility, feasibility and system performance?

The workbench has two mutually supportive roles:

1. **Experimentation:** define synthetic scenarios and policy combinations, execute reproducible runs, compare results and understand trade-offs.
2. **Inspection / visualization:** observe a run, inspect decisions and state transitions, replay a failure or anomalous result without silently executing a different simulation.

Do not treat 3D presentation quality as evidence of a correct model.

## 2. Research scope and staged fidelity

### Phase I — Inventory-side operational policies (initial research target)

**Decision points in scope for architecture modeling:**
- **Bin selection:** choose an eligible physical bin when an order may be served by multiple bins containing the required SKU.
- **Blocker destination:** choose a legal destination stack for bins blocking a top-access retrieval.
- **Target return placement:** choose a legal stack for the retrieved bin after port service.
- **Restore decision:** decide whether / when displaced bins return, rather than hard-code restoration.

The initial abstract model may use **one grid, one port, a small number of robots and a simplified deterministic travel-time model**. The model must still represent time, operations, resources and failure outcomes coherently. The exact number of robots and the scheduling abstraction are open design decisions.

**Not a Phase I optimization objective:** detailed robot routing, multi-agent collision avoidance, charging, realistic acceleration, generalized order batching, or joint optimization of all decisions.

### Later candidate research dimensions (not commitments)

- **Phase II:** robot/resource assignment, task scheduling, port competition.
- **Phase III:** traffic routing, congestion and space-time reservations.
- **Phase IV:** joint policies, learning/optimization or agents under explicit observation/action/evaluation contracts.

An architecture may reserve clean boundaries for future fidelity but must not build speculative machinery before it is justified.

## 3. Domain semantics to propose — not classes or database schema

Codex should propose a **minimal conceptual domain model** covering:

| Concept | Required meaning / questions |
| --- | --- |
| Grid and Stack | Spatial identity; ordered storage positions; stack height/capacity; which bin is top-accessible. |
| Bin / Container | Stable physical identity; inventory contents; exactly one physical custody/location state. |
| SKU and inventory quantity | Product identity versus physical bin identity; allocation, decrement and fulfillment semantics. |
| Order / Request | Arrival, demand, allocation, completion/failure/censoring; multiple candidate bins. |
| Robot and Port | Resource availability, custody and service state, with declared fidelity limits. |
| Operation / Task | Retrieval, blocker move, delivery, service and return; valid start/completion boundaries. |
| Decision / Policy | Read-only observation + feasible alternatives -> proposal; validator accepts/rejects. |
| Scenario / Run / Experiment | Configuration, exogenous workload, policy identity, outcome and reproducibility evidence. |
| Event / Projection | Causally ordered, time-stamped effects from which inspection/replay views are derived. |

Do **not** assume that a generic `slot` means both a bin compartment and a physical stack location. Do **not** prescribe a particular set of Python classes, storage engine or module layout now.

### Correctness invariants (research requirements)

- A bin has **one authoritative custody/location** at a time (e.g. stack, robot or port; explicit in-transit semantics when necessary), never two.
- Only the **top-accessible** bin may be lifted from a stack.
- Stack capacity, placement eligibility and declared resource exclusivity must not be violated.
- Inventory quantities and order fulfillment must reconcile; negative inventory or fulfillment beyond request is illegal.
- Proposed policy actions never mutate the authoritative world state; the domain validates and executes accepted transitions.
- A reservation is not the same as physical occupancy; ownership, release and failure paths must have explicit semantics.
- **Simulation completion** is a business/domain outcome, not merely “the event scheduler returned” or “the UI finished animating.”
- An impossible operation must yield a **typed outcome** (such as infeasible, failed, timed out or censored, as appropriate), not be silently treated as a successful run.

Codex should describe **who owns truth**, whether transitions are atomic, and **when** state changes during an operation: at start, completion or through explicit intermediate states. This is an open technical decision requiring a clear temporal contract.

### Required small counterexamples

1. Target at top: no blocker relocation.
2. Target buried under two bins: at least those two blockers must be addressed before retrieval, with a valid sequence.
3. Nearly full grid / very limited spare capacity: only legal moves accepted, otherwise explicit infeasibility.
4. Same SKU present in two bins with different depth/location: selection policies may choose differently.
5. No feasible blocker destination: recorded outcome plus inspectable failing state.
6. Competing operations toward the same physical destination: no simultaneous conflicting placement regardless of completion flags.

These are **acceptance scenarios to design**, not claims that code or tests already exist.

## 4. Operational workflow and policy boundaries

Candidate minimal operational journey:

`order arrival -> feasible bin candidates -> bin selection -> blocker moves -> target retrieval -> port service -> target return -> next order`

Define restoration and resource release explicitly rather than hiding them as fixed incidental steps.

The domain is the final authority for feasibility; a policy may choose only among declared candidates or propose an action that is independently validated. Codex should compare the strengths/limits of:
- online per-decision policies;
- batch or sequence-level planners;
- deterministic heuristics versus stochastic algorithms;
- validating an entire proposed plan versus validating one action at a time.

Be precise about how partial plans, stale decisions, resource contention and infeasible choices are represented. Do not assume a solver reporting success means its actions are executable.

## 5. Experiment integrity, metrics and replay

**Headless execution and interactive replay must refer to the same recorded run.** UI playback is a projection, **not** a fresh policy execution.

The proposed experiment/run contract should address, at minimum:

- scenario identity/configuration and declared model fidelity;
- model, policy and experiment configuration versions;
- frozen or reproducibly generated **exogenous inputs** (order arrivals, demand and service-time draws), distinct from per-policy random search;
- structured, causally ordered decisions, accepted/rejected transitions, failures and outcome records;
- simulated timestamps versus wall-clock compute time;
- comparable acceptance/completion/failure/censoring denominators;
- paired comparisons, repeated seeds, dispersion/uncertainty and policy interaction effects as later capabilities.

**Metric families (candidate definitions, not hard-coded dashboard requirements):**
- Service: throughput, cycle time distribution, port idle/starvation.
- Storage/operations: target depth, blocker moves, restore moves, infeasible rate.
- Resources: utilization and travel/service/wait time under explicit definitions.
- State quality over time: depth distribution versus demand frequency, accessible demand, grid imbalance.

Avoid treating `same seed` as automatically implying the same realized workload across policies. Prefer shared exogenous sequences and independent policy randomness, then state the remaining limitations.

A replay should let a researcher inspect **which decision was made, what alternatives were feasible, the pre/post-state, when the effect occurred and why a run stopped**. Codex must propose the minimum event/snapshot contract needed for this, along with storage size and performance trade-offs. Snapshot frequency and file format remain open.

## 6. Product / UX input — a parallel track, not a frozen UI specification

**Working hypothesis:** research workbench first; 3D/2.5D simulator is the central **visual exploration surface**, but run/experiment semantics—not decorative animation—anchor the product.

One journey to support:

`Open synthetic demo -> adjust policy -> execute experiment(s) -> compare results -> choose anomalous run -> replay & inspect a decision`

Candidate three modes to validate in the interactive prototype:

1. **Scenario / Setup:** warehouse, workload, resources, policy presets and assumptions.
2. **Experiments / Compare:** batch execution, outcome comparison, distributions and outliers.
3. **Replay / Inspect:** scene, event timeline, entity/decision inspection and relevant metrics.

**Desktop-only design hypothesis:** a compact floating selector/navigation on the left, a central scene viewport, contextual statistics/inspector on the right, and replay/timeline controls when inspecting a run. The right panel may change with mode and selection. These details remain UX hypotheses and must not force frontend frameworks, rendering engines or event storage schemas yet.

Prototype may be interactive **HTML + SVG** with synthetic data. A clickable prototype must be labeled *Concept / Not Implemented*. Do not fabricate simulation-backed interactivity or treat mocked KPI values as experimental results.

### Critical UX ↔ architecture handshake

Architecture discovery should identify what UX needs from the domain without pretending that the screens are final:
- distinguish scenario configuration, an experiment group, an individual run and a moment/decision within that run;
- stable entity and run identities for click-through;
- state-at-time, event chronology and links from metric outliers to replay context;
- inspectable failures and rejected policy decisions, not only successful runs;
- whether the initial viewer uses an offline completed trace, a live stream or both, with honest cost/replay implications.

## 7. Architecture proposal questions for Codex

Produce **alternatives and recommendations**, not predetermined code:

1. Minimal domain boundaries/aggregates, canonical state ownership, operations and invariants.
2. Clock/event semantics: where a DES scheduler adds value; compare `salabim` to a minimal custom event queue or other justified option **without committing to one now**.
3. Decision boundary: read-only observation, feasible candidates, validation, policy versioning, online/batch adapters, and rejection/fallback.
4. Experiment execution: common inputs, parallel/batch orchestration, run manifests, outcome integrity and statistical comparison.
5. Replay: event log/snapshot trade-offs, deterministic projections, action duration/interpolation and UI independence.
6. Model fidelity: inexpensive travel abstractions now; avoiding a rewrite if ports/resources/traffic become research targets.
7. Architecture ↔ UX dependencies: what can be stable immediately and what should wait for first prototype review.
8. Technology choices and licensing/provenance: explain **why/when**, not merely pick a stack.

**Anti-goals:** premature platform/plugin framework, unneeded cloud stack, auth/database by default, full MAPF, elaborate real-time 3D, proprietary model mirroring, implementation before owner approval.

## 8. Requested deliverable and review gates

Codex's **first deliverable is a docs-only Architecture Proposal added to this existing branch and Draft PR #1**, not a simulator. **Continue PR #1 rather than opening a duplicate architecture PR.** If unable to update this branch, report the blocker before creating another PR. Write in Traditional Chinese with necessary English engineering terminology. Include:

1. Reconciling existing visual-first brief with this research-first proposal, including a clear decision recommendation.
2. Architecture alternatives/trade-offs and one recommended **smallest viable design**.
3. Domain concept/state ownership diagram (Mermaid), legal transition lifecycle and explicit invariant/failure cases.
4. Conceptual contracts for policy decisions, run evidence, event/replay projection and experiment comparability; **not** a prematurely frozen API.
5. Two linked vertical slices and acceptance evidence:
   - **Research slice:** deterministic top-access case -> accepted domain transitions -> recordable replay.
   - **Product slice:** a minimal interactive visual flow -> policy choice -> an actual run -> inspectable results/replay.
   Explain sequencing and how to avoid building a purely cosmetic movement demo or an invisible simulation platform.
6. Phased roadmap with milestones, explicit non-goals, tests, traceability and a full draft of the first implementation Issue **inside the proposal only**.
7. Open decisions for owner/ChatGPT: scope, timing semantics, policy feasibility, replay granularity, UI/architecture handshake and technology choices.

**Stop after updating this existing docs-only Draft PR #1.** Do not create implementation Issues, merge, install/runtime scaffold, or implement until explicit owner Go.

## 9. Decisions and unresolved questions register

| Topic | State now | Required next decision |
| --- | --- | --- |
| Independent, generic top-access decision research | Research direction proposed | Owner confirms as v0 research focus |
| Domain integrity and reproducible experiments | Design constraint | Codex proposes credible minimum contracts |
| Three product modes and floating desktop layout | UX hypothesis | Prototype + owner review |
| Domain-first vs visual-first first executable milestone | **Conflict with prior brief** | Owner reviews Codex's staged recommendation |
| DES framework / frontend / rendering engine / storage | Open | Codex presents alternatives, no premature implementation |
| Multi-robot resource/traffic fidelity in v0 | Open with narrow Phase I target | State exactly what is and is not simulated |
| Reuse of former-employer material | **Not permitted** | No upload/reuse; public-only clean-room work |

**Version rule:** A proposed design is not an owner-approved decision. Document why later revisions replace earlier assumptions. Use GitHub as proposal/review history and explicitly name the approved baseline when owner Go is issued.
