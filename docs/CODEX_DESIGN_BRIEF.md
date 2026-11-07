# Codex design brief — Cube-ASRS Decision Lab

**Date:** 2026-11-07  
**Status:** owner-provided product/research context; **not** an approved architecture, implementation plan, or permission to code.  
**Target:** `TSUNGYENTSAI/cube-asrs-decision-lab` (initially private).

## 1. Assignment (proposal only)

Act as a senior simulation systems engineer and technical designer. Inspect this repository and independently investigate practical architecture options. Return **one coherent architecture and staged-delivery proposal for review**, including a complete **draft for the first GitHub implementation Issue**.

**Do not implement, install dependencies, or create implementation Issues.** You **may create one documentation-only design branch and a Draft PR** for the proposal. Do not modify production code or start a simulation prototype yet. The workflow is:

1. Owner + ChatGPT provide intent and review criteria.
2. Codex researches, writes the proposal as versioned Markdown with diagrams (Mermaid and/or original SVG mockups), and opens a **docs-only Draft PR** against `main`. Include alternatives and decisions needed. Keep the full draft for the first implementation Issue in the proposal, **not** as a created Issue.
3. ChatGPT reads the Draft PR and leaves GitHub review comments; Codex reads them and revises the same PR; owner decides Go / Revise / Hold.
4. Only after owner Go: finalize/merge approved design documents, create approved implementation Issue(s), implement via separate PR(s), test, review.

You may recommend changing any proposed stage or technology when justified. Clearly separate **confirmed requirements**, **working hypotheses**, and **your recommendations**.

## 2. Product and learning goal

This is a **public-portfolio-oriented, clean-room personal research lab** (private during incubation), not a commercial AS/RS product and not a clone of AutoStore, Ocado, Mytra, or a past employer's product.

Core long-term research question:

> How do different operating policies and combinations of algorithms perform under changing warehouse configurations, workload distributions, resource constraints, and simulation assumptions? How strong is the evidence for selecting one policy over another?

Two roles:
- **Simulator:** model an abstract but internally consistent warehouse, its resources and state transitions.
- **Lab:** construct scenarios, observe execution, compare policies and experiments, understand effects and trade-offs.

The owner wants a portfolio complement to the separate `mapf-splice` project: emphasize **discrete-event modeling, controlled experiments, warehouse operations and decision quality**, not another full multi-agent pathfinding product.

Preferred simulation stack: **Python + salabim**; frontend/backend stack should be proposed and justified (rather than hardcoded without investigation).

## 3. User-prioritized development sequence

**Priority 1 — a visually convincing, real end-to-end vertical slice.** The first meaningful result must have a **frontend**, a configurable or preset warehouse layout, and basic robot movement driven by actual simulation state. The user should be able to see:
- one robot executing a simple movement task;
- multiple robots moving in a shared warehouse;
- a minimal baseline task/route selection algorithm;
- useful controls such as play/pause/step/reset, and an understandable indication of events or simulation time (propose minimal viable subset).
Do **not** implement an animation disconnected from the simulator and call it a DES. A lightweight 2D/top-down/2.5D view is acceptable; photo-realistic 3D is **not** a priority.

**Priority 2 — containers and physically meaningful operations.** After movement is working, add containers/bins, pickup/transport/drop-off, resource constraints, and then **top-access stacks**: buried containers require a valid sequence of moving blockers. Consider workstations and return/reposition behavior progressively. Distinguish a simplified concept model from a faithful model of any commercial mechanism.

**Priority 3 — experiment comparison.** Build scenario selection/configuration plus experimental execution and comparison views. Explore policy families such as task selection, relocation, storage placement and scheduling. Measure system outcomes (throughput, completion time, relocation count, waiting time, utilization, failures) with clear definitions and reproducible conditions. Investigate main effects, interactions, context-dependent best policies, and uncertainty.

**Longer-term, NOT v0.1 commitments:**
- external optimizer adapters (e.g. BRP solvers);
- prediction / system identification / workload estimation, with no future-information leakage;
- AI Agent / online scheduling via explicit observations, actions and evaluation;
- richer physical fidelity or large-scale traffic simulation, if experiments justify it.

**Key architectural intent:** The visible Scenario / Simulation / Experiment Lab should be an evolving user workflow; the internal physical fidelity may evolve. Aim for **stable evidence & experiment interfaces, replaceable simulation detail**, not a speculative universal framework.

## 4. Prior experience: contextual inspiration, not reusable assets

The owner has previously worked on complex storage DES. Broad, non-confidential problem categories are: stacked inventory, order/workstation demand, containers, blocked retrieval, temporary relocation, return placement, multi-resource execution and randomized workloads. These are **public-domain/general problem categories**, not a specification to reproduce any past system.

**IP / data boundary is mandatory:** Do not import, copy, port, reverse-engineer or upload old employer code, documents, diagrams, API schemas, class names, customer data, site configurations or performance numbers—even into this private repo. Do not ask Codex to access that material automatically. If a historical detail is necessary, request a newly written, sanitized and rights-cleared **conceptual explanation**; otherwise derive a fresh model from public research and original design. The attached historical materials in the owner's private conversation are **not** approved for repository reuse.

Use synthetic generated configurations and datasets. Review licenses/provenance for any third-party algorithm and benchmark.

## 5. Public references (optional research starting points)

- [RAWSim-O](https://github.com/merschformann/RAWSim-O): simulator/decision-method integration in robotic fulfillment; not a codebase to reproduce.
- [brp-random-key-optimizer](https://github.com/guilhermenahass/brp-random-key-optimizer): restricted Block Relocation Problem, search heuristics, instance evaluation. **Important:** a batch BRP solver with a fixed target sequence is not necessarily a valid online policy for dynamic orders.
- [DLTS](https://github.com/ahottung/DLTS): pre-marshalling solver and instance benchmarks.
- [WarehouseDES-demo](https://github.com/Rownak/WarehouseDES-demo): small experiment with controlled stochastic inputs and policy comparison.
- [salabim](https://www.salabim.org/): preferred DES library.

Check repository facts yourself and distinguish observed features from assumptions. Do not copy protected assets or code from these sources; attribution/license compliance is required where applicable.

## 6. Architecture decisions for Codex to examine (not dictated solutions)

- What is the **smallest coherent domain state and event model** supporting a robot-only first slice without major rewrite for future container handling?
- How do **scenario generation**, **simulation clock**, **robot/resource/task world state**, **decision policies**, **event log**, **playback projections**, and **experiment runner** relate? Identify state ownership and explicit contracts. Avoid an over-engineered package/plugin system.
- Where does salabim add real value from the **first movement demo**, versus using a simple discrete tick loop? If proposing a staged transition, explain migration cost and what invariants remain stable.
- Should the frontend consume a **completed deterministic event trace** (and animate it), a live stream, or both? Compare replayability, UX and implementation cost, and recommend a minimal first option. UI animation time must not be confused with simulation time.
- Define just enough **single/multi-robot motion semantics** (occupancy, head-on conflicts, wait, deadlock/failure policy) to avoid claiming impossible movements. Full MAPF, 3D motion and path planning performance research are out of initial scope.
- Identify policy interfaces for both **batch planners** (e.g. a BRP relocation plan) and **online decisions** (e.g. task dispatch). Policies must not directly corrupt simulation truth; outputs require validity checks.
- Treat synthetic workload as **external input**, preferably pre-generated for fair comparisons, not randomness arbitrarily consumed by policy-specific execution paths.
- What small tests, invariants, reproducible seed/version manifests, and minimal experiment artifacts should be present from the beginning?
- How to keep the first usable lab UI understandable without implementing dashboards, a database, user auth, expensive 3D graphics or cloud services?
- Address licensing and clean-room constraints.

## 7. Requested output — return a proposal, not code

Please respond in **Traditional Chinese**, with concise technical English terms where useful. Include:

1. **Current repository facts** and assumptions (this is a new/empty repository unless inspection says otherwise).
2. **Recommended system architecture**, including a small logical diagram, module responsibilities, key I/O contracts, world-state ownership, and major alternatives/trade-offs. Distinguish stable boundaries from internal details that can change.
3. **Phase/milestone proposal** aligned to the owner's visible progression: (a) frontend + real 1/N robot movement, (b) container handling, (c) top-access retrieval/relocation, (d) DES operational performance and Lab comparison, (e) future optimizer/prediction/agent extensions. **You may combine/reorder phases** with justification. For each phase: the *user-visible demonstration*, delivered capability, acceptance criteria, dependencies, explicit non-goals, main risks. Avoid an excessive number of tiny Issues.
4. **First executable vertical slice**: narrowest end-to-end demo that really runs. Describe behavior and acceptance evidence, including a manual demo and at least a few automated invariants.
5. **Full draft for the first GitHub Issue**: title, problem, scope, out-of-scope, deliverables, acceptance, tests/evidence, risk, reviewer decisions. **Do not create the Issue.** List later Issues only as a dependency-aware outline, not fully specified implementation designs.
6. **Decision points requiring owner input** and your recommendation. Explain why those choices matter.
7. **Potential learning outcomes** (DES architecture, controlled simulation experiments, policy/evidence interpretation); tell us which are testable in phase one and which must wait.

**Review standard:** A convincing first visual demo, correct simulation semantics, maintainable minimum architecture, a coherent research trajectory, and strong scope control. We explicitly prefer an incremental working system to a speculative fully generic AS/RS platform.

**Stop after opening or updating the docs-only Draft PR. Await owner/ChatGPT review and explicit Go before implementation.**

## GitHub-based handoff and visual evidence

- Put the complete proposal in versioned repo files, not only a long PR description or a Codex chat transcript. The PR description should act as an index with file links and the major unanswered decisions.
- Use GitHub-native Mermaid (inside Markdown) for architecture/sequence diagrams. Optionally commit original text-based SVG conceptual UI layouts in `docs/visuals/`; label clearly **Concept / Not Implemented**. Screenshots/GIFs of actual running features are appropriate **only after implementation**. A visual mockup is not evidence of simulator correctness.
- Avoid copying previous employer visual designs or documentation; all artifacts must be new and rights-cleared.
- Put first implementation Issue as a complete **draft within the design document**, not a created GitHub Issue until Go.
- In each review cycle, Codex should check the existing Draft PR discussion and inline review comments, respond to concrete points, and push an updated proposal to the same branch.
- ChatGPT's GitHub connector can review files and PR comments; private image binaries may not be reliably directly inspectable through it. Keep key arguments and constraints in text/Mermaid/SVG, plus descriptions and reproducible methods for visuals.
- Neither assistant automatically receives PR notifications or starts work in the background. The owner triggers Codex to prepare/respond and asks ChatGPT to review a named PR or the latest open design PR. This eliminates **copying draft content**, not the need for a short handoff prompt.
- The owner retains Go / Hold / Merge authority. A GitHub PR review comment is advisory; if the PR author and GitHub connection use the same account, a formal self-APPROVE may not be possible.
