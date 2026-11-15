# Neural Decision Model Research — depth track

> **Status:** Research direction / candidate hypotheses (2026-11-15). **Not** an approved implementation roadmap, product claim, or commitment to implement all stages.

## Purpose and relationship to existing research

The long-term research question is **whether a small trainable decision model can learn useful long-horizon policies in stateful optimization problems, and which representations, architectures, training methods and information assumptions make it work**.

ASRS is an independent, reproducible testbed, not the end goal or a claim of real-warehouse readiness. The aim is to develop first-hand competence in **network architecture, loss/reward construction, training, debugging, scientific evaluation, and runtime inference**, beyond existing local heuristics.

This document is the **depth track**. It complements rather than duplicates:

- [PR #11 — Optimization Research Catalog](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/11): breadth of optimization questions (A01–A07, B, C, D, E) and interactions. **PR #11 is still open**, so links to its candidate document are not assumed to exist on `main`.
- [Issue #22 — Relocation environment](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/22) and [Draft PR #23](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/23): executable decision-step environment, scenario generation, and Nearest/Emptiest parity. **Draft PR #23 is not merged** as of this note; its test evidence is not a neural-policy result.
- [Existing S2.5 controlled studies](../S25_RESEARCH.md): paired workload evidence and the underlying episode/metric discipline.
- [Neural Model Research — Personal Focus](https://app.notion.com/p/41769e2582878110acb0e20a059ce68a): personal long-term learning direction, not a duplicate task tracker.

## Core problem and stable starting boundary

At a blocker relocation decision, select **one legal destination stack ID**:

```text
visible ASRS state + legal destination mask
    -> policy (heuristic or learned)
    -> destination stack ID
    -> same authoritative simulator, trajectory and episode metrics
```

Nearest and Emptiest remain meaningful, reproducible baselines. Initially keep the existing **one robot / one workstation / 3×3 stack layout / persistent 100-task episode / return-to-source for retrieved targets**. The return-to-source rule does **not** rewind the inventory: relocated blockers continue to affect future retrievals.

A trainable model does not own transfer mechanics, timing, task generation, legality, or the simulator. Later return placement, scheduling, and robot coordination are **different actions** and require separately versioned contracts.

The primary outcome is **total simulated completion time for a complete, comparable 100-task trajectory**. Record failures/censoring rather than dropping them or pretending unfinished runs took zero time. Tasks within a trajectory are correlated; **an episode/scenario realization**, not an individual task, is the paired comparison unit.

## Research ladder (candidate studies, not implementation tickets)

| Track | Research question | Candidate evidence / scientific control |
| --- | --- | --- |
| **L1. Learned relocation** | Can a small model learn a useful destination policy, and when does it outperform or merely imitate heuristics? | Compare Nearest / Emptiest, simple MLP policy, and possibly learned/imitation/PPO variants using the **same information and scenarios**; inspect train dynamics and held-out episode costs. |
| **L2. Future-aware decisions** | What is the value of knowing the next `K` retrieval targets? Can the model actually exploit lookahead? | Separate **current-only**, **known demand distribution**, and **oracle next-K** information regimes. Compare against a **lookahead heuristic/planner with the identical oracle access**, not only current-only Nearest. Treat oracle results as an information upper bound, not deployable prediction. |
| **L3. Predictive decisions** | Can a learned forecast of demand (or relevant future events) improve a downstream relocation policy? | History -> predictor -> policy versus history-only / known distribution / oracle upper bound. Measure both forecast error and *downstream decision regret*. Report uncertainty/calibration and distribution shift. |
| **L4. Efficient inference** | How much performance do model size, encoding and inference latency trade for decision quality? | Pareto comparison of 100-task simulation cost, observed inference latency (including preprocessing), memory footprint, throughput, and hardware. Set a specific runtime budget before claiming viability. |
| **L5. Multi-robot central decisions** | Can a global decision model account for externalities from one robot's relocation on other robots, their tasks and shared resources? | Only after explicit concurrency, resource ownership, traffic safety and task-allocation contracts exist. Compare against credible assignment/scheduling/MAPF baselines under identical information and budgets. |

Tracks L2–L5 describe **possible studies**, not a mandate to build new simulation capabilities. Single-robot learning can already probe long-horizon state externalities without adding return-policy, SKU, or multi-robot complexity.

## Model research matrix: do not confound architecture and training

Treat the **architecture** and **learning algorithm** as independent factors:

- **Representation / architecture:** flattened state -> MLP; structured stack tokens -> tiny attention / Transformer; optional candidate scoring head. Keep the **underlying observation information identical** for architecture comparisons.
- **Training method:** supervised behavior cloning from heuristic actions; self-imitation or other offline learning; online actor–critic/PPO. Record the actual training data and interaction budget. A Transformer is a network architecture; PPO is an optimization method, not an action selector.
- **Policy objective:** episode completion cost and legal execution must be measured in the simulator. The later RL reward, discount, bootstrapping, shaping and advantage estimator need explicit owner-led design; do **not** smuggle those choices into the environment adapter.

**L1 proposed first hypothesis:** under matched observations, scenarios, and budget, a trainable small policy may discover relocation choices that trade short-term travel time for improved future inventory accessibility. The null (Nearest/Emptiest remain stronger) is equally legitimate.

**Architecture hypothesis:** attention may help when representing stack relationships and variable information contexts, but it may offer no measurable gain over a well-specified MLP on a fixed nine-stack world. Do not infer generalization to variable stack counts until geometry contracts support them.

## Information and prediction validity

- The environment owns the full resolved future workload and random seeds. The policy only sees the **declared observation**. Avoid train/test leakage through generated workload IDs, heuristic rankings, or action candidate ordering.
- For **current-only**, the model sees current state and the currently requested target, not the entire future sequence.
- For **oracle next-K**, expose the future `K` explicitly as a separate treatment and give matched baselines the same information.
- For **known demand**, provide an explicitly defined distribution or estimator; it is not equivalent to exact next-request knowledge.
- Existing uniform / static-hotspot draws can be i.i.d. conditional on a regime. In that case long request history cannot reliably predict the precise next random bin; it may only improve estimation of the underlying distribution. Sequence prediction requires a **separately specified time-correlated demand generator** (e.g., regime switching or batched orders), without post-hoc cherry-picking.
- Forecast accuracy alone is insufficient: measure whether the policy using the forecast improves downstream episode cost, ideally relative to an equally informed non-neural baseline.

## Experimental discipline

1. **Frozen comparison units:** identical initial ordered inventory + the exact same 100 resolved requests for every policy in a pair; each policy then evolves its own inventory endogenously.
2. **Train/validation/test split:** independent inventory/demand realizations, held-out combinations/regimes and multiple independent **model training seeds**. Environment seed is not a model seed.
3. **Primary outcome:** paired difference in complete-episode simulated milliseconds, plus completed/failed/censored denominators. Secondary diagnostics: relocation count, per-task cost, layout outcomes, inference compute and learning curves.
4. **Fair information:** no model with extra future knowledge is claimed superior to a baseline that never saw that information. Add matched-information heuristic lookahead/planning controls when future access is introduced.
5. **Fair budgets:** match environment interactions / wall-clock or update budget as appropriate, report network parameter count and inference time; use uncertainty across distinct sampled episodes and training seeds.
6. **Ablation and failure analysis:** separately remove demand context, history, attention, or reward terms; inspect when and why behavior regresses. A null or negative result is still useful research evidence.
7. **Reproducibility:** version observation/action schema, workload, model/trainer/checkpoint and evaluation configuration; distinguish action-trace replay from re-running a frozen learned policy.

## Ownership and near-term boundary

**Now:** finish and review the model-agnostic environment and independently seeded 100-task Nearest/Emptiest parity in [Draft PR #23](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/23). Do not equate an unmerged draft's reported evidence with an accepted contract.

**Next (owner-led learning):** define the first neural observation, action masking, reward/return conventions and a small MLP policy; understand the forward pass, actor/value losses, PPO update and failure modes before asking Codex to generate a complete opaque trainer. Codex can assist implementation/debugging.

**Then, only when evidence justifies:** compare training methods, a tiny Transformer, future-aware input, learned demand forecasts, inference efficiency and central planning. No dates, required parameter counts, guaranteed performance improvement, GPU cluster, or rollout to actual warehouses are approved by this research note.

**Documentation lifecycle:** PR #11 is the breadth catalog; this document is the depth hypothesis map. Keep research evidence in individual future experiment results rather than continually expanding this document into a task backlog. Merge requires owner review. Public release requires an intellectual-property / license audit; this repository is currently private. Do not import employer/customer code, data, unpublished metrics, or internal designs.
