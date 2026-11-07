# Codex collaboration guide

## Start here

Read [docs/CODEX_DESIGN_BRIEF.md](docs/CODEX_DESIGN_BRIEF.md) before proposing an architecture or breaking down the initial milestones. That document records user intent, the intended learning outcomes, the initial visual-first sequence and non-goals. It is a **design input**, not an approved implementation plan.

## Working agreement

- **Proposal stage:** Inspect repo and public references; return a technical design + staged milestone breakdown + draft GitHub Issue(s) for human review. **Do not create Issues, code, branches or PRs** until the owner explicitly gives Go.
- **Approved implementation stage:** Work within the approved Issue scope, use a PR, verify tests and evidence, explain trade-offs and known limitations. The owner makes product decisions and approves Merge; ChatGPT performs architecture and evidence review.
- **Do not assume proposals are approved merely because they appear in the repo.** Clearly label design decisions as proposed/approved/superseded.
- Prioritize the smallest end-to-end feature that demonstrably works; frontend movement must reflect genuine simulation state/events, not cosmetic animation. Multi-robot motion should have explicit conflict semantics. Keep algorithms replaceable and experiments reproducible.
- Do not add future prediction, agent control, elaborate 3D motion, databases, infrastructure, or generic plugin frameworks without evidence and explicit scope approval.

## Intellectual-property boundary

This is an independently developed personal research project. **Never import or translate former employer code, confidential documents, diagrams, proprietary API designs, customer inputs or unpublished metrics**, including in this private repository. Use publicly available problem definitions and original synthetic scenarios. Any external code/data reuse must satisfy licensing and attribution requirements.

## Review artifacts

Summarize: what changed, how to run, invariants/tests, reproducibility metadata, evidence supporting claims, failure modes, and what remains unverified. When asked for draft-only work, **do not implement**.
