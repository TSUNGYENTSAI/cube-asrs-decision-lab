# Optimization Research Catalog

> **Status:** Research backlog / living questions, not an implementation roadmap or Independent Retrieval acceptance expansion.
>
> **Scope of this document:** Original, synthetic top-access ASRS research. The experiment-first platform is domain-agnostic in intent; ASRS is its first domain. Candidate scales, methods, questions and study stages are proposals until separately approved.

## Purpose and authority

The project investigates how interacting algorithms, parameters, workloads and constraints change both immediate decisions and long-horizon system outcomes. This catalog records *what to learn*; it is not a task tracker or an alternative technical specification.

- **Implemented:** [Independent Retrieval](../INDEPENDENT_RETRIEVAL.md), [Persistent Tasks](../PERSISTENT_TASKS.md), [controlled sensitivity comparisons](../CONTROLLED_STUDY.md), and the [training environment](../TRAINING_ENVIRONMENT.md). Geometry remains one robot / one workstation / 3×3×4. Persistent trajectories support Nearest, Emptiest and seeded Random; independent retrieval and the controlled matrix use the heuristic pair.
- A01 relocation is executable in both experiment modes. Fixed return-to-source is implemented, but alternative return policies, SKU/orders, multiple robots and learned policies remain research questions. Implemented comparisons do not establish general policy superiority.
- The catalog can grow without modifying domain logic. A study becomes executable only after its semantic prerequisites, scenario/workload definitions, fairness protocol, metrics and evidence plan are reviewed. Do not treat a table row as automatic authorization to implement an algorithm.

### Notation and interpretation

- `R` = robot count; `WS` = workstation count. Example grid dimensions are **candidate study fixtures**, not fixed platform architecture.
- **Scenario conditions** (robot count, capacity, SKU mix, arrival process, starting world) are *factors to control*; only become **decision variables** in a design optimization question such as D04.
- **Decision** is what the algorithm may choose; **candidate methods** are ideas for a controlled comparison, not claims of algorithm compatibility, completion or quality.
- Paired trials share a defined, auditable scenario/workload realization. Independent runs with identical deterministic inputs are replicates of execution, **not independent sampled worlds**.

## Questions (24 across five families)

### A. Inventory and relocation (7)

| ID / research question | Candidate scale & scenario | Algorithm decision | Candidate methods | Primary outcomes |
| --- | --- | --- | --- | --- |
| **A01 — Blocker relocation destination** | 1R / 1WS; Independent Retrieval 3×3×4, 27 bins | For a buried target, select a legal destination stack for each top blocker | Independent Retrieval: Nearest / Emptiest; future: cost-aware | Per-trial completion time, moves, XY travel; future inventory impact |
| **A02 — Multi-step blocker planning** | 1R / 1WS; small top-access grid | Choose a sequence of legal destinations when multiple blockers must be moved | Sequential greedy / bounded lookahead / beam search | Total retrieval cost, planning cost, resulting state |
| **A03 — Bin/instance selection** | 1R / 1WS; multiple bins per SKU | Choose which eligible physical bin satisfies an SKU demand | Nearest / least digging / minimum estimated retrieval cost | Fulfillment cost, resulting inventory accessibility |
| **A04 — Post-WS return placement** | 1R / 1WS; repeated retrieval with explicit return | Select return destination after a defined workstation service/return event | Original slot / nearest available / demand-aware | Return cost, downstream digging and storage feasibility |
| **A05 — Initial storage assignment** | 1R / 1WS; e.g. 5×5×4, SKU demand skew | Place arriving inventory or construct initial slotting | Random / ABC slotting / demand-aware | Retrieval cost distribution, occupancy accessibility |
| **A06 — Proactive reshuffling** | 1–2R / 1WS; idle windows, forecast demand | Decide if/which bins to move before requests arrive | None / threshold / forecast-guided | Net benefit after reshuffle cost, disruption, forecast error |
| **A07 — SKU distribution/replication** | 1–2R / 1WS; multiple copies and stacks | Allocate units/copies of a SKU across stacks | Concentrated / distributed / demand-weighted | Stock access latency, blocking exposure, utilization |

### B. Order and task optimization (6)

| ID / research question | Candidate scale & scenario | Algorithm decision | Candidate methods | Primary outcomes |
| --- | --- | --- | --- | --- |
| **B01 — Order batching** | 1–4R / 1–2WS; multi-order SKU stream | Choose which orders to group and batch-size constraints | FIFO batching / SKU similarity / cost-aware grouping | Batch completion, duplicated retrievals, order waiting |
| **B02 — Batch sequencing (batch order)** | 1–4R / 1–2WS; pre-formed batches | Choose processing order of batches | FIFO / shortest processing time / earliest due date / lookahead | Tardiness, flow time, aggregate retrieval cost |
| **B03 — Within-batch retrieval sequence** | 1–2R / 1WS; multiple requested bins | Choose order of SKU/bin retrievals within a batch | Nearest-next / least digging / bounded sequence search | Travel, reshuffles, completion time |
| **B04 — Task scheduling and priority** | 1–4R / 1–2WS; queued task types | Order runnable retrieval/relocation/return tasks with precedences | FIFO / priority / estimated remaining cost | Wait time, utilization, missed deadlines |
| **B05 — Retrieval versus put-away arbitration** | 1–4R / 1–2WS; simultaneous arrivals | Allocate shared resources to retrieval and put-away | Retrieval-first / balanced / queue-aware | Queue delay, throughput, starvation |
| **B06 — Dynamic rescheduling** | 1–4R / 1–2WS; online arrivals | Decide when and how much to replan after new events | Static / rolling horizon / event-triggered | Improvement versus replanning overhead, plan stability |

### C. Multi-robot coordination (5)

| ID / research question | Candidate scale & scenario | Algorithm decision | Candidate methods | Primary outcomes |
| --- | --- | --- | --- | --- |
| **C01 — Robot-task assignment** | 2–4R / 1WS; competing executable tasks | Assign queued tasks to available robots | Nearest robot / estimated completion time / linear assignment baseline | Makespan, utilization, wait time |
| **C02 — Stack/resource reservation** | 2–4R / 1WS; shared stacks/WS access | Reserve mutually exclusive stack or service resources in time | FIFO lock / priority reservation / time-window reservation | Blocking, deadlock freedom, scheduling delay |
| **C03 — Multi-robot traffic planning** | 2–4R / 1–2WS; actual spatial interference | Coordinate time-space paths and collision-free traversal | Prioritized planning / CBS / rolling-horizon MAPF | Travel delay, collisions/deadlocks, solve time |
| **C04 — Relocation externality** | 2–4R / 1WS; overlapping future stack demand | Price or constrain harm that one robot's relocation causes others | Independent greedy / shared marginal cost / joint lookahead | System-wide moves, interference, queueing delay |
| **C05 — Idle robot repositioning** | 2–4R / 1–2WS; stochastic demand locations | Choose robot idle/parking position after a task | Stay / fixed parking / demand-aware positioning | Future response latency, traffic disruption |

### D. Resource and system design (4)

| ID / research question | Candidate scale & scenario | Algorithm decision | Candidate methods | Primary outcomes |
| --- | --- | --- | --- | --- |
| **D01 — Workstation assignment** | 2–6R / 2–3WS; eligible destinations | Choose destination WS per retrieval task | Nearest WS / shortest expected queue / load balance | Lead time, WS utilization, travel |
| **D02 — Workstation queue scheduling** | 2–6R / 1–3WS; service-time variability | Choose WS service order (not robot motion order) | FIFO / shortest processing time / due-date priority | Queue time, tail latency, tardiness |
| **D03 — Storage headroom allocation** | 1–4R / 1–2WS; variable occupancy | Allocate/reserve spare stack capacity for future relocations | Uniform / fixed reserve / demand-aware reserve | Dead-end frequency, moves, usable capacity |
| **D04 — Fleet and workstation sizing** | 1–8R / 1–3WS; workload sweep | Optimize number of robots and WS under service/cost targets | Parameter sweep / queueing heuristic / simulation optimization | Throughput versus resource cost, congestion inflection |

### E. Joint-policy and robustness research (2)

| ID / research question | Candidate scale & scenario | Algorithm decision | Candidate methods | Primary outcomes |
| --- | --- | --- | --- | --- |
| **E01 — Joint policy selection** | 1–4R / 1–2WS; multiple supported policy factors | Select relocation, selection, batching and scheduling combination | Factorial DOE / screening / Bayesian optimization / joint search | Main effects, interactions, Pareto trade-offs |
| **E02 — Robust or adaptive policy selection** | 1–4R / 1–2WS; occupancy/demand/arrival shifts | Choose fixed policy or contextual switching rule | Static / threshold switch / contextual policy | Worst-tail performance, generalization, switch cost |

## Cross-policy interaction hypotheses (not additional feature tickets)

| Hypothesis | Factor interaction | What must be tested |
| --- | --- | --- |
| H01 | Relocation × occupancy | A nearest stack may become congested or infeasible as free capacity shrinks. |
| H02 | Relocation × future demand | A cheaper present relocation can worsen the cost of future retrievals. |
| H03 | Physical-bin selection × relocation | Choosing the least-buried eligible instance can change tomorrow's stack configuration. |
| H04 | Batching × retrieval sequence | SKU overlap does not imply the best within-batch retrieval order. |
| H05 | Batching × relocation | Grouping orders can avoid repeated digging or cause larger temporary obstruction. |
| H06 | Scheduling × robot assignment | Minimizing individual task completion time can lower system throughput. |
| H07 | Relocation × other robots | A local relocation choice can increase another robot's moves or lock wait. |
| H08 | Fleet size × traffic | Adding robots can yield diminishing or negative marginal throughput. |

Treat each hypothesis as **falsifiable**. Fix the observable information available to each policy; do not give predictive policies oracle future knowledge without labeling that as a separate information condition.

## Capability dependencies

Current persistent experiments preserve inventory across complete retrieval/return
tasks and compare matched external workloads. Future SKU/order handling needs
explicit bin eligibility, replenishment and order lifecycle semantics. Shared
resource contention needs concurrent robot ownership; physical traffic and
multiple workstations additionally need time-space path legality and service
queues. Cross-scenario studies need valid factors and independent sampling units.
These are dependencies for future questions, not numbered delivery milestones.

## Experiment definition and evidence requirements

A study definition should answer, at minimum:

| Field | Meaning |
| --- | --- |
| Stable ID and status | Question ID, hypothesis, Proposed / Ready / Active / Evidence Collected / Inconclusive / Closed (status tracks research, not code delivery) |
| Purpose and estimand | Primary outcome and exact causal/descriptive claim under test |
| Scenario and workload | Grid, bin/capacity distribution, robots/WS, SKU/order generators, initial conditions, horizon; named model versions |
| Factors and treatments | Controlled variations, applicable policies, policy access to information, admissible factor combinations |
| Algorithm decision | State/action/constraints, preconditions, fallback and responsibility for legality |
| Baselines and budget | At least one credible baseline; simulation and search budgets, stopping rules |
| Comparison protocol | Experimental unit, pairing/blocking, randomization/replication, exclusions, denominators |
| Metrics and validity | Units, complete/failed/censored outcomes, objective/constraint metrics, robustness checks |
| Run evidence | Versioned identity, provenance, immutable decisions/operations/snapshots, replay linkage, integrity |
| Dependencies and claims | Required domain semantics, known limitations and what results do **not** establish |

### Evidence levels and claim discipline

1. **Correctness:** domain invariants, operation legality, exact-model test/oracle/replay consistency.
2. **Controlled performance:** measured differences on explicitly defined scenario/workload distributions with honest denominators and uncertainty where meaningful.
3. **Robustness:** variation across predeclared boundary cases, workloads, model perturbations and known failure modes.
4. **Operational validity:** calibrated model against representative external observations for a *specified intended use*. This does not follow from any number of synthetic passing tests.

Avoid claiming real throughput from Independent Retrieval single-task timing, general superiority from a fixed fixture, or confidence intervals from repeated deterministic reruns. DOE (screening, factorial designs, blocking, response surfaces) belongs in **study design** when relevant; do not overbuild an algorithm-agnostic DOE engine before a genuine experiment needs it.

## Managing this catalog

- Catalog entries are research questions, **not GitHub Issues**. Open an Issue only for an authorized study or bounded capability, linking the question ID, protocol and acceptance evidence.
- Update the existing question when the hypothesis, scale or viable methods change. Keep stable IDs and distinguish evidence-backed findings from proposals; use Git history and artifact links rather than accumulating obsolete prose.
- Results of studies belong with the actual experiment definitions, run artifacts and evidence. Summarize only conclusions and coverage here, linking to the authoritative source.
- Keep the platform-level architectural commitments in [Experiment-first platform principles](EXPERIMENT_FIRST_PLATFORM_PRINCIPLES.md) and operational Independent Retrieval contracts in the existing Independent Retrieval architecture. Neither this catalog nor the principles document override that specification.
- Protect clean-room provenance: original synthetic fixtures and licensed public references only; do not ingest former-employer code, confidential scenarios, customer datasets or unapproved technical documents.

