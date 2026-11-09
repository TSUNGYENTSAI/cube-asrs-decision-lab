# Codex collaboration guide

## Current interface

The owner wants one comparison: the same 1–100 ordered requests run under Nearest and Emptiest from a single action. Show total costs, both cumulative curves, per-task paired costs and selected-task breakdown. Keep the original blue three-column layout, fit desktop viewport height and open 3D only on demand for the selected task. Do not restore separate milestone modes or a large default 3D scene.

[Current workspace specification](docs/COMPARISON_WORKSPACE.md) is the interface source of truth. [README](README.md) documents startup, remote access and the reading flow. Keep this a small personal case; do not add plugin frameworks, database services, job queues, broad test platforms or recovery infrastructure. S2.5 remains planning only.

## Simulation boundaries

Reuse the existing runner and paired evaluator; never recreate policies, timing, legality or custody in the frontend. [M1 technical specification](docs/TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md), [M1 artifact contract](docs/RUN_ARTIFACT_V1.md) and [S2 contract](docs/S2_ARCHITECTURE_CONTRACT.md) define the simulation semantics.

M1 uses independent single-retrieval trials. S2 uses persistent retrieval/return trajectories and compact saved results. Preserve both runtime APIs, CLI and data formats. In S2, tasks are correlated observations inside a trajectory; missing results are not zero costs and incomplete pairs cannot support an overall winner. Use backend-verified traces for 3D, with the selected task's exact start/end boundaries.

## Delivery and documentation

Keep only current specifications and necessary technical contracts. Update or remove superseded UI instructions instead of stacking historical proposals; Git retains history. Existing reports under `evidence/` describe the runs and commits they recorded, not current browser acceptance. Write temporary review output under ignored build/test directories or `/tmp`.

Run checks appropriate to the change. Keep browser coverage focused on the current usable workflow. Do not automatically merge or claim owner acceptance; the owner decides acceptance and Merge.

## Intellectual-property boundary

This is an independently developed personal research project. Never import former-employer code, confidential documents, proprietary API designs, customer inputs or unpublished metrics. Use public problem definitions and original synthetic scenarios; external code/data reuse requires licensing and attribution.
