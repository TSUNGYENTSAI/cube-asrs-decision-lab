# Codex collaboration guide

## Start here

Read [M1 architecture](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) and [Engineering Handoff](docs/M1_IMPLEMENTATION_HANDOFF.md). The architecture is the current technical specification; handoff/GitHub Issues allocate work without redefining it.

## Current authorization and responsibilities

- M1 scope and the exact fixture, motion/policy semantics and implementation stack already have owner Implementation Go.
- PR #1 architecture, PR #2 UX and A/B/C are merged; corrective integration PR #12 brought the complete delivery into `main` at `91d2981`. Preserve the verified M1 runtime baseline.
- Current work: revise [S2 contract and research roadmap](docs/S2_ARCHITECTURE_CONTRACT.md) per [owner direction on PR #14](https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab/pull/14#issuecomment-6731196844). S2 is 100 tasks × 10 seeds × 2 policies with fixed return-to-source; durable specification/results/digests and backend deterministic re-simulation with transient animation traces. Preserve M1 storage/replay. Owner authorized plan updates and Issue creation if no decision is blocked; no runtime implementation, generic framework, new return strategies or automatic merge in this revision. Incorporate main including PR #13 without restoring retired Issue drafts.
- **Codex executes**, provides evidence and revisions; **ChatGPT reviews**; **the owner decides acceptance and Merge**. Never merge automatically or claim M1 accepted.
- Child Issues: A #5, B #6, C #7. Tracking #3 stays open until all runtime evidence and deliveries are accepted.
- A starts from approved `main`; B builds on tested A; C on tested A/B. Preserve reviewed UX baseline `b6d3bdb`; material UX changes require Review.
- Do not infer runtime acceptance from design approval. Avoid asserting GitHub APPROVE when author and reviewer share one identity; use a clearly identified review COMMENT. Codex self-checks do not substitute for ChatGPT Review.

## Implementation boundaries

One domain writer owns state/custody. A owns the single-trial runner, per-run metrics and versioned evidence; B reads those artifacts and owns real 3D plus the thin trial/artifact bridge; C invokes A for evaluation and reuses B for replay. Never recreate policies, timing, legality or simulated state in the frontend, or build a second runner for evaluation.

M1 requires C1–C9 across A/B/C. Preserve approved fixture/model/policy IDs, fresh trials, typed failures and immutable evidence. M1 retains its single-retrieval semantics. S2 proposes persistent retrieval/return under its separate experiment contract; it is not implemented by the design review. No surface staging, service-time model, multiple robots, prediction, agent control, databases, infrastructure or generic plugin frameworks without explicit scope approval.

## Research documentation baseline

Maintain only current specifications, delivery contracts and necessary architectural decisions with their rationale. Update the current text when decisions change; remove superseded briefs, discussion summaries and obsolete instructions instead of keeping historical sections or banners. Git commits retain history. Temporary Issue drafts belong on GitHub Issues; do not retain duplicate drafts under `docs/issues`. Link to the GitHub Issue from current specifications and handoffs; Git history preserves deleted local drafts. Add an ADR only when an enduring decision and its tradeoff need a separate record; do not create an ADR for every discussion or routine implementation choice.

## Intellectual-property boundary

This is an independently developed personal research project. Never import or translate former-employer code, confidential documents, diagrams, proprietary API designs, customer inputs or unpublished metrics. Historical audits and sanitized-but-unapproved reports in adjacent folders are not implementation sources. Use public problem definitions and original synthetic scenarios; external code/data reuse requires licensing and attribution.

## Review artifacts

Keep editable Mermaid diagrams in Markdown and original text-based SVG concepts clearly labeled **Concept / Not Implemented**. Implementation PRs provide actual commands, pinned dependencies/commit/fixture, test results, success/failure artifacts and limitations. B/C also provide real running 3D screenshots/GIFs and plain-text trace evidence; concept images and analytical oracles do not prove runtime behavior. Preserve critical evidence in readable text for reviewers who cannot access private image binaries.
