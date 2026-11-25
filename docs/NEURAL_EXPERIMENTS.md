# Neural decision experiments

This is a small reproducible research path, reusing the persistent ASRS simulator.
Observation representation, model and training method have separate responsibilities.
The first supported combination is Distance V0 + Tiny MLP + Nearest behavior
cloning. It checks whether the training/inference path can reproduce a known rule;
it does not teach long-horizon optimization.

## Start

From the repository root, install the optional neural research dependencies:

```bash
uv sync --locked --extra neural --extra dev --extra web --extra notebook
```

Dependencies use PyPI, including CUDA-enabled torch wheels on Linux x86-64.
Training automatically selects CUDA when available and otherwise uses CPU.
Ordinary simulator and Workbench commands do not import torch. If `/tmp` has
little free space, set `TMPDIR` to an existing directory on a larger filesystem
before installing the CUDA packages.

Run the complete first experiment:

```bash
uv run --locked --extra neural asrs-neural run \
  --config experiments/neural/distance_bc.json \
  --dataset artifacts/neural/datasets/nearest.json \
  --output artifacts/neural
```

The JSON output reports the dataset digest/coverage, new run directory, offline
agreement and closed-loop paired results. Collection reuses an existing dataset
only when its validated collection config matches exactly. Otherwise use a new
path; datasets and published results are never overwritten.

For model/hyperparameter experiments, separate collection, training and final test:

```bash
uv run --locked --extra neural asrs-neural collect \
  --config experiments/neural/distance_bc.json \
  --dataset artifacts/neural/datasets/nearest.json

uv run --locked --extra neural asrs-neural train \
  --config experiments/neural/distance_bc.json \
  --dataset artifacts/neural/datasets/nearest.json \
  --output artifacts/neural

uv run --locked --extra neural asrs-neural evaluate \
  --run artifacts/neural/runs/REPLACE_WITH_RUN_ID \
  --dataset artifacts/neural/datasets/nearest.json
```

Copy the config and change one research variable at a time. Training never reads
test labels for model selection. Compare validation curves across configurations
and training seeds, choose a setting, then evaluate the selected run on test.
The convenience `run` command evaluates test immediately, so use it for a fixed
sanity-check experiment rather than repeatedly selecting settings on test scores.

## First model architecture comparison

Open [the model comparison notebook](../notebooks/model_comparison.ipynb) in VS Code
with the project's Python kernel. It either loads matching comparison artifacts
or runs the three baseline models on the same raw dataset. Set `FORCE_RERUN=True` to make a
fresh comparison. Cached comparisons must match the current training device;
CPU comparisons are not reused when CUDA is available. The notebook displays
the selected device, GPU name and cached source metadata.
The notebook contains the mathematical fixed rule, parameter counts, learning
curves, learned/fixed linear weight and bias plots, a per-action masked-logit
inspection, and closed-loop comparisons. Runtime figures and results remain under
ignored `artifacts/neural/`; the checked-in notebook contains no saved outputs.

The notebook adds a fourth row for a longer Linear run, controlled by
`LINEAR_LONG_EPOCHS` (default 2,000). It reuses the three baseline runs and trains
only this extra Linear from the same initialization and shuffled batch sequence;
only its epoch budget changes. `FORCE_LINEAR_RERUN=True` reruns only the extra
Linear; `FORCE_RERUN=True` reruns the baseline and extra run. Cache matching
includes the baseline reference and longer budget. Tables, learning curves,
weight plots, action inspection and closed-loop comparisons distinguish both
Linear budgets. The learning-curve x axis is linear through the baseline budget
and logarithmic beyond it. The longer run still selects its checkpoint using
validation CE. Because the earlier test has already been inspected, this is an
exploratory follow-up, not a new untouched test result.

The baseline three-model comparison can run headlessly:

```bash
uv run --locked --extra neural asrs-neural compare \
  --config experiments/neural/distance_bc.json \
  --dataset artifacts/neural/datasets/nearest.json \
  --output artifacts/neural
```

This bounded comparison substitutes exactly three model configs: handcrafted
linear, learned linear and Tiny MLP with hidden dimension 32. Every other setting,
the dataset digest, action mapping and legal mask remain the same. Both learned
models use the same full epoch budget; the fixed reference does not train.
All three training/validation runs finish before any test evaluation begins.
Each model keeps its ordinary run/checkpoint/evaluation artifacts, with a manifest
at `comparisons/<comparison-id>/comparison.json` referencing the three runs.

The first epoch with validation agreement 100% is descriptive: it is not early
stopping, does not guarantee agreement remains perfect, and is not a test-selected
threshold. Cross-entropy also depends on logit scale, so a perfect fixed ordering
need not have the smallest CE. A learned linear model missing the target within
a finite budget does not prove insufficient expressive capacity: the fixed linear
reference is already a constructive counterexample. This one-seed comparison does
not establish that larger models converge faster in general. Closed-loop cost
improvements, if any, are incidental outcomes under the BC objective, not evidence
that the model learned long-horizon optimization.

## Configuration and supported contracts

The example config explicitly selects `observation`, `model`, `training`, `teacher`
and dataset generation/stopping settings. Unknown settings and unsupported choices
are rejected before collection/training. Currently supported:

- `distance_v0`: named tensor `distances`, shape `(9,)`, float32, values divided by
  the fixed maximum grid distance 4. Reads `DecisionContext.stack_distances`;
  neither the encoder nor notebook recomputes geometry or legality.
- `handcrafted_linear`: fixed buffers implement `z_i = -36 * x_i - i`, where
  `x_i = raw_distance_i / 4` and `i` is stack rank. A raw-distance gap of one
  outweighs every rank difference. There are 90 fixed coefficients and zero
  trainable parameters; it is evaluated at epoch zero without an optimizer.
- `linear`: a learned `Linear(9, 9)` with 90 trainable parameters.
- `tiny_mlp`: the same named input contract, with configurable positive hidden
  dimension and ReLU. Default `9 → 32 → 9` has 617 trainable parameters.
- `behavior_cloning`: Adam, configurable positive learning rate, epochs, batch
  size and nonnegative training seed. Defaults to CUDA when available, otherwise
  CPU with one torch thread. Models, features, masks and labels use the same
  training device. Checkpoints and frozen evaluation use CPU.
- `nearest_stack_v1`: the existing Nearest teacher, including rank tie-breaking.

`EncodedObservation` carries a dictionary of named tensors plus a separate boolean
legal mask. Batching stacks each named field without flattening or reshaping.
Models declare the input structure they accept. A future token encoder/model can
supply compatible contracts without redefining the BC update or action boundary;
no token encoder, Transformer, history model or general registry is implemented.
New model/encoder choices need explicit implementations and dispatch branches.

Every action tensor uses `DecisionContext.action_ids`, currently S0…S8. The MLP
does not receive the mask as an input. Shared `mask_logits` sets illegal logits
to negative infinity before both cross-entropy and action selection. Inference
uses argmax and returns the corresponding Stack ID. All-false masks and nonfinite
logits are rejected; the simulator normally terminates before supplying a decision
with no legal destination. Distance ties use the teacher's fixed rank order as
labels; the model has to learn this order from examples.

## Raw decision dataset

`asrs-raw-decision-dataset-v1` is a JSON document with a content digest, teacher ID,
collection config and complete episode groups. Each episode retains:

- Split, episode ID, case and scenario-generator provenance/seeds.
- Exact resolved scenario and ordered workload, hashes and stopping rules.
- Terminal outcome/reason and native **environment episode** output for replay.
- Ordered `asrs-raw-decision-v1` records: revision/time, target/blocker/source,
  detached observable state (stacks/bins, robot, workstation, claims, locks,
  active/terminal state), geometry/distances, candidates, action IDs/legal mask,
  episode/decision indices, teacher destination and teacher action index.

The teacher is called once per decision; that action is both label and simulator
input. No encoded observation is persisted as the only source. Training reconstructs
observable `DecisionContext` values from records and applies the chosen encoder.
The full workload is episode provenance for replay; it is never passed into the
encoder or neural strategy. Static capacities remain in the resolved scenario.
The dataset preserves decision order, not every simulator event; it does not
promise reconstruction of arbitrary histories or future history representations.

Splits reuse `scenario_partition`: seed namespaces are disjoint by split and whole
episodes remain together. Cases share seed indices within a split. Different
seeds can still produce equal states; compressed distance inputs certainly repeat.
Do not randomly split rows from the same trajectory across train/validation/test.

The explicit `include_observed` policy keeps all observed legal demonstrations,
including those preceding incomplete episodes. Terminal outcomes are retained;
no failed episode is silently retried or filtered. Zero-decision episodes remain
in the manifest and coverage. Training fails if train or validation has no rows.
Dataset boundaries validate schema/digest, partition/order, action-mask alignment,
labels, input hashes and teacher episode integrity. No strategy is called again
to authenticate a recorded label.

## Training, checkpoints and artifacts

Train and validation tensors are encoded by the same encoder used at inference.
Each epoch uses deterministic shuffled minibatches for the configured training
seed. Metrics include the initial model at epoch zero. Full train and validation
loss/agreement are measured using the same weights after each epoch; train loss
is not an average over minibatches evaluated under changing weights. The lowest
validation cross-entropy, including epoch zero, selects `best.pt`; exact loss ties
retain the earliest epoch. The selected weights are restored before saving. No test
score participates in this choice. Models with no trainable parameters receive one
fixed-reference evaluation at epoch zero and no optimizer or synthetic epochs. Seeds support reproducibility on the recorded
device/software setup; no cross-device or cross-platform bitwise reproducibility
is promised.

```text
artifacts/neural/
  datasets/nearest.json
  runs/<run-id>/
    config.json
    metrics.json
    best.pt
    evaluation.json
    episodes/<episode-id>.teacher.json
    episodes/<episode-id>.model.json
```

`config.json` stores the full experiment config, dataset digest, split coverage,
Python/salabim/torch versions, training device, GPU name, CUDA version, CPU thread
count and Git revision/dirty status.
`metrics.json` stores every epoch's full-split train/validation loss and exact
agreement, trainable-parameter/fixed-coefficient counts, actual optimization epochs,
first observed perfect-validation epoch (null if not reached), and selected epoch. Config is written first; a directory missing a
checkpoint or metrics is an incomplete run, not successful training evidence.

The frozen checkpoint contains the model config and state dictionary, encoder
config, full observation contract (including normalization and action order),
schema and policy ID. Loading validates contracts, weight shapes/dtypes and finite
weights, loads on CPU and disables training/gradients. It does not import trainer
or dataset code. It is an inference checkpoint; optimizer/RNG state for resuming
training is intentionally not implemented. The save/load approach follows
[PyTorch state-dictionary guidance](https://docs.pytorch.org/tutorials/beginner/basics/saveloadrun_tutorial.html).

```python
from asrs.strategies.neural import NeuralStrategy
from asrs.training.environment import run_strategy

strategy = NeuralStrategy("artifacts/neural/runs/REPLACE_WITH_RUN_ID/best.pt")
episode = run_strategy(resolved["scenario"], resolved["workload"], strategy)
```

## Evaluation and interpretation

Evaluation reloads the frozen checkpoint. It checks the dataset digest against the
run metadata, then reads only the held-out test split for reported test metrics.
Published evaluation files are exclusive; repeating evaluation on the same run
fails clearly rather than replacing prior evidence.

Offline evaluation supplies the same recorded Context to teacher-label comparison
and model inference. It reports decision counts and numerators/denominators for
exact teacher agreement, nearest-legal agreement and exact agreement on nearest
distance ties. With no decisions or no ties, the corresponding rate is null.

Closed-loop evaluation runs fresh teacher and model trajectories using the exact
same resolved inputs, horizon and wall budget, through existing `run_strategy`.
The helper now accepts explicit `horizon_ms`/`wall_seconds`; defaults are unchanged.
Both environment episode artifacts are saved and support `replay_actions`.
Existing `paired_stats` summarizes **model minus teacher** completion-time and
blocker-relocation differences among pairs that both complete. The report includes
all pairs, outcomes/reasons, completion eligibility and the number of completed
pairs. Incomplete costs/deltas remain null, not zero, and a completed-subset mean
is not an overall winner if some pairs are incomplete. A trajectory is the paired
unit; tasks inside it are not independent replicates.

After the first disagreement, the two policies may encounter different states.
Do not compare their Nth decisions as if they were the same Context. The closed-loop
report compares full episode outcomes and does not make that alignment assumption.
Environment episode artifacts retain their own schema and are not published as
native Workbench results. Existing Workbench treatment lists/URLs remain unchanged.

Coverage reports distinct source stacks, distance vectors and masks by split.
On the fixed 3×3 grid there are at most nine distance vectors. High agreement on
new seed episodes is evidence of reproducing the teacher under this representation,
not evidence of unseen-geometry generalization or long-horizon optimization.
Nearest does not use inventory composition/history; BC labels alone cannot teach
the model to exploit those for an objective the teacher does not optimize.

## Checks and next research steps

```bash
uv run --locked --extra neural --extra dev --extra web pytest tests/neural -q
```

Tests cover raw record roundtrips and corruption, split boundaries, incomplete
trajectories, encoder/mask behavior and gradients, incompatible contracts,
checkpoint loading, inference without training imports, reproducible training,
test isolation, tie diagnostics and paired closed-loop replay.

The next encoder/model or training method should reuse these data, action,
checkpoint and evaluation boundaries. Richer current-state representations and
spatial attention differ from adding temporal/history information; control the
information set when comparing them. Inventory/history encoders, Transformer, RL,
reward design and automated experiment services remain future work.

## Study modules and stage records

[Experiment index](../experiments/README.md) documents all current stage settings and headless
representation / parameter commands. [Research log](../experiments/RESEARCH_LOG.md) preserves
observations and limits from existing runs. Dataset collection lives in
`experiments/demonstrations.py`; context serialization lives in `training/records.py`.
The representation notebook imports experimental models and study runners from
`experiments/representation_models.py` and `experiments/representation.py`.
Notebook HTML exports belong in `../generated/` outside the repository;
each checked-in notebook is source-only.
Compatible local studies can be reused, with recorded source metadata shown explicitly.
A code change requires a fresh run before attributing results to that code.
