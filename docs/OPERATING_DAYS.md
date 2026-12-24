# Operating days: order release, sequencing and return placement

Persistent Tasks fixes the order of requests and returns every target to its source stack.
That contract is unchanged. `simulation/operations.py` adds a second lifecycle for studies
that ask how the operating model changes the optimization problem. Both use the same `World`,
`Executor` and motion times.

## Contract

- Input: a scenario, a list of `{bin, release_ms}` in release order, and a policy.
- One robot serves one order at a time. An order is **delivered** at workstation Release and
  **finished** after the target is stored and the gripper is retracted. Orders are never
  interrupted. With nothing released, the robot waits where it is.
- The policy makes three decisions through `strategies/operations.py`:

| Method | Decision | Checked by |
| --- | --- | --- |
| `next_order(view)` | which visible waiting order to serve | lifecycle |
| `relocate(view, source, target)` | stack for the blocker on top of the source | `World` |
| `place(view, source, target)` | stack for the target at the workstation | `World` |

- A view holds the stacks, the robot stack, the clock, the visible waiting orders and the
  bins requested so far. It is detached and never contains an unreleased order.
- `visible=n` limits knowledge to the oldest `n` released orders **including the one being
  served**. With `visible=1` nothing about the next order is known.
- An illegal choice or any abnormal stop raises; partial days are not returned.
- With first-in-first-out, a relocation rule and return-to-source, every finish time equals
  Persistent Tasks. A test enforces this for three occupancies and two rules.

`simulation/motion.py` holds closed-form seconds for policies that compare options. The
executor stays the authority on time; tests require both to agree.

## What the model leaves out

One robot and one workstation, so no congestion, assignment or handover. Workstation service
takes no time. Repeated requests for one bin are stored and fetched again; a real system
would serve them together. No multi-line orders, replenishment, deadlines, or tidying of the
inventory while idle. Results must not be extended to those cases.

## Studies

Protocol, configurations and results: [operating-mode studies](../experiments/operations/PROTOCOL.md).

```bash
uv run --locked --extra neural python -m asrs.interfaces.operations \
  --config experiments/operations/operating_modes.json --workers 8
```

Outputs go to `artifacts/operations/<study>/<run id>/`: `config.json` with source digests,
`rows.json` with one row per policy and day, and `report.json` with paired summaries.
`experiments/operations_traces.py` re-runs a representative day with motion intervals,
requires the same digest as the study, and rebuilds the inventory from the motion alone.

## Watch a day

Start the workbench and open `/operations.html`. It plays one or two exported runs on a
shared clock. The backend rebuilds custody from motion alone and compares the end with the
recorded result; the page checks the digest and refuses to play a run that differs. The
address keeps the case, runs and time (`?case=batch-day&left=baseline&right=both&t=1200`),
so it can point at one shot.

`scripts/export-video-data.py` packs the finished studies, these runs and a static build of
the page for use on another computer. Contents: [video data](../experiments/operations/VIDEO_DATA.md).
