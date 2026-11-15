import "./style.css";
import {
  hash,
  stateAt,
  validateArtifact,
  validateTransientTrace,
  type Artifact,
  type Config,
  type Snapshot,
} from "./evidence";
import type { Viewer } from "./viewer";
import {
  readDefinitions,
  saveDefinition,
  type Definition,
} from "./definitions";

type Policy =
  "nearest_stack_v1" | "emptiest_stack_v1" | "random_legal_stack_v2";
const RANDOM: Policy = "random_legal_stack_v2";
type Task = {
  index: number;
  target: string;
  source: string;
  depth: number;
  start_t: number;
  end_t: number | null;
  start_seq: number;
  end_seq: number | null;
  retrieval_ms: number | null;
  return_ms: number | null;
  cycle_ms: number | null;
  cumulative_ms: number | null;
  blocker_relocations: number;
  duration_ms: Record<string, number>;
  outcome: string;
  reason?: string;
};
type Run = {
  schema: string;
  run_id: string;
  result_digest: string;
  spec_digest: string;
  specification: {
    policy: Policy;
    generator: { seed: number };
    scenario: Config;
    workload: string[];
    [key: string]: unknown;
  };
  summary: {
    outcome: string;
    reason: string;
    planned: number;
    completed: number;
    completion_ms: number | null;
    stop_t: number;
    blocker_relocations: number;
  };
  tasks: Task[];
  digests: Record<string, string>;
};
type Slot = {
  policy: Policy;
  run_id: string | null;
  result_digest: string | null;
  available: boolean;
  outcome: string;
  reason: string | null;
  summary?: Run["summary"];
};
type Pair = {
  seed: number;
  eligible: boolean;
  excluded_reasons: string[];
  slots: Slot[];
  delta_ms?: number | null;
  contrasts?: {
    policy: Policy;
    eligible: boolean;
    delta_ms: number | null;
    excluded_reasons: string[];
  }[];
};
type Comparison = {
  schema: string;
  experiment_id: string;
  tasks_per_trajectory: number;
  seeds: number[];
  policies?: Policy[];
  pairs: Pair[];
  summary: {
    valid_pairs: number;
    planned_pairs: number;
    delta_ms: { mean: number | null; sd: number | null };
    contrasts?: Record<
      string,
      { n: number; mean: number | null; sd: number | null }
    >;
  };
};
type TaskPair = {
  index: number;
  target: string;
  nearest?: Task;
  emptiest?: Task;
  delta: number | null;
};
const POLICIES: Policy[] = ["nearest_stack_v1", "emptiest_stack_v1"];
const $ = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T;
const policyLabels: Record<Policy, { name: string; className: string }> = {
  nearest_stack_v1: { name: "Nearest", className: "nearest" },
  emptiest_stack_v1: { name: "Emptiest", className: "emptiest" },
  random_legal_stack_v2: { name: "Random", className: "random" },
};
const name = (policy: Policy) => policyLabels[policy].name;
const cls = (policy: Policy) => policyLabels[policy].className;
const seconds = (value: number | null | undefined) =>
  value == null ? "—" : `${(value / 1000).toFixed(1)} s`;
const signed = (value: number | null | undefined, unit = " s") =>
  value == null
    ? "—"
    : `${value > 0 ? "+" : ""}${(value / 1000).toFixed(1)}${unit}`;
const escape = (value: unknown) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ]!,
  );
const color = (delta: number | null) =>
  delta == null || delta === 0 ? "neutral" : delta > 0 ? "nearest" : "emptiest";
const finished = (task: Task | undefined) =>
  task?.outcome === "completed" && task.cycle_ms != null;

$("app").innerHTML = `<div class="shell">
<header><div class="brandmark">▦</div><div><h1>ASRS Research Lab</h1><p>同一實驗 · 策略配對比較 · 按需檢視</p></div><div class="header-purpose"><strong>一次執行，直接看差異</strong><p>整體成本 → 差距出現的位置 → 任務解釋</p></div><div class="header-actions"><button id="toggleSetup">設定</button><button id="toggleDetails">任務明細</button><span class="badge">Controlled comparison</span></div></header>
<main>
<aside class="card setup"><div class="setup-scroll"><div class="eyebrow">01 / 共同實驗條件</div><h2>設定一個比較</h2><p class="setup-intro">所有策略從相同庫存開始，執行完全相同的請求。</p><label for="experimentMode">Experiment Mode</label><select id="experimentMode"><option value="persistent">Persistent Tasks</option><option value="independent">Independent Retrieval</option></select><p id="modeDescription" class="mode-description"></p><div id="independentSetup" hidden><label for="target">指定箱子 / 範圍</label><select id="target"><option value="all">全部 27 個 Target · 每次重置</option></select></div><div id="persistentSetup"><label for="caseId">Scenario / Demand</label><select id="caseId"><option value="original">原始非均勻配置 · Uniform</option><option value="O50">O50 · 18 bins · Uniform</option><option value="Reference">Reference · 27 bins · Uniform</option><option value="O86">O86 · 31 bins · Uniform</option><option value="Skew">Skew · 27 bins · Hotspot</option><option value="H500">H500 · 27 bins · Uniform</option><option value="matrix">五組受控矩陣 · 100/500 Tasks</option></select><label for="taskCount">共同任務數</label><input id="taskCount" type="number" min="1" max="500" step="1" value="100"><small>目前支援 1–500 個連續任務。</small><label for="workloadSeed">工作負載種子</label><input id="workloadSeed" type="number" step="1" value="0"><small>相同種子會產生相同的請求順序。</small><label for="seedCount">Seed 數量</label><input id="seedCount" type="number" value="1" min="1" max="10"><small>由上方種子起連續取 1–10 個 seeds。</small><div id="randomSetup"><label><input id="includeRandom" type="checkbox" checked> 加入 Random 合法選擇</label><label for="policySeed">Random policy seed</label><input id="policySeed" type="number" min="0" step="1" value="0"><small>獨立控制動作選擇，不改變庫存或請求。矩陣保留原本雙策略。</small></div></div><label>本次比較的策略</label><div class="policy-box"><div><i class="dot nearest"></i><strong>Nearest</strong><span>距離最近的合法 stack</span></div><div><i class="dot emptiest"></i><strong>Emptiest</strong><span>空位最多的合法 stack</span></div><div id="randomPolicyLabel"><i class="dot random"></i><strong>Random</strong><span>均勻隨機選取合法 stack</span></div></div><details class="scenario"><summary id="scenarioLabel">固定初始配置 · 27 bins</summary><p id="scenarioDescription">3 × 3 stacks · 每 stack 容量 4<br>75% occupancy · 9 個空位<br>1 robot · 1 workstation</p><button id="previewInitial">查看初始配置 3D ↗</button></details><details class="saved"><summary>保存 / 重開實驗設計</summary><input id="definitionName" value="我的實驗" aria-label="實驗名稱"><button id="saveDraft">保存未執行設計</button><select id="savedDefinitions" aria-label="本機實驗設計"></select><button id="loadDefinition">載入為可修改草稿</button><button id="openDefinitionResult">開啟原執行結果</button><small>載入後修改不會改寫舊結果；每次執行保存一份設定快照。</small></details><div class="lifecycle-note"><strong>本次完成條件</strong><p id="lifecycleDescription"></p></div></div><div class="setup-actions"><p id="runPlan">100 個相同請求 × 2 種策略</p><button id="run" class="primary">▶ 執行兩種策略</button><small>一次產生配對結果，不需要分開執行。</small></div></aside>
<section class="card workspace"><div class="workspace-head"><div><div class="eyebrow">02 / 策略比較</div><h2 id="workspaceTitle">先比較，再追查差異</h2><p id="context">共同初始庫存 · 100 個相同請求 · Nearest vs Emptiest</p></div><div class="result-navigation"><button id="showStudy" hidden>Study 總覽</button><button id="showTrajectory" hidden>Selected Trajectory</button><span id="scopeBadge" class="scope-badge">等待執行</span></div></div><div id="message" role="status" hidden></div><div id="setupNotice" hidden>左側設定已變更；目前仍顯示上一次執行的結果。</div>
<div id="emptyState"><div class="comparison-flow"><div><span>共同輸入</span><strong id="emptyCount">100 個任務</strong><small>固定初始配置與請求順序</small></div><span class="flow-arrow">→</span><div class="flow-policies"><strong class="nearest">● Nearest</strong><strong class="emptiest">● Emptiest</strong><strong id="randomFlowLabel" class="random">● Random</strong><small>各自執行同一批任務</small></div><span class="flow-arrow">→</span><div><span>一份配對結果</span><strong>直接比較</strong><small>同一任務，兩邊並排</small></div></div><div class="reading-guide"><article><b>01</b><h3>整體差多少？</h3><p>總時間、平均任務時間、搬移次數，以及實際完成數。</p></article><article><b>02</b><h3>差距何時出現？</h3><p>依模式比較各 Target 獨立成本，或兩條 Trajectory 的累積成本與任務差。</p></article><article><b>03</b><h3>這個任務差在哪？</h3><p>選擇個案，先看兩邊的深度、搬移與成本分解，必要時再看 3D。</p></article></div><div class="empty-note">按下「執行比較」，這裡會直接顯示比較結果；不需要再找另一個 run。</div></div>
<div id="studyOverview" hidden><h3>Study → Trajectory → Task</h3><div id="factorOverview" hidden></div><p id="studyFinding"></p><p class="study-note">主要比較單位是 Seed / Trajectory。下方任務差異只用於診斷，不是獨立重複。</p><div class="task-scroll"><table id="studyTable"></table></div></div><div id="comparisonResults" hidden><section class="overall"><div class="overall-heading"><h3 id="overallLabel">Trajectory 整體差異</h3><p id="overallFinding"></p></div><table id="overallTable"></table></section><div class="charts"><section><div class="chart-heading"><h3 id="costChartTitle">差距如何累積</h3><div class="legend"><span><i class="dot nearest"></i>Nearest</span><span><i class="dot emptiest"></i>Emptiest</span></div></div><div id="cumulativeChart"></div></section><section><div class="chart-heading"><h3 id="deltaChartTitle">每個任務的成本差</h3><small>Emptiest − Nearest</small></div><div id="differenceChart"></div></section></div><section class="task-section"><div class="task-heading"><div><h3><b id="rowHeading">逐任務配對比較</b> <span id="taskCountLabel"></span></h3><p>任務差異用於診斷；主要結論請看整條 Trajectory。兩邊先前狀態可能已不同。</p></div><div class="table-controls"><select id="taskOrder" aria-label="任務排序"><option value="sequence">依請求順序</option><option value="gap">差距最大優先</option></select><input id="taskFilter" placeholder="任務 / 箱號" aria-label="篩選任務"></div></div><div id="taskScroll" class="task-scroll"><table id="taskTable"></table></div></section></div></section>
<aside class="card details-panel"><div class="details-scroll"><div class="eyebrow">03 / 讀懂一個個案</div><h2 id="detailTitle">任務差異</h2><div id="taskDetail"><div class="detail-empty"><span>↙</span><h3>比較完成後，從一個任務開始</h3><p>預設依順序閱讀；可切換排序來診斷差距最大的個案。你也可以點圖或表格選擇其他任務。</p><p>這裡閱讀的是「第幾個任務為何花這些時間」，不是模擬事件編號。</p></div></div></div></aside>
</main><footer><span>合成模擬時間 · 相同初始條件的配對比較</span><span id="comparisonScope">同一序列內的任務彼此相關；這批結果不代表一般性的策略優劣</span></footer></div>
<dialog id="sceneDialog" class="scene-dialog"><div class="dialog-head"><div><h2 id="dialogTitle">任務 3D 檢視</h2><p id="dialogSubtitle"></p></div><button id="closeScene">關閉 ✕</button></div><div id="replayPolicies" class="replay-policies"><button data-replay-policy="nearest_stack_v1" class="nearest">● Nearest</button><button data-replay-policy="emptiest_stack_v1" class="emptiest">● Emptiest</button><button data-replay-policy="random_legal_stack_v2" class="random">● Random</button><span>切換策略仍檢視同一個任務，從任務起點播放。</span></div><div class="scene-toolbar"><label>顯示層數<select id="layer"><option value="4">全部</option><option value="1">底層</option><option value="2">1–2 層</option><option value="3">1–3 層</option></select></label><button id="top">俯視</button><button id="camera">重設視角</button><span id="replayStatus"></span></div><div id="viewport"></div><div id="replayControls" class="replay-controls"><div class="task-navigation"><button id="previousTask">← 上一個任務</button><strong id="replayTaskLabel"></strong><button id="nextTask">下一個任務 →</button></div><div class="replay-caption"><strong id="phase"></strong><span id="clock"></span></div><input id="timeline" type="range" min="0" max="1" value="0" step="1" aria-label="本次任務的播放時間"><div class="playback-actions"><button id="play">▶ 播放本次任務</button><button id="reset">重播本次</button><label>速度<select id="speed"><option value="1">1×</option><option value="10" selected>10×</option><option value="50">50×</option></select></label><span id="custody"></span></div></div></dialog>`;

let fixture: { config: Config; snapshot: Snapshot };
let resultMode: Definition["mode"] = "persistent";
let independentArtifacts: Partial<Record<Policy, Artifact>>[] = [];
let displayedDefinition: Definition | undefined;
let independentResultUrl = "";
let matrix: any;
let study: Comparison | undefined, pair: Pair | undefined;
let runs: Partial<Record<Policy, Run>> = {},
  taskPairs: TaskPair[] = [],
  selectedTask: number | undefined;
let busy = false;
let viewer: Viewer | undefined,
  trace: Artifact | undefined,
  replayPolicy: Policy = "nearest_stack_v1";
let playing = false,
  relativeTime = 0,
  replayDuration = 0,
  replayTask: Task | undefined,
  replayToken = 0;
const traceCache = new Map<string, Artifact>();
const unavailableRuns = new Map<string, string>();

async function api(path: string, body?: unknown) {
  const response = await fetch(
    "/api" + path,
    body === undefined
      ? undefined
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const data = await response.json();
  if (!response.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail ?? data),
    );
  return data;
}
function message(text: string, error = false) {
  $("message").hidden = !text;
  $("message").textContent = text;
  $("message").classList.toggle("error", error);
}
async function perform(work: () => Promise<void>) {
  if (busy) return;
  busy = true;
  for (const id of [
    "run",
    "taskCount",
    "workloadSeed",
    "seedCount",
    "target",
    "experimentMode",
    "caseId",
    "includeRandom",
    "policySeed",
    "loadDefinition",
    "openDefinitionResult",
  ])
    $<HTMLInputElement | HTMLButtonElement>(id).disabled = true;
  try {
    await work();
  } catch (error) {
    message(error instanceof Error ? error.message : String(error), true);
  } finally {
    busy = false;
    for (const id of [
      "run",
      "taskCount",
      "workloadSeed",
      "seedCount",
      "target",
      "experimentMode",
      "caseId",
      "includeRandom",
      "policySeed",
      "loadDefinition",
      "openDefinitionResult",
    ])
      $<HTMLInputElement | HTMLButtonElement>(id).disabled = false;
    updatePlan();
  }
}
function definition(): Definition {
  const mode = $<HTMLSelectElement>("experimentMode")
    .value as Definition["mode"];
  const tasks = Number($<HTMLInputElement>("taskCount").value),
    seed = Number($<HTMLInputElement>("workloadSeed").value),
    count = Number($<HTMLInputElement>("seedCount").value);
  if (
    mode === "persistent" &&
    (!Number.isInteger(tasks) ||
      tasks < 1 ||
      tasks > 500 ||
      !Number.isSafeInteger(seed) ||
      !Number.isInteger(count) ||
      count < 1 ||
      count > 10 ||
      !Number.isSafeInteger(seed + count - 1))
  )
    throw Error("請輸入 1–500 個任務、整數種子與 1–10 個 seeds。");
  const random =
    mode === "persistent" &&
    $<HTMLSelectElement>("caseId").value !== "matrix" &&
    $<HTMLInputElement>("includeRandom").checked;
  const policySeed = Number($<HTMLInputElement>("policySeed").value);
  if (random && (!Number.isSafeInteger(policySeed) || policySeed < 0))
    throw Error("Random policy seed 必須是非負整數。");
  return {
    schema: "asrs-experiment-definition-v2",
    mode,
    target:
      mode === "independent" ? $<HTMLSelectElement>("target").value : "B00",
    tasks: mode === "independent" ? 1 : tasks,
    seeds:
      mode === "independent"
        ? []
        : Array.from({ length: count }, (_, i) => seed + i),
    scenario: "top-access-grid27-v1",
    case_id:
      mode === "persistent" ? $<HTMLSelectElement>("caseId").value : "original",
    treatments: random ? [...POLICIES, RANDOM] : [...POLICIES],
    ...(random ? { policy_seed: policySeed } : {}),
  };
}
function updatePlan() {
  const independent =
    $<HTMLSelectElement>("experimentMode").value === "independent";
  const caseId = $<HTMLSelectElement>("caseId").value;
  const random =
    !independent &&
    caseId !== "matrix" &&
    $<HTMLInputElement>("includeRandom").checked;
  const policyCount = random ? 3 : 2;
  $("randomSetup").hidden = independent || caseId === "matrix";
  $("randomPolicyLabel").hidden = !random;
  $("randomFlowLabel").hidden = !random;
  if (!busy)
    $("run").textContent = random ? "▶ 執行三種策略" : "▶ 執行兩種策略";
  const bins =
    independent || caseId === "original"
      ? 27
      : caseId === "O50"
        ? 18
        : caseId === "O86"
          ? 31
          : 27;
  $("scenarioLabel").textContent = `初始配置 · ${bins} bins`;
  $("scenarioDescription").textContent =
    `3 × 3 stacks · 容量 36 · ${((bins / 36) * 100).toFixed(2)}% occupancy · ${36 - bins} 空位 · 1 robot / WS`;
  $("independentSetup").hidden = !independent;
  $("persistentSetup").hidden = independent;
  $("modeDescription").textContent = independent
    ? "同一初始狀態獨立取箱；送達 Workstation 即完成。"
    : "連續取箱與歸還；庫存與 Robot 狀態持續演化。";
  $("lifecycleDescription").textContent = independent
    ? "取箱 → 工作站 Release 即完成；不歸還、不計最後 Retract。每個 Target / Policy 都重新初始化。"
    : "取箱 → 交付 → 歸還 → 最後收回。任務間不重置；Seed / Trajectory 是主要配對單位。";
  const tasks = $<HTMLInputElement>("taskCount").value,
    count = $<HTMLInputElement>("seedCount").value,
    target = $<HTMLSelectElement>("target").value;
  $<HTMLInputElement>("taskCount").disabled = caseId === "matrix" || busy;
  $("runPlan").textContent =
    !independent && caseId === "matrix"
      ? `5 scenarios × ${count} seeds × 2 策略（100 / 500 tasks）`
      : independent
        ? `${target === "all" ? "27 個獨立 Target" : target} × 2 種策略`
        : `${tasks} 任務 × ${count} seeds × ${policyCount} 策略`;
  $("emptyCount").textContent = independent
    ? target === "all"
      ? "27 個獨立 Target"
      : target
    : `${tasks} 任務 / Trajectory`;
  if (!displayedDefinition)
    $("context").textContent = independent
      ? "Independent Retrieval · 每個 Target 都是獨立取箱"
      : "Persistent Tasks · 先比較 Trajectory，再診斷 Task";
  try {
    $("setupNotice").hidden =
      !displayedDefinition ||
      JSON.stringify(definition()) === JSON.stringify(displayedDefinition);
  } catch {
    $("setupNotice").hidden = !displayedDefinition;
  }
}
function applyDefinition(value: Definition) {
  $<HTMLInputElement>("includeRandom").checked =
    value.treatments.includes(RANDOM);
  $<HTMLInputElement>("policySeed").value = String(value.policy_seed ?? 0);
  $<HTMLSelectElement>("caseId").value = value.case_id ?? "original";
  $<HTMLInputElement | HTMLSelectElement>("experimentMode").value = value.mode;
  $<HTMLInputElement | HTMLSelectElement>("target").value = value.target;
  $<HTMLInputElement>("taskCount").value = String(value.tasks);
  $<HTMLInputElement>("workloadSeed").value = String(value.seeds[0] ?? 0);
  $<HTMLInputElement>("seedCount").value = String(value.seeds.length || 1);
  updatePlan();
}
function renderDefinitions() {
  const select = $<HTMLSelectElement>("savedDefinitions");
  select.replaceChildren();
  for (const saved of readDefinitions()) {
    const option = document.createElement("option");
    option.value = saved.id;
    option.textContent =
      saved.name + (saved.resultUrl ? " · 執行快照" : " · 草稿");
    select.append(option);
  }
}
$("saveDraft").onclick = () => {
  try {
    const saved = saveDefinition(
      $<HTMLInputElement>("definitionName").value,
      definition(),
    );
    renderDefinitions();
    $<HTMLInputElement | HTMLSelectElement>("savedDefinitions").value =
      saved.id;
    message("設計已保存在此瀏覽器，可稍後載入並修改。");
  } catch (error) {
    message(String(error), true);
  }
};
$("loadDefinition").onclick = () => {
  try {
    const saved = readDefinitions().find(
      (d) => d.id === $<HTMLSelectElement>("savedDefinitions").value,
    );
    if (saved) {
      applyDefinition(saved.definition);
      $<HTMLInputElement>("definitionName").value = saved.name;
      message("已複製設定至草稿，舊執行結果保持不變。");
    }
  } catch (error) {
    message(String(error), true);
  }
};
$("openDefinitionResult").onclick = () => {
  try {
    const saved = readDefinitions().find(
      (d) => d.id === $<HTMLSelectElement>("savedDefinitions").value,
    );
    if (saved?.resultUrl && saved.resultUrl.startsWith("/?"))
      location.assign(saved.resultUrl);
    else message("這份設計還沒有執行結果。");
  } catch (error) {
    message(String(error), true);
  }
};
async function readRun(slot: Slot): Promise<Run | undefined> {
  if (!slot.run_id || !slot.available) return undefined;
  let result: Run;
  try {
    result = await api("/persistent/runs/" + encodeURIComponent(slot.run_id));
    unavailableRuns.delete(slot.run_id);
  } catch (error) {
    if (String(error).includes("unavailable_persistent_result")) {
      unavailableRuns.set(
        slot.run_id,
        "子結果目前不可用；歷史 eligibility 不變",
      );
      return undefined;
    }
    throw error;
  }
  const { result_digest, ...payload } = result;
  if (
    result.run_id !== slot.run_id ||
    result.schema !== "asrs-persistent-result-v1" ||
    (await hash(payload)) !== result_digest ||
    result_digest !== slot.result_digest ||
    result.specification.policy !== slot.policy
  )
    throw Error("保存的策略結果與比較記錄不一致。");
  return result;
}
async function loadComparison(value: Comparison, seed?: number) {
  if (value.schema !== "asrs-persistent-study-v1" || !value.pairs.length)
    throw Error("這不是有效的策略比較結果。");
  const chosen = value.pairs.find((p) => p.seed === seed) ?? value.pairs[0];
  const loaded = await Promise.all(chosen.slots.map(readRun));
  const next: Partial<Record<Policy, Run>> = {};
  loaded.forEach((run) => {
    if (run) next[run.specification.policy] = run;
  });
  const controls = (run: Run) =>
    Object.fromEntries(
      Object.entries(run.specification).filter(
        ([k]) => k !== "policy" && k !== "policy_seed",
      ),
    );
  const reference = next.nearest_stack_v1;
  for (const run of loaded)
    if (
      reference &&
      run &&
      (await hash(controls(reference))) !== (await hash(controls(run)))
    )
      throw Error("策略的初始配置或需求序列不同，不能配對比較。");
  const unavailable = chosen.slots.filter(
    (s) => s.run_id && unavailableRuns.has(s.run_id),
  );
  resultMode = "persistent";
  independentArtifacts = [];
  study = value;
  pair = chosen;
  runs = next;
  traceCache.clear();
  closeScene();
  const workload =
    (next.nearest_stack_v1 ?? next.emptiest_stack_v1)?.specification.workload ??
    [];
  taskPairs = workload.map((target, index) => {
    const nearest = next.nearest_stack_v1?.tasks[index],
      emptiest = next.emptiest_stack_v1?.tasks[index];
    return {
      index,
      target,
      nearest,
      emptiest,
      delta:
        finished(nearest) && finished(emptiest)
          ? emptiest!.cycle_ms! - nearest!.cycle_ms!
          : null,
    };
  });
  selectedTask = taskPairs[0]?.index;
  if (!taskPairs.length)
    $("taskDetail").textContent = "子結果目前不可用；請閱讀保存的 Study 摘要。";
  displayedDefinition = {
    schema: "asrs-experiment-definition-v2",
    mode: "persistent",
    target: "B00",
    tasks: value.tasks_per_trajectory,
    seeds: [...value.seeds],
    scenario: "top-access-grid27-v1",
    case_id:
      (value as any).design?.comparison_plan?.case_id ??
      (
        (next.nearest_stack_v1 ?? next.emptiest_stack_v1)?.specification
          .design as any
      )?.case_id ??
      "original",
    treatments: value.policies ?? chosen.slots.map((s) => s.policy),
    ...(value.policies?.includes(RANDOM)
      ? { policy_seed: Number(next[RANDOM]?.specification.policy_seed ?? 0) }
      : {}),
  };
  applyDefinition(displayedDefinition);
  $("emptyState").hidden = true;
  $("comparisonResults").hidden = false;
  $("workspaceTitle").textContent = "Selected Trajectory · 策略比較";
  $("context").textContent =
    `${value.tasks_per_trajectory} 個相同請求 · workload seed ${chosen.seed} · 每個任務包含取箱與歸還`;
  const issues = [
    ...chosen.excluded_reasons,
    ...(chosen.contrasts ?? []).flatMap((c) => c.excluded_reasons),
  ];
  const complete =
    chosen.eligible && (chosen.contrasts ?? []).every((c) => c.eligible);
  $("scopeBadge").textContent = complete ? "配對完成" : "比較未完整";
  $("scopeBadge").classList.toggle("incomplete", !complete);
  const q = new URLSearchParams({ comparison: value.experiment_id });
  if (value.pairs.length > 1) q.set("seed", String(chosen.seed));
  history.replaceState(null, "", "/?" + q);
  setResultLabels();
  renderOverall();
  renderCharts();
  renderTasks();
  renderTaskDetail();
  renderStudy();
  updatePlan();
  if (unavailable.length) {
    message(
      "子結果目前不可用；保留歷史摘要與有效配對分母，無法檢視缺失的 Trajectory。",
      true,
    );
    showStudy(true);
  } else
    message(
      complete
        ? ""
        : `這批比較尚未完整，僅比較各自完整的配對：${issues.join("；")}`,
      !complete,
    );
}
function activePolicies(): Policy[] {
  return resultMode === "independent"
    ? POLICIES
    : (study?.policies ?? pair?.slots.map((s) => s.policy) ?? POLICIES);
}
function hasRandom() {
  return resultMode === "persistent" && activePolicies().includes(RANDOM);
}
function randomComparable() {
  return (
    !!pair?.contrasts?.find((c) => c.policy === RANDOM)?.eligible &&
    runs.nearest_stack_v1?.summary.outcome === "completed" &&
    runs[RANDOM]?.summary.outcome === "completed"
  );
}
function randomTask(p: TaskPair) {
  return runs[RANDOM]?.tasks[p.index];
}
function randomDelta(p: TaskPair) {
  const r = randomTask(p);
  return finished(p.nearest) && finished(r)
    ? r!.cycle_ms! - p.nearest!.cycle_ms!
    : null;
}
function comparable() {
  return (
    !!pair?.eligible &&
    runs.nearest_stack_v1?.summary.outcome === "completed" &&
    runs.emptiest_stack_v1?.summary.outcome === "completed"
  );
}
function renderOverall() {
  if (resultMode === "independent") {
    renderIndependentOverall();
    return;
  }
  const n = runs.nearest_stack_v1?.summary,
    e = runs.emptiest_stack_v1?.summary;
  const valid = comparable(),
    delta = valid ? e!.completion_ms! - n!.completion_ms! : null;
  if (delta == null)
    $("overallFinding").textContent =
      "先查看兩邊完成數與失敗原因；不完整的執行不能直接排名。";
  else if (delta === 0)
    $("overallFinding").textContent =
      `在這 ${taskPairs.length} 個請求下，兩種策略的總時間相同。`;
  else {
    const baseline = delta > 0 ? e!.completion_ms! : n!.completion_ms!;
    const percent =
      baseline > 0
        ? `（${((Math.abs(delta) / baseline) * 100).toFixed(1)}%）`
        : "";
    $("overallFinding").textContent =
      `在這批請求下，${delta > 0 ? "Nearest" : "Emptiest"} 比 ${delta > 0 ? "Emptiest" : "Nearest"} 少用 ${seconds(Math.abs(delta))}${percent}。`;
  }
  const rows: [string, string, string, string][] = [
    [
      "總時間",
      seconds(n?.completion_ms),
      seconds(e?.completion_ms),
      signed(delta),
    ],
    [
      "平均每個任務",
      valid ? seconds(n!.completion_ms! / n!.completed) : "—",
      valid ? seconds(e!.completion_ms! / e!.completed) : "—",
      valid ? signed(delta! / taskPairs.length) : "—",
    ],
    [
      "Blocker 搬移",
      n ? String(n.blocker_relocations) : "—",
      e ? String(e.blocker_relocations) : "—",
      valid
        ? `${e!.blocker_relocations - n!.blocker_relocations > 0 ? "+" : ""}${e!.blocker_relocations - n!.blocker_relocations} 次`
        : "—",
    ],
    [
      "完成 / 預定",
      `${n?.completed ?? "—"} / ${study?.tasks_per_trajectory ?? taskPairs.length}`,
      `${e?.completed ?? "—"} / ${study?.tasks_per_trajectory ?? taskPairs.length}`,
      valid ? "兩邊完整" : "未完整",
    ],
  ];
  const r = runs[RANDOM]?.summary,
    rd = randomComparable() ? r!.completion_ms! - n!.completion_ms! : null;
  const randomValues = [
    seconds(r?.completion_ms),
    r?.outcome === "completed" ? seconds(r.completion_ms! / r.completed) : "—",
    r ? String(r.blocker_relocations) : "—",
    `${r?.completed ?? "—"} / ${study?.tasks_per_trajectory ?? taskPairs.length}`,
  ];
  const randomDifferences = [
    signed(rd),
    signed(rd == null ? null : rd / taskPairs.length),
    randomComparable()
      ? String(r!.blocker_relocations - n!.blocker_relocations)
      : "—",
    randomComparable() ? "兩邊完整" : "未完整",
  ];
  if (hasRandom())
    $("overallFinding").textContent +=
      ` Random 總時間 ${seconds(r?.completion_ms)}；Random − Nearest：${signed(rd)}。`;
  $("overallTable").innerHTML =
    `<thead><tr><th>比較指標</th><th class="nearest">● Nearest</th><th class="emptiest">● Emptiest</th>${hasRandom() ? '<th class="random">● Random</th>' : ""}<th>Emptiest − Nearest</th>${hasRandom() ? "<th>Random − Nearest</th>" : ""}</tr></thead><tbody>${rows.map(([label, nValue, eValue, d], i) => `<tr><td>${label}</td><td>${nValue}</td><td>${eValue}</td>${hasRandom() ? `<td>${randomValues[i]}</td>` : ""}<td>${d}</td>${hasRandom() ? `<td>${randomDifferences[i]}</td>` : ""}</tr>`).join("")}</tbody>`;
}
function renderCharts() {
  if (resultMode === "independent") {
    renderIndependentCharts();
    return;
  }
  const count = taskPairs.length,
    w = 500,
    h = 145,
    left = 44,
    right = 12,
    top = 12,
    bottom = 24,
    plotH = h - top - bottom;
  const x = (index: number) =>
    left + (index / Math.max(1, count)) * (w - left - right);
  const max = Math.max(
    1,
    ...activePolicies().flatMap((policy) =>
      (runs[policy]?.tasks ?? []).map((t) => t.cumulative_ms ?? 0),
    ),
  );
  const y = (value: number) => top + plotH - (value / max) * plotH;
  const axis = `<path d="M${left} ${top}V${h - bottom}H${w - right}" fill="none" stroke="#d6e2f1"/><text x="${left - 6}" y="${top + 6}" text-anchor="end">${(max / 1000).toFixed(0)}s</text><text x="${left - 6}" y="${h - bottom}" text-anchor="end">0</text><text x="${left}" y="${h - 5}">0</text><text x="${w - right}" y="${h - 5}" text-anchor="end">任務 ${count}</text>`;
  let cumulative = axis;
  for (const policy of activePolicies()) {
    const points = [
      `${x(0)},${y(0)}`,
      ...(runs[policy]?.tasks ?? [])
        .filter((t) => t.cumulative_ms != null)
        .map((t) => `${x(t.index + 1)},${y(t.cumulative_ms!)}`),
    ];
    cumulative += `<polyline class="${cls(policy)}-line" points="${points.join(" ")}"/>`;
  }
  if (selectedTask != null) {
    cumulative += `<line class="selected-marker" x1="${x(selectedTask + 1)}" x2="${x(selectedTask + 1)}" y1="${top}" y2="${h - bottom}"/>`;
  }
  cumulative += taskPairs
    .map(
      (p) =>
        `<rect class="chart-hit" data-task="${p.index}" x="${x(p.index)}" y="${top}" width="${Math.max(1, (w - left - right) / count)}" height="${plotH}"><title>任務 ${p.index + 1} · ${p.target}\nNearest ${seconds(p.nearest?.cumulative_ms)} / Emptiest ${seconds(p.emptiest?.cumulative_ms)}</title></rect>`,
    )
    .join("");
  $("cumulativeChart").innerHTML =
    `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="各策略的累積任務時間">${cumulative}</svg>`;
  const extent = Math.max(1, ...taskPairs.map((p) => Math.abs(p.delta ?? 0))),
    mid = top + plotH / 2;
  let differences = `<line x1="${left}" x2="${w - right}" y1="${mid}" y2="${mid}" stroke="#c8d8eb"/><text x="${left - 6}" y="${top + 7}" text-anchor="end">+${(extent / 1000).toFixed(0)}s</text><text x="${left - 6}" y="${mid + 3}" text-anchor="end">0</text><text x="${left - 6}" y="${h - bottom}" text-anchor="end">−${(extent / 1000).toFixed(0)}s</text><text x="${left}" y="${h - 5}">任務 1</text><text x="${w - right}" y="${h - 5}" text-anchor="end">${count}</text>`;
  differences += taskPairs
    .map((p) => {
      if (p.delta == null) return "";
      const height = Math.max(
          1,
          (Math.abs(p.delta) / extent) * (plotH / 2 - 3),
        ),
        bx = x(p.index) + 1,
        bw = Math.max(1, (w - left - right) / count - 2);
      return `<rect data-task="${p.index}" class="delta-bar ${color(p.delta)} ${selectedTask === p.index ? "selected" : ""}" x="${bx}" width="${bw}" y="${p.delta >= 0 ? mid - height : mid}" height="${height}"><title>任務 ${p.index + 1} · ${p.target}：${signed(p.delta)}</title></rect>`;
    })
    .join("");
  $("differenceChart").innerHTML =
    `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="每個任務 Emptiest 減 Nearest 的時間差">${differences}</svg>`;
  for (const node of document.querySelectorAll<SVGElement>("[data-task]"))
    node.onclick = () => selectTask(Number(node.dataset.task), true);
}
function orderedTasks() {
  const query = $<HTMLInputElement>("taskFilter").value.trim().toLowerCase();
  let rows = taskPairs.filter(
    (p) =>
      !query ||
      String(p.index + 1).includes(query) ||
      p.target.toLowerCase().includes(query),
  );
  if ($<HTMLSelectElement>("taskOrder").value === "gap")
    rows = [...rows].sort(
      (a, b) =>
        Math.abs(b.delta ?? 0) - Math.abs(a.delta ?? 0) || a.index - b.index,
    );
  return rows;
}
function renderTasks() {
  const rows = orderedTasks();
  $("taskCountLabel").textContent =
    `${rows.length} / ${taskPairs.length} ${resultMode === "independent" ? "個獨立 Target" : "個任務"}`;
  $("taskTable").innerHTML =
    `<thead><tr><th>${resultMode === "independent" ? "Target #" : "任務"}</th><th>請求目標</th><th class="nearest">Nearest</th><th class="emptiest">Emptiest</th>${hasRandom() ? '<th class="random">Random</th>' : ""}<th>E − N</th>${hasRandom() ? "<th>R − N</th>" : ""}<th></th></tr></thead><tbody>${rows.map((p) => `<tr data-task-row="${p.index}" class="${p.index === selectedTask ? "selected" : ""}"><td>${p.index + 1}</td><td>${escape(p.target)}</td><td>${finished(p.nearest) ? seconds(p.nearest!.cycle_ms) : p.nearest ? "未完成" : "未執行"}</td><td>${finished(p.emptiest) ? seconds(p.emptiest!.cycle_ms) : p.emptiest ? "未完成" : "未執行"}</td>${hasRandom() ? `<td>${seconds(randomTask(p)?.cycle_ms)}</td>` : ""}<td class="${color(p.delta)}">${signed(p.delta)}</td>${hasRandom() ? `<td>${signed(randomDelta(p))}</td>` : ""}<td><button data-select-task="${p.index}">看差異 →</button></td></tr>`).join("")}</tbody>`;
  for (const row of $("taskTable").querySelectorAll<HTMLElement>(
    "[data-task-row]",
  ))
    row.onclick = () => selectTask(Number(row.dataset.taskRow));
}
function selectTask(index: number, scroll = false) {
  selectedTask = index;
  renderCharts();
  renderTasks();
  renderTaskDetail();
  if (scroll)
    $("taskTable")
      .querySelector(`[data-task-row="${index}"]`)
      ?.scrollIntoView({ block: "nearest" });
}
const horizontal = (t: Task | undefined) =>
  t ? (t.duration_ms.empty_xy ?? 0) + (t.duration_ms.loaded_xy ?? 0) : null;
const handling = (t: Task | undefined) =>
  t
    ? (t.duration_ms.empty_vertical ?? 0) +
      (t.duration_ms.loaded_vertical ?? 0) +
      (t.duration_ms.grip_release ?? 0)
    : null;
function renderTaskDetail() {
  const p = taskPairs.find((p) => p.index === selectedTask);
  if (!p) return;
  const n = p.nearest,
    e = p.emptiest,
    valid = p.delta != null;
  if (resultMode === "independent") {
    renderIndependentDetail(p);
    return;
  }
  $("detailTitle").textContent = `任務 ${p.index + 1} · ${p.target}`;
  const finding = !valid
    ? "至少一邊尚未完成，不能比較本次總時間。"
    : p.delta === 0
      ? "兩種策略本次總時間相同。"
      : `${p.delta! > 0 ? "Nearest" : "Emptiest"} 本次少用 ${seconds(Math.abs(p.delta!))}。`;
  const rows: [string, string, string][] = [
    ["任務開始深度", n ? String(n.depth) : "—", e ? String(e.depth) : "—"],
    ["開始所在 stack", n?.source ?? "—", e?.source ?? "—"],
    [
      "Blocker 搬移",
      n ? `${n.blocker_relocations} 次` : "—",
      e ? `${e.blocker_relocations} 次` : "—",
    ],
    ["取箱階段", seconds(n?.retrieval_ms), seconds(e?.retrieval_ms)],
    ["歸還階段", seconds(n?.return_ms), seconds(e?.return_ms)],
    ["水平動作", seconds(horizontal(n)), seconds(horizontal(e))],
    ["升降 / 取放動作", seconds(handling(n)), seconds(handling(e))],
    ["本次總時間", seconds(n?.cycle_ms), seconds(e?.cycle_ms)],
    ["結果狀態", n?.outcome ?? "未執行", e?.outcome ?? "未執行"],
  ];
  const r = randomTask(p);
  const randomValues = [
    r ? String(r.depth) : "—",
    r?.source ?? "—",
    r ? `${r.blocker_relocations} 次` : "—",
    seconds(r?.retrieval_ms),
    seconds(r?.return_ms),
    seconds(horizontal(r)),
    seconds(handling(r)),
    seconds(r?.cycle_ms),
    r?.outcome ?? "未執行",
  ];
  const observations: string[] = [];
  if (valid) {
    const components: [string, number][] = [
      ["取箱階段", e!.retrieval_ms! - n!.retrieval_ms!],
      ["歸還階段", e!.return_ms! - n!.return_ms!],
    ];
    const largest = components.sort(
      (a, b) => Math.abs(b[1]) - Math.abs(a[1]),
    )[0];
    observations.push(
      largest[1] === 0
        ? "取箱與歸還的階段成本皆相同。"
        : `較大的階段差出現在${largest[0]}：Emptiest − Nearest = ${signed(largest[1])}。`,
    );
    if (n!.depth !== e!.depth)
      observations.push(
        `開始時深度已不同（${n!.depth} / ${e!.depth}），兩邊先前累積的庫存狀態不同。`,
      );
    else
      observations.push(
        `本次開始深度相同（${n!.depth}）；仍可從搬移次數與移動成本觀察差異。`,
      );
    if (n!.cumulative_ms != null && e!.cumulative_ms != null)
      observations.push(
        `截至本次，累積差值為 ${signed(e!.cumulative_ms - n!.cumulative_ms)}。`,
      );
  }
  $("taskDetail").innerHTML =
    `<div class="task-finding ${color(p.delta)}">${finding}</div><p class="detail-context">診斷個案：同一請求，但庫存與 Robot 起始位置可能已不同。</p><table class="detail-table"><thead><tr><th>觀察項目</th><th class="nearest">Nearest</th><th class="emptiest">Emptiest</th>${hasRandom() ? '<th class="random">Random</th>' : ""}</tr></thead><tbody>${rows.map(([label, nValue, eValue], i) => `<tr><td>${label}</td><td>${escape(nValue)}</td><td>${escape(eValue)}</td>${hasRandom() ? `<td>${escape(randomValues[i])}</td>` : ""}</tr>`).join("")}</tbody></table><p class="breakdown-note">階段與動作是同一總時間的兩種拆法，不能相加。</p><div class="task-replay"><h3>需要理解搬運過程？</h3><p>只播放這個任務，播完即停止。</p>${activePolicies()
      .map(
        (policy) =>
          `<button class="${cls(policy)}" data-task-replay="${policy}" ${!runs[policy]?.tasks[p.index] ? "disabled" : ""}>${name(policy)} · 本次 3D ↗</button>`,
      )
      .join(
        "",
      )}</div><div class="task-observations"><h3>從數值讀到什麼</h3>${observations.map((text) => `<p>${escape(text)}</p>`).join("") || "<p>請先查看執行狀態；缺少的成本不會當成 0。</p>"}</div>`;
  for (const button of $("taskDetail").querySelectorAll<HTMLButtonElement>(
    "[data-task-replay]",
  ))
    button.onclick = () =>
      void openReplay(button.dataset.taskReplay as Policy).catch(
        showReplayError,
      );
}

$("run").onclick = () =>
  void perform(async () => {
    const frozen = structuredClone(definition());
    $("run").textContent = "正在執行比較…";
    message(`正在執行固定設定的 ${frozen.treatments.length} 種策略…`);
    if (frozen.mode === "independent") {
      if (frozen.target === "all")
        await loadIndependentEvaluation(await api("/evaluations", {}));
      else {
        const artifacts: Artifact[] = [];
        for (const policy of POLICIES)
          artifacts.push(
            await api("/trials", { target: frozen.target, policy }),
          );
        await loadIndependent(artifacts);
      }
    } else {
      matrix = undefined;
      if (frozen.case_id === "matrix")
        await loadMatrix(
          await api("/persistent/matrices", { seeds: frozen.seeds }),
        );
      else {
        const result = await api("/persistent/comparisons", {
          seeds: frozen.seeds,
          tasks: frozen.tasks,
          case_id: frozen.case_id ?? "original",
          include_random: frozen.treatments.includes(RANDOM),
          policy_seed: frozen.policy_seed ?? 0,
        });
        await loadComparison(result);
      }
      if (frozen.seeds.length > 1) showStudy(true);
    }
    displayedDefinition = frozen;
    applyDefinition(frozen);
    try {
      const saved = saveDefinition(
        $<HTMLInputElement>("definitionName").value,
        frozen,
        location.pathname + location.search,
      );
      renderDefinitions();
      $<HTMLInputElement | HTMLSelectElement>("savedDefinitions").value =
        saved.id;
    } catch (error) {
      message(`結果已保存；本機設定快照無法保存：${error}`, true);
    }
  });
for (const id of [
  "taskCount",
  "workloadSeed",
  "seedCount",
  "target",
  "experimentMode",
  "caseId",
  "includeRandom",
  "policySeed",
])
  $(id).oninput = updatePlan;
$("caseId").onchange = () => {
  const c = $<HTMLSelectElement>("caseId").value;
  $<HTMLInputElement>("taskCount").value = c === "H500" ? "500" : "100";
  updatePlan();
};
$("taskOrder").onchange = renderTasks;
$("taskFilter").oninput = renderTasks;
$("toggleSetup").onclick = () =>
  document.body.classList.toggle("settings-open");
$("toggleDetails").onclick = () =>
  document.body.classList.toggle("details-open");

async function init() {
  fixture = await api("/fixture");
  for (const target of Object.values(fixture.config.stacks)
    .flatMap((stack) => stack.bins)
    .sort()) {
    const option = document.createElement("option");
    option.value = target;
    option.textContent = target;
    $("target").append(option);
  }
  $<HTMLInputElement | HTMLSelectElement>("target").value = "B00";
  updatePlan();
  try {
    renderDefinitions();
  } catch (error) {
    message(String(error), true);
  }
  const q = new URLSearchParams(location.search),
    id = q.get("comparison");
  if (q.has("matrix"))
    await perform(async () =>
      loadMatrix(
        await api(
          "/persistent/studies/" + encodeURIComponent(q.get("matrix")!),
        ),
        q.get("case") ?? undefined,
        q.has("seed") ? Number(q.get("seed")) : undefined,
      ),
    );
  else if (id)
    await perform(async () => {
      await loadComparison(
        await api("/persistent/studies/" + encodeURIComponent(id)),
        q.has("seed") ? Number(q.get("seed")) : undefined,
      );
      if (!q.has("seed") && study!.pairs.length > 1) showStudy(true);
    });
  else if (q.has("targets"))
    await perform(async () =>
      loadIndependentEvaluation(
        await api("/evaluations/" + encodeURIComponent(q.get("targets")!)),
      ),
    );
  else if (q.has("retrieval"))
    await perform(async () => {
      const ids = [
        q.get("retrieval")!,
        ...(q.get("peer") ? [q.get("peer")!] : []),
      ];
      const values = await Promise.all(
        ids.map(async (id) => {
          const artifact = await validateArtifact(
            await api("/runs/" + encodeURIComponent(id)),
          );
          if (artifact.manifest.run_id !== id)
            throw Error("Artifact 身分與引用不符。");
          return artifact;
        }),
      );
      await loadIndependent(values);
    });
}
void init().catch((error) => message(String(error), true));

const dialog = $<HTMLDialogElement>("sceneDialog");
function closeScene() {
  replayToken++;
  playing = false;
  dialog.close();
  viewer?.renderer.setAnimationLoop(null);
}
$("closeScene").onclick = closeScene;
dialog.oncancel = () => closeScene();
async function ensureViewer(config: Config, snapshot: Snapshot) {
  if (viewer && JSON.stringify(viewer.config) !== JSON.stringify(config)) {
    viewer.dispose();
    viewer = undefined;
  }
  if (!viewer) {
    const { Viewer } = await import("./viewer");
    viewer = new Viewer($("viewport"), config, snapshot, (id) => {
      if (
        !trace &&
        $<HTMLSelectElement>("experimentMode").value === "independent"
      ) {
        $<HTMLSelectElement>("target").value = id;
        viewer!.selected = id;
        viewer!.update(viewer!.snapshot, viewer!.pose);
        updatePlan();
      }
    });
  }
  viewer.renderer.setAnimationLoop(() => {
    viewer!.controls.update();
    viewer!.renderer.render(viewer!.scene, viewer!.camera);
  });
  viewer.resize();
  return viewer;
}
function showReplayError(error: unknown) {
  playing = false;
  trace = undefined;
  $("viewport").style.visibility = "hidden";
  $("replayStatus").textContent =
    error instanceof Error ? error.message : String(error);
  $<HTMLButtonElement>("play").disabled = true;
}
function paintReplay() {
  if (!trace || !replayTask || !viewer) return;
  const atEnd = relativeTime >= replayDuration;
  const seq =
    relativeTime === 0
      ? replayTask.start_seq
      : atEnd && replayTask.end_seq != null
        ? replayTask.end_seq
        : undefined;
  const state = stateAt(trace, replayTask.start_t + relativeTime, seq);
  viewer.selected = replayTask.target;
  viewer.update(state.snapshot, state.pose);
  const phase = state.snapshot.active?.phase;
  const phases: Record<string, string> = {
    MoveXY: "水平移動",
    LowerEmptyGripper: "降下空夾具",
    Grip: "抓取箱子",
    RaiseLoaded: "提起箱子",
    LowerLoaded: "放下箱子",
    Release: "釋放箱子",
    RetractEmptyGripper: "收回空夾具",
    empty_xy: "空車水平移動",
    loaded_xy: "載箱水平移動",
    empty_vertical: "空車升降",
    loaded_vertical: "載箱升降",
    grip: "抓取箱子",
    release: "放置箱子",
    grip_release: "抓取 / 放置",
  };
  $("phase").textContent = atEnd
    ? replayTask.outcome === "completed"
      ? "本次任務結束"
      : `中斷停止 · ${replayTask.outcome} · ${replayTask.reason ?? trace.summary.reason}`
    : relativeTime === 0
      ? "本次任務起點"
      : phase
        ? (phases[phase] ?? phase)
        : "任務交接";
  $("clock").textContent =
    `本次 ${seconds(relativeTime)} / ${seconds(replayDuration)}`;
  $<HTMLInputElement>("timeline").value = String(relativeTime);
  $("custody").textContent =
    `機器人載箱：${state.snapshot.robot.cargo ?? "無"} · 工作站：${state.snapshot.ws ?? "無"}`;
  $("play").textContent = playing ? "Ⅱ 暫停" : "▶ 播放本次任務";
}
async function openReplay(policy: Policy) {
  if (resultMode === "independent") {
    await openIndependentReplay(policy);
    return;
  }
  const run = runs[policy];
  let task = run?.tasks.find((t) => t.index === selectedTask);
  if (!run || !task) throw Error("此策略尚未開始這個任務。");
  const token = ++replayToken;
  playing = false;
  trace = undefined;
  replayPolicy = policy;
  replayTask = task;
  relativeTime = 0;
  if (!dialog.open) dialog.showModal();
  $("replayPolicies").hidden = false;
  $("replayControls").hidden = false;
  $("viewport").style.visibility = "hidden";
  $("dialogTitle").textContent = `任務 ${task.index + 1} · ${task.target}`;
  $("dialogSubtitle").textContent =
    `${name(policy)} · 只播放本次取箱與歸還流程`;
  $("replayStatus").textContent = "正在準備本次重播…";
  $<HTMLButtonElement>("play").disabled = true;
  $("replayTaskLabel").textContent =
    `第 ${task.index + 1} / ${taskPairs.length} 個任務`;
  if (task.outcome !== "completed")
    task = { ...task, reason: run.summary.reason };
  replayTask = task;
  $<HTMLButtonElement>("previousTask").disabled = task.index === 0;
  $<HTMLButtonElement>("nextTask").disabled =
    task.index === taskPairs.length - 1;
  const buttons = [
    ...dialog.querySelectorAll<HTMLButtonElement>("[data-replay-policy]"),
  ];
  buttons.forEach((button) => {
    button.disabled = true;
    button.classList.toggle("active", button.dataset.replayPolicy === policy);
  });
  try {
    let artifact = traceCache.get(run.run_id);
    if (!artifact) {
      const result = await api(
        "/persistent/runs/" + encodeURIComponent(run.run_id) + "/replay",
        {},
      );
      if (
        result.status !== "verified" ||
        (await hash(result.expected)) !== (await hash(run.digests)) ||
        (await hash(result.actual)) !== (await hash(run.digests))
      )
        throw Error(
          `無法重播這次結果：${result.reason ?? "結果不一致"}。已保存的比較數值仍可閱讀。`,
        );
      artifact = await validateTransientTrace(result.trace);
      traceCache.set(run.run_id, artifact);
    }
    if (token !== replayToken || !dialog.open) return;
    await ensureViewer(
      artifact.manifest.fixture,
      artifact.records[0].snapshot!,
    );
    if (token !== replayToken || !dialog.open) {
      if (!dialog.open) viewer?.renderer.setAnimationLoop(null);
      return;
    }
    trace = artifact;
    replayDuration = Math.max(
      0,
      (task.end_t ?? run.summary.stop_t) - task.start_t,
    );
    $<HTMLInputElement>("timeline").max = String(replayDuration);
    $<HTMLButtonElement>("play").disabled = replayDuration === 0;
    $("viewport").style.visibility = "visible";
    $("replayStatus").textContent =
      task.outcome === "completed"
        ? "本次任務 · 播完即停止"
        : `中斷紀錄 · ${task.outcome} · ${run.summary.reason}`;
    paintReplay();
  } finally {
    if (token === replayToken)
      buttons.forEach(
        (button) =>
          (button.disabled = !runs[
            button.dataset.replayPolicy as Policy
          ]?.tasks.some((t) => t.index === selectedTask)),
      );
  }
}
for (const button of dialog.querySelectorAll<HTMLButtonElement>(
  "[data-replay-policy]",
))
  button.onclick = () =>
    void openReplay(button.dataset.replayPolicy as Policy).catch(
      showReplayError,
    );
$("previewInitial").onclick = () =>
  void (async () => {
    ++replayToken;
    playing = false;
    trace = undefined;
    replayTask = undefined;
    if (!dialog.open) dialog.showModal();
    const caseId = $<HTMLSelectElement>("caseId").value;
    const initial =
      $<HTMLSelectElement>("experimentMode").value === "persistent" &&
      caseId !== "original" &&
      caseId !== "matrix"
        ? await api("/persistent/fixtures/" + encodeURIComponent(caseId))
        : fixture;
    $("replayPolicies").hidden = true;
    $("replayControls").hidden = true;
    $("dialogTitle").textContent = "共同初始配置";
    $("dialogSubtitle").textContent = "兩種策略都從這個庫存狀態開始。";
    $("replayStatus").textContent =
      `${Object.values(initial.config.stacks as Config["stacks"]).flatMap((s) => s.bins).length} bins`;
    const scene = await ensureViewer(initial.config, initial.snapshot);
    scene.selected = "";
    scene.update(initial.snapshot, initial.snapshot.robot);
    $("viewport").style.visibility = "visible";
  })().catch(showReplayError);
$("layer").onchange = () => {
  if (viewer) {
    viewer.cutaway = Number($<HTMLSelectElement>("layer").value);
    viewer.update(viewer.snapshot, viewer.pose);
  }
};
$("top").onclick = () => viewer?.top();
$("camera").onclick = () => viewer?.home();
$("timeline").oninput = () => {
  playing = false;
  relativeTime = Number($<HTMLInputElement>("timeline").value);
  paintReplay();
};
$("play").onclick = () => {
  if (!trace) return;
  if (relativeTime >= replayDuration) relativeTime = 0;
  playing = !playing;
  paintReplay();
};
$("reset").onclick = () => {
  playing = false;
  relativeTime = 0;
  paintReplay();
};
for (const [id, step] of [
  ["previousTask", -1],
  ["nextTask", 1],
] as const)
  $(id).onclick = () => {
    if (selectedTask == null) return;
    selectTask(selectedTask + step, true);
    void openReplay(replayPolicy).catch(showReplayError);
  };
let previousFrame = performance.now();
function tick(now: number) {
  if (playing && dialog.open && trace) {
    relativeTime = Math.min(
      replayDuration,
      relativeTime +
        Math.min(100, now - previousFrame) *
          Number($<HTMLSelectElement>("speed").value),
    );
    if (relativeTime >= replayDuration) playing = false;
    paintReplay();
  }
  previousFrame = now;
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);

function setResultLabels() {
  const independent = resultMode === "independent";
  const legend = $("cumulativeChart").parentElement!.querySelector(".legend")!;
  legend.innerHTML = activePolicies()
    .map(
      (policy) =>
        `<span><i class="dot ${cls(policy)}"></i>${name(policy)}</span>`,
    )
    .join("");
  for (const button of document.querySelectorAll<HTMLButtonElement>(
    "[data-replay-policy]",
  ))
    button.hidden = !activePolicies().includes(
      button.dataset.replayPolicy as Policy,
    );
  $("overallLabel").textContent = independent
    ? "獨立取箱配對結果"
    : "Trajectory 整體差異";
  $("costChartTitle").textContent = independent
    ? "各 Target 獨立取箱成本"
    : "差距如何累積";
  $("deltaChartTitle").textContent = independent
    ? "各 Target 配對差值"
    : "每個任務的成本差";
  $("comparisonScope").textContent = independent
    ? "固定 Target 的描述性比較，不將不同 Target 視為隨機場域重複"
    : "同一序列內的任務彼此相關；這批結果不代表一般性的策略優劣";
  $("rowHeading").textContent = independent
    ? "逐 Target 獨立配對"
    : "逐任務配對比較";
  $("showStudy").hidden = independent || !study;
  $("showTrajectory").hidden = independent || !study;
  $("studyOverview").hidden = true;
  $("comparisonResults").hidden = false;
}
function showStudy(show: boolean) {
  if (resultMode !== "persistent" || !study) return;
  $("studyOverview").hidden = !show;
  $("comparisonResults").hidden = show;
  if (!show) renderTaskDetail();
  $("showStudy").classList.toggle("active", show);
  $("showTrajectory").classList.toggle("active", !show);
  $("workspaceTitle").textContent = show
    ? "Study Overview · 跨 Seed 配對"
    : "Selected Trajectory · 策略比較";
  $("context").textContent = show
    ? `${study.tasks_per_trajectory} 任務 / Trajectory · ${study.seeds.length} seeds · ${study.seeds.length * activePolicies().length} 條 Trajectories`
    : `${study.tasks_per_trajectory} 個相同請求 · workload seed ${pair?.seed} · 每個任務包含取箱與歸還`;
  if (show) {
    $("detailTitle").textContent = "Study · 配對單位";
    $("taskDetail").innerHTML =
      '<div class="detail-empty"><h3>先讀跨 Seed 的總時間差</h3><p>每一列是一個相同 workload 下的 Trajectory 配對。平均與 SD 只使用完整合法配對。</p><p>選擇一條 Trajectory 後再診斷 Task。極端 Task 不代表策略的一般效果。</p></div>';
    const q = new URLSearchParams(location.search);
    q.delete("seed");
    history.replaceState(null, "", "/?" + q);
  } else if (pair && study.pairs.length > 1) {
    renderTaskDetail();
    const q = new URLSearchParams(location.search);
    q.set("seed", String(pair.seed));
    history.replaceState(null, "", "/?" + q);
  }
}
$("showStudy").onclick = () => showStudy(true);
$("showTrajectory").onclick = () => showStudy(false);
function renderStudy() {
  renderFactors();
  if (!study) return;
  const summary = study.summary;
  $("studyFinding").textContent =
    `${summary.valid_pairs} / ${summary.planned_pairs} 個有效 Nearest / Emptiest Trajectory 配對 · 平均總時間差（Emptiest − Nearest）：${signed(summary.delta_ms.mean)} · 跨 Seed SD：${summary.delta_ms.sd == null ? "樣本不足，無法估計" : seconds(summary.delta_ms.sd)}`;
  const randomStats = study.summary.contrasts?.[RANDOM];
  if (hasRandom())
    $("studyFinding").textContent +=
      `；Random − Nearest：n=${randomStats?.n ?? 0}，平均 ${signed(randomStats?.mean)}，跨 Seed SD：${randomStats?.sd == null ? "樣本不足" : seconds(randomStats.sd)}`;
  $("studyTable").innerHTML =
    `<thead><tr><th>Seed</th><th class="nearest">Nearest 總時間</th><th class="emptiest">Emptiest 總時間</th>${hasRandom() ? '<th class="random">Random 總時間</th>' : ""}<th>E − N</th>${hasRandom() ? "<th>R − N</th>" : ""}<th>狀態 / 選取</th></tr></thead><tbody>${study.pairs
      .map(
        (p) =>
          `<tr><td>${p.seed}</td>${activePolicies()
            .map(
              (policy) =>
                `<td>${seconds(p.slots.find((s) => s.policy === policy)?.summary?.completion_ms)}</td>`,
            )
            .join(
              "",
            )}<td>${p.eligible ? signed(p.delta_ms) : "—"}</td>${hasRandom() ? `<td>${signed(p.contrasts?.find((c) => c.policy === RANDOM)?.delta_ms)}</td>` : ""}<td><button data-trajectory="${p.seed}">${p.eligible ? "查看 Trajectory" : "不完整 · 查看原因"}</button>${p.slots.some((s) => s.run_id && unavailableRuns.has(s.run_id)) ? "<small>子結果目前不可用 · 歷史配對保留</small>" : ""}${[...p.excluded_reasons, ...(p.contrasts ?? []).flatMap((c) => c.excluded_reasons)].map((reason) => `<small>${escape(reason)}</small>`).join("")}</td></tr>`,
      )
      .join("")}</tbody>`;
  for (const button of $("studyTable").querySelectorAll<HTMLButtonElement>(
    "[data-trajectory]",
  ))
    button.onclick = () =>
      void perform(async () => {
        if (matrix) {
          const c = matrix.studies.find(
            (e: any) => e.study.experiment_id === study!.experiment_id,
          ).case_id;
          await loadMatrix(matrix, c, Number(button.dataset.trajectory));
        } else {
          await loadComparison(study!, Number(button.dataset.trajectory));
          showStudy(false);
        }
      });
}
function artifactTask(artifact: Artifact, index: number): Task {
  const manifest = artifact.manifest,
    summary = artifact.summary;
  const source =
    Object.entries(manifest.fixture.stacks).find(([, stack]) =>
      stack.bins.includes(manifest.target),
    )?.[0] ?? "—";
  return {
    index,
    target: manifest.target,
    source,
    depth: manifest.original_depth,
    start_t: 0,
    end_t: summary.stop_t,
    start_seq: 0,
    end_seq: summary.last_trustworthy_seq,
    retrieval_ms: summary.completion_ms,
    return_ms: null,
    cycle_ms: summary.completion_ms,
    cumulative_ms: null,
    blocker_relocations: summary.blocker_transfers,
    duration_ms: summary.duration_ms,
    outcome: summary.outcome,
    reason: summary.reason,
  };
}
async function loadIndependent(
  values: unknown[],
  targets?: string[],
  url?: string,
  reasons: string[] = [],
  excludedTargets: string[] = [],
) {
  const artifacts = await Promise.all(values.map(validateArtifact));
  const ordered =
    targets ?? [...new Set(artifacts.map((a) => a.manifest.target))].sort();
  const mapped: Partial<Record<Policy, Artifact>>[] = ordered.map(() => ({}));
  for (const artifact of artifacts) {
    const index = ordered.indexOf(artifact.manifest.target),
      policy = artifact.manifest.policy as Policy;
    if (index < 0 || !POLICIES.includes(policy) || mapped[index][policy])
      throw Error("獨立取箱結果的 Target / Policy 身分不一致。");
    mapped[index][policy] = artifact;
  }
  for (const members of mapped) {
    const n = members.nearest_stack_v1,
      e = members.emptiest_stack_v1;
    if (n && e) {
      const controls = (a: Artifact) =>
        Object.fromEntries(
          [
            "initial_hash",
            "target",
            "model",
            "stops",
            "source",
            "original_depth",
          ].map((key) => [key, a.manifest[key]]),
        );
      if (
        n.manifest.run_id === e.manifest.run_id ||
        (await hash(controls(n))) !== (await hash(controls(e)))
      )
        throw Error("獨立取箱的初始狀態、Target 或停止條件不同，不能配對。");
    }
  }
  matrix = undefined;
  $("factorOverview").hidden = true;
  resultMode = "independent";
  independentArtifacts = mapped;
  study = undefined;
  pair = undefined;
  runs = {};
  traceCache.clear();
  closeScene();
  taskPairs = ordered.map((target, index) => {
    const nearest = mapped[index].nearest_stack_v1
        ? artifactTask(mapped[index].nearest_stack_v1!, index)
        : undefined,
      emptiest = mapped[index].emptiest_stack_v1
        ? artifactTask(mapped[index].emptiest_stack_v1!, index)
        : undefined;
    return {
      index,
      target,
      nearest,
      emptiest,
      delta:
        !excludedTargets.includes(target) &&
        finished(nearest) &&
        finished(emptiest)
          ? emptiest!.cycle_ms! - nearest!.cycle_ms!
          : null,
    };
  });
  selectedTask = 0;
  displayedDefinition = {
    schema: "asrs-experiment-definition-v2",
    mode: "independent",
    target: ordered.length === 1 ? ordered[0] : "all",
    tasks: 1,
    seeds: [],
    scenario: "top-access-grid27-v1",
    case_id: "original",
    treatments: [...POLICIES] as Definition["treatments"],
  };
  applyDefinition(displayedDefinition);
  const first = artifacts[0],
    peer = artifacts[1];
  independentResultUrl =
    url ??
    (first
      ? "/?" +
        new URLSearchParams({
          retrieval: first.manifest.run_id,
          ...(peer ? { peer: peer.manifest.run_id } : {}),
        })
      : "/?mode=independent");
  history.replaceState(null, "", independentResultUrl);
  $("emptyState").hidden = true;
  $("workspaceTitle").textContent = "Independent Retrieval · 獨立取箱";
  $("context").textContent =
    `${ordered.length} 個 Target · 每個 Target / Policy 都從相同初始配置重置 · 工作站 Release 即完成`;
  const valid = taskPairs.filter((p) => p.delta != null).length;
  $("scopeBadge").textContent = `${valid} / ${ordered.length} 有效配對`;
  $("scopeBadge").classList.toggle("incomplete", valid !== ordered.length);
  $<HTMLInputElement | HTMLSelectElement>("taskOrder").value = "sequence";
  $<HTMLInputElement | HTMLSelectElement>("taskFilter").value = "";
  setResultLabels();
  renderOverall();
  renderCharts();
  renderTasks();
  renderTaskDetail();
  updatePlan();
  message(
    reasons.length
      ? reasons.join("；")
      : valid !== ordered.length
        ? "至少一個 Target 缺少合法完整配對；不完整結果只供檢視，不產生整體排名。"
        : "",
    valid !== ordered.length,
  );
}
type IndependentEvaluation = {
  schema: string;
  experiment_id: string;
  pairs: {
    target: string;
    valid: boolean;
    excluded_reasons: string[];
    slots: {
      policy: Policy;
      run_id: string | null;
      replayable: boolean;
      evidence_digest: string | null;
    }[];
  }[];
};
async function loadIndependentEvaluation(index: IndependentEvaluation) {
  if (index.schema !== "asrs-experiment-v1")
    throw Error("不是有效的獨立取箱比較。");
  const artifacts: Artifact[] = [],
    reasons: string[] = [];
  await Promise.all(
    index.pairs.flatMap((p) =>
      p.slots.map(async (slot) => {
        if (!slot.run_id || !slot.replayable) return;
        try {
          const artifact = await validateArtifact(
            await api("/runs/" + encodeURIComponent(slot.run_id)),
          );
          if (
            artifact.manifest.run_id !== slot.run_id ||
            artifact.manifest.target !== p.target ||
            artifact.manifest.policy !== slot.policy ||
            artifact.evidence_digest !== slot.evidence_digest
          )
            throw Error("Artifact 與結果索引不符");
          artifacts.push(artifact);
        } catch (error) {
          reasons.push(`${p.target} / ${name(slot.policy)}：${error}`);
        }
      }),
    ),
  );
  reasons.push(
    ...index.pairs.flatMap((p) =>
      p.excluded_reasons.map((reason) => p.target + "：" + reason),
    ),
  );
  await loadIndependent(
    artifacts,
    index.pairs.map((p) => p.target),
    "/?targets=" + encodeURIComponent(index.experiment_id),
    reasons,
    index.pairs.filter((p) => !p.valid).map((p) => p.target),
  );
}
function renderIndependentOverall() {
  const valid = taskPairs.every((p) => p.delta != null),
    count = taskPairs.length;
  const totals = POLICIES.map((policy) => {
    const rows = independentArtifacts.map((a) => a[policy]);
    return {
      completed: rows.filter((a) => a?.summary.outcome === "completed").length,
      time: rows.every((a) => a?.summary.outcome === "completed")
        ? rows.reduce((sum, a) => sum + a!.summary.completion_ms!, 0)
        : null,
      blockers: rows.some(Boolean)
        ? rows.reduce((sum, a) => sum + (a?.summary.blocker_transfers ?? 0), 0)
        : null,
    };
  });
  const [n, e] = totals,
    delta = valid ? e.time! - n.time! : null;
  $("overallFinding").textContent = valid
    ? `固定 ${count} 個 Target 的描述性比較；不推論隨機場域母體。`
    : "未完整配對，不判定整體優劣；缺失成本不當成 0。";
  const rows = [
    ["取箱時間合計", seconds(n.time), seconds(e.time), signed(delta)],
    [
      "每 Target 平均",
      seconds(n.time == null ? null : n.time / count),
      seconds(e.time == null ? null : e.time / count),
      signed(delta == null ? null : delta / count),
    ],
    [
      "已觀察 Blocker 搬移",
      n.blockers ?? "—",
      e.blockers ?? "—",
      valid ? String(e.blockers! - n.blockers!) : "—",
    ],
    [
      "完成 / 預定",
      `${n.completed} / ${count}`,
      `${e.completed} / ${count}`,
      `${taskPairs.filter((p) => p.delta != null).length} 有效配對`,
    ],
  ];
  $("overallTable").innerHTML =
    `<thead><tr><th>獨立取箱指標</th><th class="nearest">● Nearest</th><th class="emptiest">● Emptiest</th><th>Emptiest − Nearest</th></tr></thead><tbody>${rows.map((row) => `<tr>${row.map((value) => `<td>${value}</td>`).join("")}</tr>`).join("")}</tbody>`;
}
function renderIndependentCharts() {
  const w = 500,
    h = 145,
    left = 44,
    top = 12,
    bottom = 25,
    plotW = 440,
    plotH = h - top - bottom,
    count = taskPairs.length;
  const x = (i: number) => left + ((i + 0.5) / count) * plotW,
    max = Math.max(
      1,
      ...taskPairs.flatMap((p) => [
        p.nearest?.cycle_ms ?? 0,
        p.emptiest?.cycle_ms ?? 0,
      ]),
    ),
    y = (v: number) => top + plotH - (v / max) * plotH;
  let costs = `<path d="M${left} ${top}V${h - bottom}H490" fill="none" stroke="#d6e2f1"/><text x="${left - 5}" y="${top + 7}" text-anchor="end">${(max / 1000).toFixed(0)}s</text>`;
  for (const p of taskPairs)
    for (const [side, t] of [
      [-1, p.nearest],
      [1, p.emptiest],
    ] as const)
      if (finished(t))
        costs += `<rect data-task="${p.index}" class="delta-bar ${side === -1 ? "nearest" : "emptiest"}" x="${x(p.index) + (side === -1 ? -Math.min(15, plotW / count / 3) : 1)}" y="${y(t!.cycle_ms!)}" width="${Math.min(14, plotW / count / 3) - 1}" height="${h - bottom - y(t!.cycle_ms!)}"><title>${p.target} · ${side === -1 ? "Nearest" : "Emptiest"} ${seconds(t!.cycle_ms)}</title></rect>`;
  const extent = Math.max(1, ...taskPairs.map((p) => Math.abs(p.delta ?? 0))),
    mid = top + plotH / 2;
  let delta = `<line x1="44" x2="490" y1="${mid}" y2="${mid}" stroke="#ccdbee"/><text x="38" y="${top + 7}" text-anchor="end">+${(extent / 1000).toFixed(0)}s</text><text x="38" y="${h - bottom}" text-anchor="end">−${(extent / 1000).toFixed(0)}s</text>`;
  for (const p of taskPairs) {
    if (p.delta != null) {
      const height = Math.max(
        1,
        (Math.abs(p.delta) / extent) * (plotH / 2 - 3),
      );
      delta += `<rect data-task="${p.index}" class="delta-bar ${color(p.delta)} ${selectedTask === p.index ? "selected" : ""}" x="${x(p.index) - Math.min(12, plotW / count / 3)}" y="${p.delta >= 0 ? mid - height : mid}" width="${Math.min(24, (plotW / count) * 0.7)}" height="${height}"><title>${p.target} · ${signed(p.delta)}</title></rect>`;
    }
    if (count <= 5 || p.index % 5 === 0) {
      costs += `<text x="${x(p.index)}" y="140" text-anchor="middle">${p.target}</text>`;
      delta += `<text x="${x(p.index)}" y="140" text-anchor="middle">${p.target}</text>`;
    }
  }
  $("cumulativeChart").innerHTML =
    `<svg viewBox="0 0 ${w} ${h}" aria-label="各 Target 獨立成本">${costs}</svg>`;
  $("differenceChart").innerHTML =
    `<svg viewBox="0 0 ${w} ${h}" aria-label="各 Target 配對差值">${delta}</svg>`;
  for (const node of document.querySelectorAll<SVGElement>("[data-task]"))
    node.onclick = () => selectTask(Number(node.dataset.task), true);
}
function renderIndependentDetail(p: TaskPair) {
  $("detailTitle").textContent = `Target ${p.target} · 獨立取箱`;
  const rows = [
    ["原始深度", p.nearest?.depth ?? "—", p.emptiest?.depth ?? "—"],
    ["原始 stack", p.nearest?.source ?? "—", p.emptiest?.source ?? "—"],
    [
      "Blocker 搬移",
      p.nearest?.blocker_relocations ?? "—",
      p.emptiest?.blocker_relocations ?? "—",
    ],
    ["取箱時間", seconds(p.nearest?.cycle_ms), seconds(p.emptiest?.cycle_ms)],
    [
      "水平動作",
      seconds(horizontal(p.nearest)),
      seconds(horizontal(p.emptiest)),
    ],
    [
      "升降 / 取放",
      seconds(handling(p.nearest)),
      seconds(handling(p.emptiest)),
    ],
    ["結果狀態", p.nearest?.outcome ?? "缺失", p.emptiest?.outcome ?? "缺失"],
  ];
  $("taskDetail").innerHTML =
    `<div class="task-finding ${color(p.delta)}">${p.delta == null ? "未完整配對，不比較總成本" : p.delta === 0 ? "兩種策略取箱時間相同" : `${p.delta > 0 ? "Nearest" : "Emptiest"} 少用 ${seconds(Math.abs(p.delta))}`}</div><p class="detail-context">相同初始 World，送達工作站即完成；不含 Return / 最後 Retract。</p><table class="detail-table"><thead><tr><th>觀察項目</th><th class="nearest">Nearest</th><th class="emptiest">Emptiest</th></tr></thead><tbody>${rows.map((row) => `<tr>${row.map((v) => `<td>${escape(v)}</td>`).join("")}</tr>`).join("")}</tbody></table><p class="breakdown-note">動作成本是取箱時間的拆解；中斷時只列已完成動作，不補造剩餘成本。</p><div class="task-replay"><h3>查看取箱決策與搬運</h3>${POLICIES.map((policy) => `<button class="${cls(policy)}" data-task-replay="${policy}" ${!independentArtifacts[p.index]?.[policy] ? "disabled" : ""}>${name(policy)} · 本次 3D ↗</button>`).join("")}</div><div class="task-observations">${POLICIES.map(
      (policy) => {
        const a = independentArtifacts[p.index]?.[policy];
        return a
          ? `<p>${name(policy)}：${escape(a.summary.outcome)} · ${escape(a.summary.reason)}；${a.records
              .filter((r) => r.kind === "decision")
              .map(
                (r) =>
                  `${escape(r.bin)} 的候選：${(r.candidates ?? []).map((c) => `${escape(c.stack)} (free ${c.free}, distance ${c.distance})`).join(" / ")}`,
              )
              .join("；")}</p>`
          : "";
      },
    ).join("")}</div>`;
  for (const button of $("taskDetail").querySelectorAll<HTMLButtonElement>(
    "[data-task-replay]",
  ))
    button.onclick = () =>
      void openReplay(button.dataset.taskReplay as Policy).catch(
        showReplayError,
      );
}
async function openIndependentReplay(policy: Policy) {
  const artifact = independentArtifacts[selectedTask ?? 0]?.[policy];
  if (!artifact) throw Error("此策略沒有可讀取的 Artifact。");
  const token = ++replayToken;
  playing = false;
  trace = undefined;
  replayPolicy = policy;
  replayTask = artifactTask(artifact, selectedTask ?? 0);
  relativeTime = 0;
  if (!dialog.open) dialog.showModal();
  $("viewport").style.visibility = "hidden";
  $("replayPolicies").hidden = false;
  $("replayControls").hidden = false;
  $("dialogTitle").textContent =
    `Target ${artifact.manifest.target} · Independent Retrieval`;
  $("dialogSubtitle").textContent =
    `${name(policy)} · 工作站 Release 即完成，無 Return / 最後 Retract`;
  $("replayTaskLabel").textContent = `Target ${artifact.manifest.target}`;
  $<HTMLButtonElement>("previousTask").disabled = selectedTask === 0;
  $<HTMLButtonElement>("nextTask").disabled =
    selectedTask === taskPairs.length - 1;
  for (const button of dialog.querySelectorAll<HTMLButtonElement>(
    "[data-replay-policy]",
  )) {
    button.disabled =
      !independentArtifacts[selectedTask ?? 0]?.[
        button.dataset.replayPolicy as Policy
      ];
    button.classList.toggle("active", button.dataset.replayPolicy === policy);
  }
  await ensureViewer(artifact.manifest.fixture, artifact.records[0].snapshot!);
  if (token !== replayToken || !dialog.open) return;
  trace = artifact;
  replayDuration = artifact.summary.stop_t;
  $<HTMLInputElement>("timeline").max = String(replayDuration);
  $<HTMLButtonElement>("play").disabled = replayDuration === 0;
  $("replayStatus").textContent =
    artifact.summary.outcome === "completed"
      ? "取箱紀錄 · 工作站 Release 即完成"
      : `中斷紀錄 · ${artifact.summary.outcome} · ${artifact.summary.reason}`;
  $("viewport").style.visibility = "visible";
  paintReplay();
}

async function loadMatrix(value: any, caseId?: string, seed?: number) {
  if (value.schema !== "asrs-persistent-matrix-v1")
    throw Error("Unsupported matrix");
  const { artifact_digest, ...payload } = value;
  if ((await hash(payload)) !== artifact_digest)
    throw Error("Matrix hash mismatch");
  matrix = value;
  const entry =
    value.studies.find((s: any) => s.case_id === caseId) ?? value.studies[0];
  await loadComparison(entry.study, seed);
  showStudy(
    seed === undefined ||
      pair!.slots.some((s) => s.run_id && unavailableRuns.has(s.run_id)),
  );
  const q = new URLSearchParams({
    matrix: value.experiment_id,
    case: entry.case_id,
  });
  if (seed !== undefined) q.set("seed", String(seed));
  history.replaceState(null, "", "/?" + q);
  renderFactors();
}
function renderFactors() {
  const effect = (v: number | null) =>
    v == null ? "—" : `${v > 0 ? "+" : ""}${(v / 1000).toFixed(3)} s`;
  $("factorOverview").hidden = !matrix;
  if (!matrix) return;
  $("factorOverview").innerHTML =
    `<p>跨 Scenario · ${matrix.summary.valid_pairs} / ${matrix.summary.planned_trajectories / 2} 有效配對 · Reference 共用。條件式 95% seed-block bootstrap CI；非全因子研究。</p><table><thead><tr><th>Case</th><th>Δ / request</th><th>95% CI / request</th><th>n</th><th>Δ − Reference / request</th><th>95% CI · contrast n</th></tr></thead><tbody>${matrix.studies
      .map((entry: any) => {
        const c = entry.case_id,
          e = matrix.analysis.per_request_ms[c],
          s = matrix.analysis.sensitivity[c];
        return `<tr><td><button data-case="${escape(c)}">${escape(c)}</button></td><td>${effect(e.mean)}</td><td>${e.ci95 ? e.ci95.map((v: number) => effect(v)).join(" … ") : "樣本不足"}</td><td>${e.n}</td><td>${s ? effect(s.mean / (c === "H500" ? 1 : entry.study.tasks_per_trajectory)) : "共同對照"}</td><td>${s ? (s.ci95 ? s.ci95.map((v: number) => effect(v / (c === "H500" ? 1 : entry.study.tasks_per_trajectory))).join(" … ") : "樣本不足") + ` · n=${s.n}` : "—"}</td></tr>`;
      })
      .join("")}</tbody></table>`;
  for (const b of $("factorOverview").querySelectorAll<HTMLButtonElement>(
    "[data-case]",
  ))
    b.onclick = () =>
      void perform(async () => loadMatrix(matrix, b.dataset.case));
}
