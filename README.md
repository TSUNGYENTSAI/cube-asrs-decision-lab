# Cube-ASRS Decision Lab

A personal, clean-room research lab for inspecting synthetic top-access retrieval and comparing operational policies.

**Current status:** M1 scope and fixture/motion/technology defaults have owner Implementation Go. Phase 0 Engineering Handoff is in review on [Draft PR #1](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/1). Design merge requires the owner's decision; no simulator or verified experiment result exists yet.

## Start here

1. [M1 architecture](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) — authoritative fixture, domain/timing, policies, artifacts and C1–C9 acceptance.
2. [Engineering Handoff](docs/M1_IMPLEMENTATION_HANDOFF.md) — A/B/C Issue drafts, responsibilities, dependencies and evidence coverage.
3. [M1 Tracking Issue #3](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/issues/3) — delivery status and review/merge gates.
4. [AGENTS.md](AGENTS.md) — execution and review agreement.

M1 uses a fixed **3×3×4 grid, 27 bins, one robot and one workstation**. Select any bin, including buried bins, choose Nearest or Emptiest, and inspect the recorded retrieval to WS in genuine 3D. Compare all 27 targets across both policies using **54 fresh independent runs / 27 pairs**. A trial ends at WS Release completion. Metrics describe single retrievals, not continuous throughput.

## Delivery sequence

Codex prepares and executes; ChatGPT reviews; the owner makes final product and Merge decisions. Review all three Issue drafts together, merge PR #1 with owner authorization, create A/B/C Issues, then deliver **A Domain/DES → B 3D/Replay → C Experiment/UX Integration** in three PRs. A starts from `main` containing the approved specification. All three are needed to complete M1.

[UX Draft PR #2](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2) already contains an M1 alignment revision (`b6d3bdb`), with [UX scope Review complete](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/2#pullrequestreview-5813143623) and no blocking design changes. Owner Merge decision remains pending; preserve this reviewed baseline for B. It does not block A. Its SVG concept is not implemented 3D or simulation evidence.

## Scope and provenance

No surface staging, SKU/orders, WS service, return/restore, continuous workloads, multi-robot traffic, layout editor or occupancy sweep in M1. Later milestones require separate scope decisions.

Use original implementations and synthetic scenarios, or appropriately licensed public sources. Never import former-employer code, documents, configurations, diagrams, customer data or proprietary algorithms, including into this private repository.

## Research beyond M1

The project has a longer-term **experiment-first** direction; M1 is a deliberately bounded ASRS study, not a general experiment engine. The following are research planning documents and **do not alter M1 scope or acceptance**:

- [Optimization Research Catalog](docs/research/OPTIMIZATION_RESEARCH_CATALOG.md) — 24 proposed optimization questions across inventory/relocation, orders/tasks, multi-robot coordination, resources and joint policies; staged dependencies and S2 long-horizon study hypothesis.
- [Experiment-first Platform Principles](docs/research/EXPERIMENT_FIRST_PLATFORM_PRINCIPLES.md) — stable ownership/evidence boundaries and three targeted extensibility-review questions; future domain capabilities require separate approval.
