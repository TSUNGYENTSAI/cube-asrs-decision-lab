# Codex collaboration guide

## Current interface

The long-term direction is an Experiment Workbench supporting distinct experiment semantics, saved definitions and later Scenario / Factor / Treatment comparisons. The current MVP offers Independent Retrieval and Persistent Tasks in one workspace; Nearest/Emptiest/Random, 1–500 tasks and 1–10 seeds are currently implemented controls, not permanent product boundaries. Keep both modes and their distinct completion semantics.

Keep the blue three-column layout, comparison-first analysis, viewport fit and on-demand 3D. Independent Retrieval compares independent target retrievals ending at WS Release; Persistent Tasks compares complete trajectories with return and final retract. Multi-seed results start at Study Overview, then selected trajectory and task diagnostics. A task is not an independent statistical replicate.

[Current MVP specification](docs/COMPARISON_WORKSPACE.md) and [README](README.md) describe implemented behavior. Keep this a small personal case; do not add generic plugin frameworks, databases, job queues or broad test platforms. Extend the existing workflow gradually; Controlled sensitivity study factors are authorized: reuse the existing paired evaluator and Workbench; review fresh controlled evidence before adding alternative return strategies.

## Simulation boundaries

Reuse the existing runner and paired evaluator; never recreate policies, timing, legality or custody in the frontend. [Independent Retrieval technical specification](docs/INDEPENDENT_RETRIEVAL.md), [Independent Retrieval artifact contract](docs/INDEPENDENT_ARTIFACT.md) and [Persistent Tasks contract](docs/PERSISTENT_TASKS.md) define the simulation semantics.

Independent Retrieval uses independent single-retrieval trials. Persistent Tasks uses persistent retrieval/return trajectories and compact saved results. Keep mode-specific runtime APIs, CLI and native data formats; do not add backward compatibility for obsolete frontend URLs or archived data. In Persistent Tasks, tasks are correlated observations inside a trajectory; missing results are not zero costs and incomplete pairs cannot support an overall winner. Use backend-verified traces for 3D, with the selected task's exact start/end boundaries.

## Delivery and documentation

Keep only current specifications and necessary technical contracts. Update or remove superseded UI instructions instead of stacking historical proposals; Git retains history. Remove obsolete review reports, screenshots and archived run data; current checks generate their own native fixtures. Write temporary review output under ignored build/test directories or `/tmp`.

Run checks appropriate to the change. Keep focused high-value browser coverage for both modes, current saved-result references, partial results and rejected replay, along with the paired reading workflow. Do not automatically merge or claim owner acceptance; the owner decides acceptance and Merge.

## Intellectual-property boundary

This is an independently developed personal research project. Never import former-employer code, confidential documents, proprietary API designs, customer inputs or unpublished metrics. Use public problem definitions and original synthetic scenarios; external code/data reuse requires licensing and attribution.

## Source organization

Use functional names, not development-stage codes. `simulation/` owns physical state and lifecycle; `experiments/` owns scenarios and comparisons; `training/` owns step episodes; `strategies/` owns relocation/return contracts and algorithms; `inference/` holds NN architecture and frozen model execution; `interfaces/` owns CLI/HTTP transport. NN inference must not depend on training loops or receive private future workloads. See [Code structure](docs/CODE_STRUCTURE.md). No legacy aliases or data migration layer is required. Keep generated evidence under ignored `artifacts/`, not in documentation.

Keep strategies easy to read: explicit Nearest, Emptiest and Random classes, a string policy ID and one context-to-destination call. Use standard seeded RNGs. Do not add policy fingerprints, source-file scanning or a second policy invocation to authenticate actions. Keep physical legality checks in the simulator and data-integrity checks at the artifact boundary.

Apply the same readability standard throughout: format multi-line Python/TypeScript, use explicit branches instead of nested conditional expressions, and name shared physical rules directly. Avoid forwarding-only abstractions. Keep experiment pairing independent of execution order and derive report labels/counts from saved plans.

## Research stages and dependency direction

Keep shared scenario generation/provenance in `src/asrs/scenarios/`, independent of study execution.
Runtime, training, inference and strategy modules must not import `asrs.experiments`.
Raw context serialization belongs in `training/records.py`; collection/splits and study execution
belong in `experiments/`. Notebook cells explain and inspect studies; keep training, cache and
checkpoint orchestration in Python modules. Experimental encoders/models may stay beside their study
until formal inference/checkpoint support is needed.

Update `experiments/README.md` and `experiments/RESEARCH_LOG.md` for each research stage, with question,
controls, budget, evidence path, observations and limitations. Keep executable settings in that tree,
raw experiment outputs under ignored `artifacts/`, and notebook HTML exports in
`../generated/` outside this repository. Keep notebook cell outputs out of Git. Current compact
stage records are intentional; do not replace them with generated historical result bundles.
When Context expands, update the explicit record codec and tests, keep encoder information choices
explicit, and version incompatible contracts. Never relabel cached results as fresh evidence.
