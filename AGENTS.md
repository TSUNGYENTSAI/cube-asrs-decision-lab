# Codex collaboration guide

## Current interface

The long-term direction is an Experiment Workbench supporting distinct experiment semantics, saved definitions and later Scenario / Factor / Treatment comparisons. The current MVP offers Independent Retrieval and Persistent Tasks in one workspace; Nearest/Emptiest, 1–500 tasks and 1–10 seeds are currently implemented controls, not permanent product boundaries. Do not claim complete Phase A or remove a mode by treating S2 Tasks=1 as M1.

Keep the blue three-column layout, comparison-first analysis, viewport fit and on-demand 3D. M1 compares independent target retrievals ending at WS Release; S2 compares complete trajectories with return and final retract. Multi-seed results start at Study Overview, then selected trajectory and task diagnostics. A task is not an independent statistical replicate.

[Current MVP specification](docs/COMPARISON_WORKSPACE.md) and [README](README.md) describe implemented behavior. Keep this a small personal case; do not add generic plugin frameworks, databases, job queues or broad test platforms. Extend the existing workflow gradually; S2.5 factors are authorized: reuse the existing paired evaluator and Workbench; review the controlled evidence before S3.

## Simulation boundaries

Reuse the existing runner and paired evaluator; never recreate policies, timing, legality or custody in the frontend. [M1 technical specification](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md), [M1 artifact contract](docs/RUN_ARTIFACT_V1.md) and [S2 contract](docs/S2_ARCHITECTURE_CONTRACT.md) define the simulation semantics.

M1 uses independent single-retrieval trials. S2 uses persistent retrieval/return trajectories and compact saved results. Keep mode-specific runtime APIs, CLI and native data formats; do not add backward compatibility for obsolete frontend URLs or archived data. In S2, tasks are correlated observations inside a trajectory; missing results are not zero costs and incomplete pairs cannot support an overall winner. Use backend-verified traces for 3D, with the selected task's exact start/end boundaries.

## Delivery and documentation

Keep only current specifications and necessary technical contracts. Update or remove superseded UI instructions instead of stacking historical proposals; Git retains history. Remove obsolete review reports, screenshots and archived run data; current checks generate their own native fixtures. Write temporary review output under ignored build/test directories or `/tmp`.

Run checks appropriate to the change. Keep focused high-value browser coverage for both modes, current saved-result references, partial results and rejected replay, along with the paired reading workflow. Do not automatically merge or claim owner acceptance; the owner decides acceptance and Merge.

## Intellectual-property boundary

This is an independently developed personal research project. Never import former-employer code, confidential documents, proprietary API designs, customer inputs or unpublished metrics. Use public problem definitions and original synthetic scenarios; external code/data reuse requires licensing and attribution.
