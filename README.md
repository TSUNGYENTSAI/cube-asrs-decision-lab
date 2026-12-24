# Cube-ASRS Decision Lab

**A simulated cube storage, built to find out which decisions are worth optimizing, and what is worth learning.**

In a cube storage, boxes stand in stacks and a robot reaches them from above. If the
ordered box is not on top, the boxes above it have to move first. This lab runs one
robot through simulated days of orders and compares rules, a planner and neural
networks on the same days.

<p align="center">
  <img src="docs/assets/same-robot-same-orders.gif" width="100%" alt="Two simulations side by side with the same robot and the same orders. With conventional rules more than 20 orders are waiting, with the planner one or two.">
</p>

The same robot and the same orders, on one busy day. On the left it follows
conventional rules, on the right a planner decides.

<p align="center">
  <a href="https://youtu.be/jPzxU3OJ9BI"><img src="docs/assets/film.png" width="100%" alt="The film: What Should an Automated Warehouse Optimize? Opens on YouTube."></a>
</p>

**[Watch the film](https://youtu.be/jPzxU3OJ9BI)** (5:16, English): what to optimize
for, which decisions are worth it, and where learning helps. The
[44-second short](https://youtube.com/shorts/ENf-IQzRSY8) shows the three decisions.

## Three decisions

<p align="center">
  <img src="docs/assets/three-decisions.png" width="100%" alt="Relocation: where does the box on top go? Scheduling: which order comes next? Return placement: where does the box go back?">
</p>

The conventional rules are the starting point of every comparison: first come, first
served; the box on top goes to the nearest stack; a box goes back to its old place.

## What I found

All of this is simulation: one robot, one workstation, 27 boxes in nine stacks. Times
are means over 100 simulated days with 100 synthetic orders each.

**Two decisions give almost all the gain.** Time for 100 orders, when all of them are
known in advance:

| What the planner decides | Minutes |
| --- | ---: |
| Nothing (conventional rules) | 74 |
| Relocation | 68 |
| Return placement | 64 |
| Scheduling | 51 |
| Scheduling and return placement | 41 |
| All three | 41 |

Two one-line rules, quickest order first and back to the quickest place, already get
to 46. Orders for the same box are not merged, which makes the gain larger; with 27
different boxes, each ordered once, the time still drops from 21 to 15 minutes.

**The rest depends on the question, so each answer has its own conditions:**

| Question | Answer | Holds when |
| --- | --- | --- |
| When does optimizing pay off? | When orders pile up. On the busiest days the average wait drops from 9.1 to 2.8 minutes, on quiet days only from 55 to 50 seconds. | orders arrive during the day, and the robot knows only those |
| Is a better relocation rule worth it? | Hardly. The nearest stack is 0.2% slower than the exact optimum. None of 60 networks trained with DQN or PPO beats it. | relocation is the only decision, every box is equally likely, the next orders are unknown |
| Does a forecast help? | Yes, if there is a pattern: 51 instead of 64 minutes. Counting past orders does as well as a neural network. | six popular boxes get 80% of the orders, and the robot knows only the current one |
| And an old forecast? | It is worse than none: 70 minutes. | the same, but the popular boxes have changed |

Why DQN and PPO fall short is still open. The size of the network is not the reason:
taught the best answers directly, the same network comes within two seconds of the
optimum.

The [study report](experiments/operations/REPORT.md) (in Chinese) has the full
tables with standard errors. The [protocol](experiments/operations/PROTOCOL.md) says what
was fixed before the runs and what was changed afterwards.

## How it works

- **The simulator decides what is possible and how long it takes.** It is written in
  Python with salabim. A strategy only picks among legal moves, and never sees an order
  that has not arrived.
- **The planner tries its options in simulation** and takes the best one. Orders it
  does not know yet are sampled, either with every box equally likely or from a forecast.
- **Every comparison is paired:** same boxes, same orders, same arrival times.
- **A replay is checked before it plays.** The backend rebuilds the inventory from the
  robot's motions alone, and refuses a run that does not match its recorded result.

[Operating days](docs/OPERATING_DAYS.md) describes the model and what it leaves out,
[code structure](docs/CODE_STRUCTURE.md) where everything is.

## Try it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Node.js 22.12
or newer. The first start downloads the packages, PyTorch among them.

```bash
git clone https://github.com/TSUNGYENTSAI/cube-asrs-decision-lab.git
cd cube-asrs-decision-lab

# record two short examples; recorded runs are not part of the repository
uv run --locked --extra neural python -c "
from asrs.experiments.operations_traces import export_moment, export_sequence_moment
export_moment('artifacts/operations/traces', split='test', index=1015, order=13)
export_sequence_moment('artifacts/operations/traces', split='test', index=1036, order=25)"

./scripts/start-review.sh
```

- **<http://localhost:5173/operations.html>** plays the two examples in 3D, side by side:
  one box returned to another place, and two orders swapped.
- **<http://localhost:5173>** is the workbench. It compares the relocation rules on the
  same orders and shows where a difference comes from
  ([how to read it](docs/COMPARISON_WORKSPACE.md)).

Both pages are in Chinese. The development server listens on all network interfaces and
has no login, so start it only in a network you trust.

### Run the studies

```bash
# batch and online operation: 5 conditions, 7 policies, 100 days each, so 3,500 simulated days
uv run --locked --extra neural python -m asrs.interfaces.operations \
  --config experiments/operations/operating_modes.json --workers 8

# relocation rules without the browser
uv run asrs --persistent --seed 0 --tasks 100 --policy nearest_stack_v1
```

Results go to `artifacts/`, which is not in version control. The
[experiment index](experiments/README.md) lists every study with its settings, from
behavior cloning to DQN, PPO and the forecasts.

### Run the checks

```bash
uv run --locked --extra dev --extra web --extra neural pytest -q
npm run build --prefix web
(cd web && npx playwright install chromium)   # once
npm test --prefix web
```

## Limits

- It is a simulation with synthetic orders and fixed motion times, not a real warehouse.
- There is one robot and one workstation: no traffic, no handover, no waiting for people.
- Several robots, real orders, deadlines and replenishment were not tested.
- The planner is not proven to be optimal. A better one could save more.

## Documentation

In English:

- [Operating days](docs/OPERATING_DAYS.md): order release, scheduling and return placement
- [Code structure](docs/CODE_STRUCTURE.md) and [training environment](docs/TRAINING_ENVIRONMENT.md)
- [Behavior cloning](docs/NEURAL_EXPERIMENTS.md) and the [controlled study](docs/CONTROLLED_STUDY.md)
- Contracts: [persistent tasks](docs/PERSISTENT_TASKS.md), [independent artifact](docs/INDEPENDENT_ARTIFACT.md)
- Background: [optimization questions](docs/research/OPTIMIZATION_RESEARCH_CATALOG.md),
  [neural decision models](docs/research/NEURAL_DECISION_MODEL_RESEARCH.md),
  [platform principles](docs/research/EXPERIMENT_FIRST_PLATFORM_PRINCIPLES.md)
- [Dependency notices](docs/DEPENDENCIES.md)

In Chinese:

- [Study report](experiments/operations/REPORT.md), [protocol](experiments/operations/PROTOCOL.md),
  [experiment index](experiments/README.md) and [research log](experiments/RESEARCH_LOG.md)
- Relocation studies with [DQN](experiments/neural/DQN_CURRENT_STATE.md) and [PPO](experiments/neural/PPO_CURRENT_STATE.md)
- Learning notes on [DQN](docs/learning/DQN.md) and [PPO](docs/learning/PPO.md)
- [Workbench](docs/COMPARISON_WORKSPACE.md) and [independent retrieval](docs/INDEPENDENT_RETRIEVAL.md)

## Who made it

The direction is mine, and the code was written together with Claude. The scenarios, the
geometry and the timing are made up for this project. It contains no code, confidential
material, customer data or performance figures of a former employer.

## License

[MIT](LICENSE). The packages it uses keep their own licenses, see
[dependency notices](docs/DEPENDENCIES.md).
