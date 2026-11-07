# Codex collaboration guide

## Start here

Read [M1 architecture](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) and [Engineering Handoff](docs/M1_IMPLEMENTATION_HANDOFF.md). The architecture is the current technical specification; handoff/Issue drafts allocate work without redefining it.

## Current authorization and responsibilities

- M1 scope and the exact fixture, motion/policy semantics and implementation stack already have owner Implementation Go.
- Current work is **Phase 0 Engineering Handoff** on the existing Draft PR #1: simplify docs, update Tracking Issue #3 and prepare A/B/C Issue drafts. Do not start Domain implementation during this phase.
- **Codex executes**, provides evidence and revises the same PR; **ChatGPT reviews** architecture, Issue drafts, UI/UX and implementation evidence; **the owner makes final product and Merge decisions**. Do not assume automatic notifications or asynchronous review.
- Review A/B/C drafts together before creating Issues. After that review and owner-authorized PR #1 merge, create the three Issues and link them from #3. Within the approved M1 scope, no separate owner approval per Issue is required.
- Deliver A Domain/DES → B 3D/Replay → C Experiment/UX Integration in **three separate PRs**. A starts from `main` containing the approved design; B builds on merged A, C on merged A/B. Each PR has independent evidence and closes its own Issue. Keep #3 open until the complete M1 is accepted.
- PR #2 at `b6d3bdb` has completed M1 alignment and UI/UX scope Review with no blocking design changes. Preserve the reviewed baseline for B; material UX changes require Review. It does not block A. Any merge, including design or implementation PRs, still requires explicit owner authorization.
- Do not infer runtime acceptance from design approval. Avoid asserting GitHub APPROVE when author and reviewer share one identity; use a clearly identified review COMMENT. Codex self-checks do not substitute for ChatGPT Review.

## Implementation boundaries

One domain writer owns state/custody. A owns the single-trial runner, per-run metrics and versioned evidence; B reads those artifacts and owns real 3D plus the thin trial/artifact bridge; C invokes A for evaluation and reuses B for replay. Never recreate policies, timing, legality or simulated state in the frontend, or build a second runner for evaluation.

M1 requires C1–C9 across A/B/C. Preserve approved fixture/model/policy IDs, fresh trials, typed failures and immutable evidence. No surface staging, service/return, continuous throughput, multiple robots, prediction, agent control, databases, infrastructure or generic plugin frameworks without explicit scope approval.

## Research documentation baseline

Maintain only current specifications, delivery contracts and necessary architectural decisions with their rationale. Update the current text when decisions change; remove superseded briefs, discussion summaries and obsolete instructions instead of keeping historical sections or banners. Git commits retain history. Add an ADR only when an enduring decision and its tradeoff need a separate record; do not create an ADR for every discussion or routine implementation choice.

## Intellectual-property boundary

This is an independently developed personal research project. Never import or translate former-employer code, confidential documents, diagrams, proprietary API designs, customer inputs or unpublished metrics. Historical audits and sanitized-but-unapproved reports in adjacent folders are not implementation sources. Use public problem definitions and original synthetic scenarios; external code/data reuse requires licensing and attribution.

## Review artifacts

Keep editable Mermaid diagrams in Markdown and original text-based SVG concepts clearly labeled **Concept / Not Implemented**. Implementation PRs provide actual commands, pinned dependencies/commit/fixture, test results, success/failure artifacts and limitations. B/C also provide real running 3D screenshots/GIFs and plain-text trace evidence; concept images and analytical oracles do not prove runtime behavior. Preserve critical evidence in readable text for reviewers who cannot access private image binaries.
