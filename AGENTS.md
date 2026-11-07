# Codex collaboration guide

## Start here

Read [docs/CODEX_DESIGN_BRIEF.md](docs/CODEX_DESIGN_BRIEF.md) before proposing an architecture or breaking down the initial milestones. That document records user intent, the intended learning outcomes, the initial visual-first sequence and non-goals. It is a **design input**, not an approved implementation plan.

## Working agreement

- **Proposal stage:** Inspect repo and public references. Create **one docs-only design branch and Draft PR** containing technical design, stages, a first implementation Issue draft, diagrams and any original visual concepts. **No implementation code, implementation Issues, executable prototypes, or merges** without explicit owner Go. A documentation Draft PR is a review artifact, not implementation authorization.
- **Review handoff:** Keep the proposal, revised diagrams, and issue draft on the Draft PR branch. Read and answer GitHub PR comments; update the same branch for each review cycle. The owner can ask ChatGPT to review the latest PR without copying the proposal into chat. Do not assume ChatGPT or Codex receives automatic notifications or works asynchronously.
- **Approved implementation stage:** After owner Go, merge the approved design documents (with the owner's decision), create implementation Issue(s), and implement in **separate PR(s)**. The owner makes product decisions and authorizes Merge; ChatGPT performs architecture and evidence review.
- **Do not assume proposals are approved merely because they appear in the repo.** Clearly label design decisions as proposed/approved/superseded. Avoid asserting GitHub APPROVE when the PR author and connected GitHub reviewer share one identity; use a clearly marked review COMMENT and request explicit owner Go.
- Prioritize the smallest end-to-end feature that demonstrably works; frontend movement must reflect genuine simulation state/events, not cosmetic animation. Multi-robot motion should have explicit conflict semantics. Keep algorithms replaceable and experiments reproducible.
- Do not add future prediction, agent control, elaborate 3D motion, databases, infrastructure, or generic plugin frameworks without evidence and explicit scope approval.

## Intellectual-property boundary

This is an independently developed personal research project. **Never import or translate former employer code, confidential documents, diagrams, proprietary API designs, customer inputs or unpublished metrics**, including in this private repository. Use publicly available problem definitions and original synthetic scenarios. Any external code/data reuse must satisfy licensing and attribution requirements.

## Design artifact conventions

- Use editable Mermaid for architecture/sequence diagrams in Markdown and/or original text-based SVG for visual concepts. Draft UI pictures must say **Concept / Not Implemented**.
- For implementation PRs, attach actual screenshots/GIFs from running software; include reproduction steps, simulation input and a plain-text summary. Private GitHub image binaries may not be directly visually accessible to every connected reviewer; keep critical reasoning in reviewable Markdown/SVG.
- Do not copy diagrams or screens from past employer artifacts.

## Review artifacts

Summarize: what changed, how to run, invariants/tests, reproducibility metadata, evidence supporting claims, failure modes, and what remains unverified. When asked for draft-only work, **do not implement**.
