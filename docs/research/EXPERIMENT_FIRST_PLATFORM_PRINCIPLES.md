# Experiment-first Platform Principles

> **Status:** Long-term architectural intent and extensibility review guide. **Not** a new M1 implementation specification, feature commitment or permission to refactor current work.

## North star

The long-term unit of research is an **Experiment**, not an ASRS screen or an individual simulation run. The platform should help a researcher define controlled algorithm comparisons, execute auditable simulations, inspect why outcomes diverge, and qualify what claims the evidence supports.

ASRS is the first domain. Its domain model remains rigorous and independent. This does **not** mean replacing domain behavior with a generic, loosely typed plugin framework.

### Stable responsibilities worth preserving

1. **Domain truth and time:** One authoritative state writer per simulation instance owns legality, custody, resource reservations and event-time semantics. Policies propose domain-valid decisions; UI/aggregators never simulate hidden transitions.
2. **Simulation domain model:** Explicit operations, resources, state evolution and model/semantics versions. Multi-robot and SKU additions may require a versioned domain change, not just a scenario parameter.
3. **Scenario/workload:** Controlled initial world/configuration is distinct from an exogenous demand/workload realization. Persistent trajectories are distinct from M1 fresh single-target trials; workload generators declare seeds and versions, and policies' available future information.
4. **Algorithm/policy:** A policy declares what decision it controls, what observations it receives, supported conditions/constraints and what action it returns. Do not insist on a global plugin ABI before there is a second real capability.
5. **Experiment:** An explicit research question, treatment factors, applicable scenarios, baseline, comparison/pairing design, metrics, stopping/budget rules and validity/exclusion protocol. Some factor combinations may be inapplicable; don't assume a naive Cartesian product.
6. **Run/evidence:** Unique runs and immutable, versioned source of truth for executed decisions, state transitions, event intervals, outcomes, integrity and metric references. Failure, truncation and unsupported schema are first-class states.
7. **Analysis and replay:** Comparison computes defined aggregates from verified runs; replay projects those *same* records into 3D and decision inspection. Neither invents events, timing or successful values.
8. **Qualification and provenance:** Claims identify the environment, model versions, assumptions, coverage, measured variability, failure modes and what is untested. Synthetic benchmarks alone do not show operational validity.

These are **conceptual boundaries**, not a demand for eight packages, services or new runtime APIs in M1.

## Distinguish immediate invariants from future extensions

| Boundary | Preserve now in M1 | Add only with an authorized study |
| --- | --- | --- |
| Scenario and experiment | Identity, controlled fixed initial fixture, matched targets, honest paired denominator | Exogenous order stream, persistent state, experimental-factor registry, design matrix |
| Simulator/domain | Single state authority, event/operation/custody integrity, explicit version | Return/service, SKU, concurrent resources, traffic legality and scheduling semantics |
| Policy | Nearest and Emptiest's exact defined scope and observations | Other decision types, compatibility declarations, combinations and adaptation |
| Artifacts | Traceability, immutable run evidence, validation, units, replay identity | Multi-task trajectories, cross-version projections and larger evidence indices |
| Frontend | M1's **fixed 3×3×4, 27-bin, 1R/1WS** selector, trial/compare/replay, no fictitious data | Scenario-driven editors, algorithm-factor controls, long-horizon/robot views |
| Statistics/qualification | 27 target pairs are deterministic fixed-fixture comparisons, no fake confidence | Paired trajectories, independent sampling, DOE, uncertainty and calibration |

The M1 numeric fixture and policies are **scope-limited configuration**, not evidence of general simulation or UX capability. Equally, the fact that a future field could exist is not proof that the current system supports that behavior.

## Three focused Platform Extensibility Review questions

1. **Experiment and evidence:** Can the present identities, provenance, run artifacts and metric references be interpreted under future scenario/workload/factor versions without silently redefining a completed M1 run? When not, document a versioned extension/migration or separate reader instead of weakening M1 validation.
2. **Frontend:** Are Scenario → Experiment → Run → Comparison → Inspect/Replay coherent presentation concepts, while the fixed 27 bins, target selector, Nearest/Emptiest and 54 slots are explicitly M1-specific UI behavior? Avoid a generalized UI framework until exercised by an actual second scenario.
3. **Domain evolution:** Which assumptions are single-trial/single-robot only (world reset, terminal WS release, no service/return, full XY connectivity, no other robot conflicts)? What exactly changes when introducing multi-task/robot/SKU? Preserve the ownership boundary, but permit explicit model-versioned semantic changes.

Acceptable low-cost review evidence includes a typed compatibility matrix, a tiny *non-product* second fixture and focused contract tests. These must not manufacture runtime capability, relax existing tests or obligate immediate implementation.

## Statistical and engineering validity

- Specify the **experimental unit**. For M1 a fixed target pair is one deterministic comparison on one fixed initial fixture; 54 slot executions do not constitute 54 independent random warehouses.
- For long-horizon comparisons, pair treatments on the same *exogenous* initial condition/workload sample, but let their **endogenous inventory states diverge**.
- Distinguish algorithm randomness, randomized workloads, execution nondeterminism and repeated identical trials; preserve provenance and seeds for each.
- Require typed failure/partial/censored outcomes and denominators before means/rankings. Report tails, feasibility and compute/search overhead when decisions affect them.
- Design controlled screening/factorial/sensitivity studies only once adequate factors and independent sampling units are defined. A large scenario count is not operational validation.
- Operational claims need purpose-specific real-world calibration and validation, plus explicit unknowns; model correctness, performance, robustness and external validity are separate claims.

## Change policy

- M1 architecture, approved C1–C9 and A/B/C ownership remain the authoritative **current** contract. This file creates **no** new M1 acceptance gate, UI/3D deliverable, database, optimization runtime, return logic or traffic controller.
- Treat the [optimization research catalog](OPTIMIZATION_RESEARCH_CATALOG.md) as a versioned backlog of questions, not a pipeline of pre-approved features.
- Expand capabilities in increments led by a falsifiable question and executable protocol; implement only the seams the next increment exercises.
- Keep domain/experiment/artifact versions and clear readers/adapters where necessary. Good extensibility limits the radius of future changes; it does not promise no refactoring.
- Do not import former-employer code or proprietary material into this personal, clean-room project.
