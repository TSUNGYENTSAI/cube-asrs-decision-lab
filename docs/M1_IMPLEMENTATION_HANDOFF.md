# M1 runtime handoff

M1's independent-trial runtime remains available through the existing API and CLI. The browser now provides the [paired persistent-task workspace](COMPARISON_WORKSPACE.md); [README](../README.md) contains the current startup and interaction instructions.

## Runtime boundaries

- Domain and runtime own custody, legal actions, claims and phase timing. The HTTP bridge calls the same headless runner.
- Each M1 target/policy trial starts from a fresh fixture. A successful trial ends on target release at the workstation; it does not include S2 return.
- The M1 evaluator runs all 27 targets under both policies and retains all 54 slots, valid-pair denominators and failure reasons.
- M1 results retain their original versioned artifact format. The current browser consumes S2 compact results and transient backend-verified traces instead.

[Technical specification](TOP_ACCESS_ARCHITECTURE_PROPOSAL_V0.md) and [artifact contract](RUN_ARTIFACT_V1.md) define the runtime semantics. [S2 contract](S2_ARCHITECTURE_CONTRACT.md) defines persistent trajectories and their separate comparison units.

## Headless usage

```bash
uv run asrs --target B00 --policy nearest_stack_v1
uv run asrs --target B00 --policy emptiest_stack_v1
uv run asrs --evaluate
```

The fixed-fixture B00 oracle is 55 s for Nearest and 67 s for Emptiest. It is a single-target M1 result, not the cost of an S2 retrieval/return task and not a general policy ranking.

## Recorded implementation evidence

[A](../evidence/A_RESULTS.md), [B](../evidence/B_RESULTS.md), [C](../evidence/C_RESULTS.md) and [main integration](../evidence/MAIN_INTEGRATION.md) retain the original runtime and browser observations at their recorded commits. Their old browser controls are superseded by the current workspace. Do not treat their screenshots or browser counts as verification of the current interface.
