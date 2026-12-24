import "./operations.css";
import { OperationReplay, type Moment } from "./operationReplay";
import { Viewer } from "./viewer";

type Case = {
  name: string;
  index: { case_index: number; order?: number };
  runs: string[];
};
type Side = { run: string; replay: OperationReplay; viewer: Viewer };

const CASES: Record<string, string> = {
  "return-moment": "只改一次放回的位置",
  "sequence-moment": "只交換兩張訂單的順序",
  "batch-day": "訂單一次到齊",
  "no-repeats-day": "訂單一次到齊，27 張不重複",
  "busy-online-day": "訂單陸續進來，系統忙碌",
  "popular-items-day": "有熱門品項",
  "narrow-problem-nearest-wins": "小問題：只比搬移規則",
  "wide-problem-emptiest-wins": "大問題：順序與放回都放開",
};
const RUNS: Record<string, string> = {
  cheapest: "放回最近的空位",
  farther: "放回遠 3 秒的空位",
  "first-in-first-out": "先到先做：先拿下面的箱子",
  "upper-bin-first": "先拿上面的箱子",
  baseline: "基準：先到先做・放原位",
  free_return: "只放開放回：放最近",
  reorder: "只放開順序：省時優先",
  both: "兩條規則：省時優先・放最近",
  both_with_patience: "兩條規則＋等 10 分鐘優先",
  planner_finish: "Planner：最快完成",
  planner_waiting: "Planner：最少等待",
  rules_both: "兩條規則：省時優先・放最近",
  "order+relocate+place": "Planner：三個決策一起",
  "rollout-none": "Planner：不知道未來",
  "rollout-frequency_1000": "Planner：計數預測",
  "rollout-stale_1000": "Planner：過時的預測",
  "fifo+nearest+source": "Nearest（先到先做・放原位）",
  "fifo+emptiest+source": "Emptiest（先到先做・放原位）",
  "cheapest+nearest+cheapest": "Nearest（省時優先・放最近）",
  "cheapest+emptiest+cheapest": "Emptiest（省時優先・放最近）",
};
const PURPOSES = { blocker: "搬開擋路箱", target: "取目標箱", return: "放回" };
const SIDES = ["left", "right"] as const;

/** The exported package has no API: it reads the same runs from files. */
const FILES = import.meta.env.VITE_TRACE_ROOT as string | undefined;

document.querySelector("#app")!.innerHTML = `
<header><h1>營運日回放</h1>
<label>案例<select id="case"></select></label>
<label>左<select id="left"></select></label>
<label>右<select id="right"></select></label>
${FILES ? "" : `<a href="/">← 規則比較工作台</a>`}</header>
<p id="message" role="status">正在載入…</p>
<main>${SIDES.map((side) => `<section id="${side}Panel"><h2 id="${side}Name"></h2><div id="${side}View" class="view"></div><dl><div><dt>完成訂單</dt><dd id="${side}Orders"></dd></div><div><dt>翻箱次數</dt><dd id="${side}Digs"></dd></div><div><dt>等待中</dt><dd id="${side}Waiting"></dd></div></dl><p id="${side}Status"></p></section>`).join("")}</main>
<footer><button id="play" disabled>▶ 播放</button><button id="restart">重播</button><strong id="clock"></strong><input id="timeline" type="range" min="0" value="0" step="1" aria-label="播放時間"><label>速度<select id="speed">${[1, 5, 10, 30, 60, 120].map((v) => `<option value="${v}">${v}×</option>`).join("")}</select></label><button id="home">重設視角</button><button id="top">俯視</button></footer>`;

const $ = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T;
const cases = new Map<string, Case>();
let sides: Side[] = [];
let time = 0,
  start = 0,
  duration = 0,
  playing = false,
  loading = 0,
  /** Index of the view the user last touched; the other one copies its camera. */
  lead = 0;

async function get(path: string) {
  const response = await fetch(
    FILES
      ? FILES + (path || "/index") + ".json"
      : "/api/operations/traces" + path,
  );
  if (!response.ok) throw Error(`讀取軌跡失敗（${response.status}）`);
  return response.json();
}
function minutes(ms: number) {
  const seconds = Math.floor(ms / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
function options(ids: string[], names: Record<string, string>) {
  return ids.map((id) => new Option(names[id] ?? id, id));
}

function describe(replay: OperationReplay, state: Moment) {
  if (state.finished) return `全部完成：${minutes(replay.trace.completion_ms)}`;
  if (!state.serving || !state.motion) return "等待下一張訂單";
  const { order, bin } = state.serving;
  return `訂單 ${order + 1} · ${bin} · ${PURPOSES[state.motion.purpose]}`;
}

function paint() {
  sides.forEach(({ replay, viewer }, k) => {
    const id = SIDES[k];
    const state = replay.at(time);
    viewer.selected = state.serving?.bin ?? "";
    viewer.update(state.scene, state.pose);
    $(id + "Orders").textContent =
      `${state.delivered} / ${replay.trace.orders.length}`;
    $(id + "Digs").textContent = String(state.relocations);
    $(id + "Waiting").textContent = String(state.waiting);
    $(id + "Status").textContent = describe(replay, state);
  });
  $("clock").textContent = `${minutes(time)} / ${minutes(duration)}`;
  $<HTMLInputElement>("timeline").value = String(time);
  $("play").textContent = playing ? "Ⅱ 暫停" : "▶ 播放";
}

async function show(name: string, runs: string[], at?: number) {
  const token = ++loading;
  playing = false;
  $<HTMLButtonElement>("play").disabled = true;
  $("message").textContent = "正在載入並驗證軌跡…";
  $("message").hidden = false;
  const replays = await Promise.all(
    runs.map(async (run) =>
      OperationReplay.load(
        await get(`/${encodeURIComponent(name)}/${encodeURIComponent(run)}`),
      ),
    ),
  );
  if (token !== loading) return;
  for (const side of sides) side.viewer.dispose();
  $("rightPanel").hidden = runs.length < 2;
  sides = replays.map((replay, k) => {
    const container = $(SIDES[k] + "View");
    const { scene } = replay.at(0);
    const viewer = new Viewer(
      container,
      replay.trace.scenario,
      scene,
      () => {},
    );
    for (const event of ["pointerdown", "wheel"])
      container.addEventListener(event, () => (lead = k), { passive: true });
    $(SIDES[k] + "Name").textContent = RUNS[runs[k]] ?? runs[k];
    return { run: runs[k], replay, viewer };
  });
  lead = 0;
  // A case about one order starts there; everything before it is identical.
  const { order } = cases.get(name)!.index;
  start =
    order === undefined
      ? 0
      : replays[0].trace.rows.find((r) => r.order === order)!.start_ms;
  duration = Math.max(...replays.map((r) => r.trace.completion_ms));
  time = Math.min(Math.max(at ?? start, 0), duration);
  $<HTMLInputElement>("timeline").max = String(duration);
  $<HTMLSelectElement>("speed").value = order === undefined ? "60" : "5";
  $<HTMLButtonElement>("play").disabled = false;
  $("message").hidden = true;
  remember();
  paint();
}

/** Keep the address in step so that a storyboard can link to an exact shot. */
function remember() {
  const query = new URLSearchParams({ case: $<HTMLSelectElement>("case").value });
  sides.forEach((side, k) => query.set(SIDES[k], side.run));
  query.set("t", String(Math.round(time / 1000)));
  history.replaceState(null, "", "?" + query);
}

function fail(error: unknown) {
  playing = false;
  $("message").hidden = false;
  $("message").textContent =
    error instanceof Error ? error.message : String(error);
}
function chooseCase(name: string, left?: string | null, right?: string | null) {
  const { runs } = cases.get(name)!;
  $<HTMLSelectElement>("case").value = name;
  $("left").replaceChildren(...options(runs, RUNS));
  $("right").replaceChildren(...options(runs, RUNS), new Option("（不比較）", ""));
  $<HTMLSelectElement>("left").value =
    left && runs.includes(left) ? left : runs[0];
  $<HTMLSelectElement>("right").value =
    right === "" || (right && runs.includes(right)) ? right : runs.at(-1)!;
}
function reload(at?: number) {
  const right = $<HTMLSelectElement>("right").value;
  const runs = [$<HTMLSelectElement>("left").value, ...(right ? [right] : [])];
  void show($<HTMLSelectElement>("case").value, runs, at).catch(fail);
}

$("case").onchange = () => {
  chooseCase($<HTMLSelectElement>("case").value);
  reload();
};
for (const side of SIDES) $(side).onchange = () => reload(time);
$("play").onclick = () => {
  if (time >= duration) time = start;
  playing = !playing;
  if (!playing) remember();
  paint();
};
$("restart").onclick = () => {
  playing = false;
  time = start;
  remember();
  paint();
};
$("timeline").oninput = () => {
  playing = false;
  time = Number($<HTMLInputElement>("timeline").value);
  paint();
};
$("timeline").onchange = remember;
$("home").onclick = () => sides[lead]?.viewer.home();
$("top").onclick = () => sides[lead]?.viewer.top();

let previous = performance.now();
function tick(now: number) {
  if (playing) {
    const speed = Number($<HTMLSelectElement>("speed").value);
    time = Math.min(duration, time + Math.min(100, now - previous) * speed);
    if (time >= duration) playing = false;
    paint();
  }
  if (sides.length === 2) {
    const from = sides[lead].viewer,
      to = sides[1 - lead].viewer;
    to.camera.position.copy(from.camera.position);
    to.controls.target.copy(from.controls.target);
  }
  previous = now;
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);

async function init() {
  for (const item of (await get("")) as Case[]) cases.set(item.name, item);
  if (!cases.size)
    throw Error("還沒有軌跡。請先匯出到 artifacts/operations/traces/。");
  $("case").append(...options([...cases.keys()], CASES));
  const query = new URLSearchParams(location.search);
  const asked = query.get("case");
  const name = asked && cases.has(asked) ? asked : [...cases.keys()][0];
  chooseCase(name, query.get("left"), query.get("right"));
  reload(query.has("t") ? Number(query.get("t")) * 1000 : undefined);
}
void init().catch(fail);
