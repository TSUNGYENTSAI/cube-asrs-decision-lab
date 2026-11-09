type Stats = {
  n: number;
  mean: number | null;
  min: number | null;
  max: number | null;
};
type Slot = {
  target: string;
  policy: string;
  run_id: string | null;
  outcome: string;
  valid: boolean;
  replayable: boolean;
  reason: string;
  metrics: { completion_ms: number | null } | null;
};
type Pair = {
  target: string;
  depth: number;
  valid: boolean;
  delta_ms: number | null;
  excluded_reasons: string[];
  slots: Slot[];
};
type Group = {
  targets: number;
  valid_pairs: number;
  excluded_pairs: number;
  delta_ms: Stats;
  policies: Record<
    string,
    {
      attempted: number;
      valid_successes: number;
      outcomes: Record<string, number>;
      paired_completion_ms: Stats;
      paired_xy_distance: Stats;
      paired_handling_ms: Stats;
      blocker_transfers: number;
    }
  >;
};
type Experiment = {
  schema: string;
  experiment_id: string;
  slots: Slot[];
  pairs: Pair[];
  summary: Group;
  depth_groups: Record<string, Group>;
};
type Dependencies = {
  api: (path: string, body?: unknown) => Promise<any>;
  openRun: (id: string) => Promise<void>;
  setBusy: (b: boolean) => void;
  error: (e: unknown) => void;
};
const $ = (id: string) => document.getElementById(id)!;
const seconds = (n: number | null) =>
  n === null ? "—" : (n / 1000).toFixed(1) + " s";
const names: Record<string, string> = {
  nearest_stack_v1: "Nearest",
  emptiest_stack_v1: "Emptiest",
};
function element<K extends keyof HTMLElementTagNameMap>(
  name: K,
  text?: string,
) {
  const e = document.createElement(name);
  if (text !== undefined) e.textContent = text;
  return e;
}
let experiment: Experiment | undefined;

export async function mountEvaluation(deps: Dependencies) {
  const button = element("button", "Compare All 27 Targets");
  button.id = "compare";
  $("evaluationActions").append(button);
  const back = element("button", "↓ Return to comparison results");
  back.id = "backResults";
  back.className = "back";
  back.hidden = true;
  $("evaluationResults").before(back);
  back.onclick = () =>
    $("comparison").scrollIntoView({ behavior: "smooth", block: "start" });
  function show(e: Experiment) {
    if (
      e.schema !== "asrs-experiment-v1" ||
      e.slots.length !== 54 ||
      e.pairs.length !== 27
    )
      throw Error("Unsupported / incomplete experiment index");
    experiment = e;
    const params = new URLSearchParams(location.search);
    params.set("experiment", e.experiment_id);
    history.replaceState(null, "", "?" + params);
    const area = $("evaluationResults");
    area.replaceChildren();
    const title = element("h3", "Paired comparison");
    title.id = "comparison";
    area.append(title);
    const identity = element("p", e.experiment_id);
    identity.className = "run-id";
    area.append(identity);
    const status = element(
      "p",
      `${e.slots.length} / 54 attempted · ${e.summary.valid_pairs} / 27 valid pairs`,
    );
    status.id = "comparisonStatus";
    area.append(status);
    area.append(
      element(
        "small",
        "Δ = Emptiest − Nearest. Only two valid successes enter the paired time difference. Each slot starts from the same full fixture.",
      ),
    );
    const totals = element(
      "p",
      `Mean paired Δ ${seconds(e.summary.delta_ms.mean)} · min ${seconds(e.summary.delta_ms.min)} · max ${seconds(e.summary.delta_ms.max)}`,
    );
    totals.id = "pairedDelta";
    area.append(totals);
    for (const [depth, g] of Object.entries(e.depth_groups)) {
      const box = element("details");
      box.className = "depth";
      box.dataset.depth = depth;
      box.append(
        element(
          "summary",
          `d${depth} · ${g.valid_pairs}/${g.targets} valid · mean Δ ${seconds(g.delta_ms.mean)}`,
        ),
      );
      for (const [policy, p] of Object.entries(g.policies)) {
        box.append(
          element(
            "p",
            `${names[policy]} · paired n=${p.paired_completion_ms.n} · mean ${seconds(p.paired_completion_ms.mean)} / min ${seconds(p.paired_completion_ms.min)} / max ${seconds(p.paired_completion_ms.max)} · mean XY ${p.paired_xy_distance.mean?.toFixed(1) ?? "—"} cells · mean handling ${seconds(p.paired_handling_ms.mean)} · blockers ${p.blocker_transfers} · outcomes ${Object.entries(
              p.outcomes,
            )
              .map(([k, v]) => `${k}=${v}`)
              .join(", ")}`,
          ),
        );
      }
      area.append(box);
    }
    const scroll = element("div");
    scroll.className = "pair-scroll";
    const table = element("table");
    table.id = "pairs";
    const head = element("thead");
    const header = element("tr");
    for (const h of ["Target", "Nearest", "Emptiest", "Δ"])
      header.append(element("th", h));
    head.append(header);
    table.append(head);
    const body = element("tbody");
    for (const pair of e.pairs) {
      const row = element("tr");
      row.dataset.target = pair.target;
      row.append(element("td", `${pair.target} · d${pair.depth}`));
      for (const slot of pair.slots) {
        const cell = element("td");
        if (slot.replayable && slot.run_id) {
          const open = element(
            "button",
            slot.outcome === "completed" && slot.valid
              ? seconds(slot.metrics?.completion_ms ?? null)
              : slot.outcome,
          );
          open.dataset.runId = slot.run_id;
          open.dataset.policy = slot.policy;
          open.title = `${slot.run_id} · ${slot.outcome}`;
          open.onclick = async () => {
            await deps.openRun(slot.run_id!);
            back.hidden = false;
          };
          cell.append(open);
        } else {
          const missing = element("span", `${slot.outcome} · unavailable`);
          missing.title = slot.reason;
          cell.append(missing);
        }
        row.append(cell);
      }
      row.append(
        element("td", pair.valid ? seconds(pair.delta_ms) : "excluded"),
      );
      body.append(row);
      if (!pair.valid) {
        const why = element("tr");
        const cell = element("td", pair.excluded_reasons.join("; "));
        cell.colSpan = 4;
        cell.className = "excluded";
        why.append(cell);
        body.append(why);
      }
    }
    table.append(body);
    scroll.append(table);
    area.append(scroll);
    back.hidden = false;
  }
  button.onclick = async () => {
    deps.setBusy(true);
    try {
      const e = await deps.api("/evaluations", {});
      show(e);
      $("message").textContent =
        `Evaluation saved: ${e.summary.valid_pairs}/27 valid pairs. Select either policy's exact run.`;
    } catch (e) {
      deps.error(e);
    } finally {
      deps.setBusy(false);
    }
  };
  const id = new URLSearchParams(location.search).get("experiment");
  if (id)
    try {
      show(await deps.api("/evaluations/" + encodeURIComponent(id)));
    } catch (e) {
      deps.error(e);
    }
}
