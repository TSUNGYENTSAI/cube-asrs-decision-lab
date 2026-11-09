import './style.css';
import {hash, stateAt, validateTransientTrace, type Artifact, type Config, type Snapshot} from './evidence';
import type {Viewer} from './viewer';

type Policy = 'nearest_stack_v1' | 'emptiest_stack_v1';
type Task = {
  index:number; target:string; source:string; depth:number; start_t:number; end_t:number|null;
  start_seq:number; end_seq:number|null; retrieval_ms:number|null; return_ms:number|null;
  cycle_ms:number|null; cumulative_ms:number|null; blocker_relocations:number;
  duration_ms:Record<string,number>; outcome:string;
};
type Run = {
  schema:string; run_id:string; result_digest:string; spec_digest:string;
  specification:{policy:Policy; generator:{seed:number}; scenario:Config; workload:string[]; [key:string]:unknown};
  summary:{outcome:string; reason:string; planned:number; completed:number; completion_ms:number|null; stop_t:number; blocker_relocations:number};
  tasks:Task[]; digests:Record<string,string>;
};
type Slot = {policy:Policy; run_id:string|null; result_digest:string|null; available:boolean; outcome:string; reason:string|null};
type Pair = {seed:number; eligible:boolean; excluded_reasons:string[]; slots:Slot[]};
type Comparison = {schema:string; experiment_id:string; tasks_per_trajectory:number; seeds:number[]; pairs:Pair[]};
type TaskPair = {index:number; target:string; nearest?:Task; emptiest?:Task; delta:number|null};
const POLICIES:Policy[]=['nearest_stack_v1','emptiest_stack_v1'];
const $=<T extends HTMLElement=HTMLElement>(id:string)=>document.getElementById(id) as T;
const name=(policy:Policy)=>policy==='nearest_stack_v1'?'Nearest':'Emptiest';
const cls=(policy:Policy)=>policy==='nearest_stack_v1'?'nearest':'emptiest';
const seconds=(value:number|null|undefined)=>value==null?'—':`${(value/1000).toFixed(1)} s`;
const signed=(value:number|null|undefined,unit=' s')=>value==null?'—':`${value>0?'+':''}${(value/1000).toFixed(1)}${unit}`;
const escape=(value:unknown)=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
const color=(delta:number|null)=>delta==null||delta===0?'neutral':delta>0?'nearest':'emptiest';
const finished=(task:Task|undefined)=>task?.outcome==='completed'&&task.cycle_ms!=null;

$('app').innerHTML=`<div class="shell">
<header><div class="brandmark">▦</div><div><h1>ASRS Research Lab</h1><p>同一批任務 · 兩種策略 · 直接比較</p></div><div class="header-purpose"><strong>一次執行，直接看差異</strong><p>整體成本 → 差距出現的位置 → 任務解釋</p></div><div class="header-actions"><button id="toggleSetup">設定</button><button id="toggleDetails">任務明細</button><span class="badge">Controlled comparison</span></div></header>
<main>
<aside class="card setup"><div class="setup-scroll"><div class="eyebrow">01 / 共同實驗條件</div><h2>設定一個比較</h2><p class="setup-intro">兩種策略從相同庫存開始，執行完全相同的請求。</p><label for="taskCount">共同任務數</label><input id="taskCount" type="number" min="1" max="100" step="1" value="100"><small>目前支援 1–100 個連續任務。</small><label for="workloadSeed">工作負載種子</label><input id="workloadSeed" type="number" step="1" value="0"><small>相同種子會產生相同的請求順序。</small><label>比較的策略</label><div class="policy-box"><div><i class="dot nearest"></i><strong>Nearest</strong><span>距離最近的合法 stack</span></div><div><i class="dot emptiest"></i><strong>Emptiest</strong><span>空位最多的合法 stack</span></div></div><details class="scenario"><summary>固定初始配置 · 27 bins</summary><p>3 × 3 stacks · 每 stack 容量 4<br>75% occupancy · 9 個空位<br>1 robot · 1 workstation</p><button id="previewInitial">查看初始配置 3D ↗</button></details><div class="lifecycle-note"><strong>每個任務都包含</strong><p>取箱 → 交付 → 歸還 → 完成收回<br>庫存持續演化，任務之間不重置。</p></div><details class="saved"><summary>重開已保存的比較</summary><form id="openForm"><input id="comparisonId" placeholder="Comparison ID" aria-label="Comparison ID"><button type="submit">開啟比較</button></form><div id="seedChoice" hidden><label for="savedSeed">保存研究中的 workload seed</label><select id="savedSeed"></select></div><small id="recordId"></small></details></div><div class="setup-actions"><p id="runPlan">100 個相同請求 × 2 種策略</p><button id="run" class="primary">▶ 執行兩種策略</button><small>一次產生配對結果，不需要分開執行。</small></div></aside>
<section class="card workspace"><div class="workspace-head"><div><div class="eyebrow">02 / 策略比較</div><h2 id="workspaceTitle">先比較，再追查差異</h2><p id="context">共同初始庫存 · 100 個相同請求 · Nearest vs Emptiest</p></div><span id="scopeBadge" class="scope-badge">等待執行</span></div><div id="message" role="status" hidden></div><div id="setupNotice" hidden>左側設定已變更；目前仍顯示上一次執行的結果。</div>
<div id="emptyState"><div class="comparison-flow"><div><span>共同工作負載</span><strong id="emptyCount">100 個任務</strong><small>固定初始配置與請求順序</small></div><span class="flow-arrow">→</span><div class="flow-policies"><strong class="nearest">● Nearest</strong><strong class="emptiest">● Emptiest</strong><small>各自執行同一批任務</small></div><span class="flow-arrow">→</span><div><span>一份配對結果</span><strong>直接比較</strong><small>同一任務，兩邊並排</small></div></div><div class="reading-guide"><article><b>01</b><h3>整體差多少？</h3><p>總時間、平均任務時間、搬移次數，以及實際完成數。</p></article><article><b>02</b><h3>差距何時出現？</h3><p>同一張累積時間圖放兩條策略曲線，再看每個任務的成本差。</p></article><article><b>03</b><h3>這個任務差在哪？</h3><p>選擇差距大的任務，先看兩邊的深度、搬移與成本分解，必要時再看 3D。</p></article></div><div class="empty-note">按下「執行兩種策略」，這裡會直接顯示比較結果；不需要再找另一個 run。</div></div>
<div id="comparisonResults" hidden><section class="overall"><div class="overall-heading"><h3>整體差異</h3><p id="overallFinding"></p></div><table id="overallTable"></table></section><div class="charts"><section><div class="chart-heading"><h3>差距如何累積</h3><div class="legend"><span><i class="dot nearest"></i>Nearest</span><span><i class="dot emptiest"></i>Emptiest</span></div></div><div id="cumulativeChart"></div></section><section><div class="chart-heading"><h3>每個任務的成本差</h3><small>Emptiest − Nearest</small></div><div id="differenceChart"></div></section></div><section class="task-section"><div class="task-heading"><div><h3>逐任務配對比較 <span id="taskCountLabel"></span></h3><p>點選任務讀取右側差異；藍色差值表示 Nearest 較快，橘色表示 Emptiest 較快。</p></div><div class="table-controls"><select id="taskOrder" aria-label="任務排序"><option value="gap">差距最大優先</option><option value="sequence">依任務順序</option></select><input id="taskFilter" placeholder="任務 / 箱號" aria-label="篩選任務"></div></div><div id="taskScroll" class="task-scroll"><table id="taskTable"></table></div></section></div></section>
<aside class="card details-panel"><div class="details-scroll"><div class="eyebrow">03 / 讀懂一個任務</div><h2 id="detailTitle">任務差異</h2><div id="taskDetail"><div class="detail-empty"><span>↙</span><h3>比較完成後，從一個任務開始</h3><p>系統會先選出成本差距最大的任務。你也可以點圖或表格選擇其他任務。</p><p>這裡閱讀的是「第幾個任務為何花這些時間」，不是模擬事件編號。</p></div></div></div></aside>
</main><footer><span>合成模擬時間 · 相同初始狀態與需求序列</span><span>同一序列內的任務彼此相關；這批結果不代表一般性的策略優劣</span></footer></div>
<dialog id="sceneDialog" class="scene-dialog"><div class="dialog-head"><div><h2 id="dialogTitle">任務 3D 檢視</h2><p id="dialogSubtitle"></p></div><button id="closeScene">關閉 ✕</button></div><div id="replayPolicies" class="replay-policies"><button data-replay-policy="nearest_stack_v1" class="nearest">● Nearest</button><button data-replay-policy="emptiest_stack_v1" class="emptiest">● Emptiest</button><span>切換策略仍檢視同一個任務，從任務起點播放。</span></div><div class="scene-toolbar"><label>顯示層數<select id="layer"><option value="4">全部</option><option value="1">底層</option><option value="2">1–2 層</option><option value="3">1–3 層</option></select></label><button id="top">俯視</button><button id="camera">重設視角</button><span id="replayStatus"></span></div><div id="viewport"></div><div id="replayControls" class="replay-controls"><div class="task-navigation"><button id="previousTask">← 上一個任務</button><strong id="replayTaskLabel"></strong><button id="nextTask">下一個任務 →</button></div><div class="replay-caption"><strong id="phase"></strong><span id="clock"></span></div><input id="timeline" type="range" min="0" max="1" value="0" step="1" aria-label="本次任務的播放時間"><div class="playback-actions"><button id="play">▶ 播放本次任務</button><button id="reset">重播本次</button><label>速度<select id="speed"><option value="1">1×</option><option value="10" selected>10×</option><option value="50">50×</option></select></label><span id="custody"></span></div></div></dialog>`;

let fixture:{config:Config;snapshot:Snapshot};
let study:Comparison|undefined, pair:Pair|undefined;
let runs:Partial<Record<Policy,Run>>={}, taskPairs:TaskPair[]=[], selectedTask:number|undefined;
let busy=false;
let viewer:Viewer|undefined, trace:Artifact|undefined, replayPolicy:Policy='nearest_stack_v1';
let playing=false, relativeTime=0, replayDuration=0, replayTask:Task|undefined, replayToken=0;
const traceCache=new Map<string,Artifact>();

async function api(path:string,body?:unknown){
  const response=await fetch('/api'+path,body===undefined?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await response.json();
  if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail??data));
  return data;
}
function message(text:string,error=false){$('message').hidden=!text;$('message').textContent=text;$('message').classList.toggle('error',error)}
async function perform(work:()=>Promise<void>){
  if(busy)return;busy=true;
  for(const id of ['run','taskCount','workloadSeed'])$<HTMLInputElement|HTMLButtonElement>(id).disabled=true;
  try{await work()}catch(error){message(error instanceof Error?error.message:String(error),true)}finally{busy=false;for(const id of ['run','taskCount','workloadSeed'])$<HTMLInputElement|HTMLButtonElement>(id).disabled=false;$('run').textContent='▶ 執行兩種策略'}
}
function updatePlan(){
  const tasks=$<HTMLInputElement>('taskCount').value,seed=$<HTMLInputElement>('workloadSeed').value;
  $('runPlan').textContent=`${tasks} 個相同請求 × 2 種策略`;$('emptyCount').textContent=`${tasks} 個任務`;
  if(!study)$('context').textContent=`共同初始庫存 · ${tasks} 個相同請求 · workload seed ${seed}`;
  $('setupNotice').hidden=!pair||(Number(tasks)===study!.tasks_per_trajectory&&Number(seed)===pair.seed);
}
async function readRun(slot:Slot):Promise<Run|undefined>{
  if(!slot.run_id||!slot.available)return undefined;
  const result:Run=await api('/s2/runs/'+encodeURIComponent(slot.run_id));
  const {result_digest,...payload}=result;
  if(result.schema!=='asrs-s2-result-v1'||await hash(payload)!==result_digest||result_digest!==slot.result_digest||result.specification.policy!==slot.policy)throw Error('保存的策略結果與比較記錄不一致。');
  return result;
}
async function loadComparison(value:Comparison,seed?:number){
  if(value.schema!=='asrs-s2-study-v1'||!value.pairs.length)throw Error('這不是有效的策略比較結果。');
  const chosen=value.pairs.find(p=>p.seed===seed)??value.pairs[0];
  const loaded=await Promise.all(chosen.slots.map(readRun));
  const next:Partial<Record<Policy,Run>>={};loaded.forEach(run=>{if(run)next[run.specification.policy]=run});
  if(next.nearest_stack_v1&&next.emptiest_stack_v1){
    const {policy:nPolicy,...nControls}=next.nearest_stack_v1.specification;
    const {policy:ePolicy,...eControls}=next.emptiest_stack_v1.specification;
    if(await hash(nControls)!==await hash(eControls))throw Error('兩種策略的初始配置或需求序列不同，不能配對比較。');
  }
  if(!loaded.some(Boolean))throw Error('比較已保存，但找不到可讀取的策略結果。');
  study=value;pair=chosen;runs=next;traceCache.clear();closeScene();
  const workload=(next.nearest_stack_v1??next.emptiest_stack_v1)!.specification.workload;
  taskPairs=workload.map((target,index)=>{
    const nearest=next.nearest_stack_v1?.tasks[index],emptiest=next.emptiest_stack_v1?.tasks[index];
    return {index,target,nearest,emptiest,delta:finished(nearest)&&finished(emptiest)?emptiest!.cycle_ms!-nearest!.cycle_ms!:null};
  });
  selectedTask=[...taskPairs].sort((a,b)=>Math.abs(b.delta??0)-Math.abs(a.delta??0))[0]?.index;
  $<HTMLInputElement>('taskCount').value=String(value.tasks_per_trajectory);$<HTMLInputElement>('workloadSeed').value=String(chosen.seed);
  $('emptyState').hidden=true;$('comparisonResults').hidden=false;
  $('workspaceTitle').textContent='同一批任務的策略比較';$('context').textContent=`${value.tasks_per_trajectory} 個相同請求 · workload seed ${chosen.seed} · 每個任務包含取箱與歸還`;
  $('scopeBadge').textContent=chosen.eligible?'配對完成':'比較未完整';$('scopeBadge').classList.toggle('incomplete',!chosen.eligible);
  $('recordId').textContent=value.experiment_id;
  $('seedChoice').hidden=value.pairs.length===1;$('savedSeed').replaceChildren();
  for(const p of value.pairs){const option=document.createElement('option');option.value=String(p.seed);option.textContent=`Workload seed ${p.seed}`;option.selected=p.seed===chosen.seed;$('savedSeed').append(option)}
  const q=new URLSearchParams({comparison:value.experiment_id});if(value.pairs.length>1)q.set('seed',String(chosen.seed));history.replaceState(null,'','/?'+q);
  renderOverall();renderCharts();renderTasks();renderTaskDetail();updatePlan();
  message(chosen.eligible?'':`這批比較尚未完整，不能判定整體成本優劣：${chosen.excluded_reasons.join('；')}`,!chosen.eligible);
}
function comparable(){return !!pair?.eligible&&runs.nearest_stack_v1?.summary.outcome==='completed'&&runs.emptiest_stack_v1?.summary.outcome==='completed'}
function renderOverall(){
  const n=runs.nearest_stack_v1?.summary,e=runs.emptiest_stack_v1?.summary;
  const valid=comparable(),delta=valid?e!.completion_ms!-n!.completion_ms!:null;
  if(delta==null)$('overallFinding').textContent='先查看兩邊完成數與失敗原因；不完整的執行不能直接排名。';
  else if(delta===0)$('overallFinding').textContent=`在這 ${study!.tasks_per_trajectory} 個請求下，兩種策略的總時間相同。`;
  else{
    const baseline=delta>0?e!.completion_ms!:n!.completion_ms!;
    const percent=baseline>0?`（${(Math.abs(delta)/baseline*100).toFixed(1)}%）`:'';
    $('overallFinding').textContent=`在這批請求下，${delta>0?'Nearest':'Emptiest'} 比 ${delta>0?'Emptiest':'Nearest'} 少用 ${seconds(Math.abs(delta))}${percent}。`;
  }
  const rows:[string,string,string,string][]=[
    ['總時間',seconds(n?.completion_ms),seconds(e?.completion_ms),signed(delta)],
    ['平均每個任務',valid?seconds(n!.completion_ms!/n!.completed):'—',valid?seconds(e!.completion_ms!/e!.completed):'—',valid?signed(delta!/study!.tasks_per_trajectory):'—'],
    ['Blocker 搬移',n?String(n.blocker_relocations):'—',e?String(e.blocker_relocations):'—',valid?`${e!.blocker_relocations-n!.blocker_relocations>0?'+':''}${e!.blocker_relocations-n!.blocker_relocations} 次`:'—'],
    ['完成 / 預定',`${n?.completed??0} / ${study!.tasks_per_trajectory}`,`${e?.completed??0} / ${study!.tasks_per_trajectory}`,valid?'兩邊完整':'未完整'],
  ];
  $('overallTable').innerHTML=`<thead><tr><th>比較指標</th><th class="nearest">● Nearest</th><th class="emptiest">● Emptiest</th><th>Emptiest − Nearest</th></tr></thead><tbody>${rows.map(([label,nValue,eValue,d])=>`<tr><td>${label}</td><td>${nValue}</td><td>${eValue}</td><td>${d}</td></tr>`).join('')}</tbody>`;
}
function renderCharts(){
  const count=study!.tasks_per_trajectory,w=500,h=145,left=44,right=12,top=12,bottom=24,plotH=h-top-bottom;
  const x=(index:number)=>left+index/Math.max(1,count)*(w-left-right);
  const max=Math.max(1,...taskPairs.flatMap(p=>[p.nearest?.cumulative_ms??0,p.emptiest?.cumulative_ms??0]));
  const y=(value:number)=>top+plotH-value/max*plotH;
  const axis=`<path d="M${left} ${top}V${h-bottom}H${w-right}" fill="none" stroke="#d6e2f1"/><text x="${left-6}" y="${top+6}" text-anchor="end">${(max/1000).toFixed(0)}s</text><text x="${left-6}" y="${h-bottom}" text-anchor="end">0</text><text x="${left}" y="${h-5}">0</text><text x="${w-right}" y="${h-5}" text-anchor="end">任務 ${count}</text>`;
  let cumulative=axis;
  for(const policy of POLICIES){
    const points=[`${x(0)},${y(0)}`,...(runs[policy]?.tasks??[]).filter(t=>t.cumulative_ms!=null).map(t=>`${x(t.index+1)},${y(t.cumulative_ms!)}`)];
    cumulative+=`<polyline class="${cls(policy)}-line" points="${points.join(' ')}"/>`;
  }
  if(selectedTask!=null){cumulative+=`<line class="selected-marker" x1="${x(selectedTask+1)}" x2="${x(selectedTask+1)}" y1="${top}" y2="${h-bottom}"/>`}
  cumulative+=taskPairs.map(p=>`<rect class="chart-hit" data-task="${p.index}" x="${x(p.index)}" y="${top}" width="${Math.max(1,(w-left-right)/count)}" height="${plotH}"><title>任務 ${p.index+1} · ${p.target}\nNearest ${seconds(p.nearest?.cumulative_ms)} / Emptiest ${seconds(p.emptiest?.cumulative_ms)}</title></rect>`).join('');
  $('cumulativeChart').innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="兩種策略的累積任務時間">${cumulative}</svg>`;
  const extent=Math.max(1,...taskPairs.map(p=>Math.abs(p.delta??0))),mid=top+plotH/2;
  let differences=`<line x1="${left}" x2="${w-right}" y1="${mid}" y2="${mid}" stroke="#c8d8eb"/><text x="${left-6}" y="${top+7}" text-anchor="end">+${(extent/1000).toFixed(0)}s</text><text x="${left-6}" y="${mid+3}" text-anchor="end">0</text><text x="${left-6}" y="${h-bottom}" text-anchor="end">−${(extent/1000).toFixed(0)}s</text><text x="${left}" y="${h-5}">任務 1</text><text x="${w-right}" y="${h-5}" text-anchor="end">${count}</text>`;
  differences+=taskPairs.map(p=>{
    if(p.delta==null)return '';
    const height=Math.max(1,Math.abs(p.delta)/extent*(plotH/2-3)),bx=x(p.index)+1,bw=Math.max(1,(w-left-right)/count-2);
    return `<rect data-task="${p.index}" class="delta-bar ${color(p.delta)} ${selectedTask===p.index?'selected':''}" x="${bx}" width="${bw}" y="${p.delta>=0?mid-height:mid}" height="${height}"><title>任務 ${p.index+1} · ${p.target}：${signed(p.delta)}</title></rect>`;
  }).join('');
  $('differenceChart').innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="每個任務 Emptiest 減 Nearest 的時間差">${differences}</svg>`;
  for(const node of document.querySelectorAll<SVGElement>('[data-task]'))node.onclick=()=>selectTask(Number(node.dataset.task),true);
}
function orderedTasks(){
  const query=$<HTMLInputElement>('taskFilter').value.trim().toLowerCase();
  let rows=taskPairs.filter(p=>!query||String(p.index+1).includes(query)||p.target.toLowerCase().includes(query));
  if($<HTMLSelectElement>('taskOrder').value==='gap')rows=[...rows].sort((a,b)=>Math.abs(b.delta??0)-Math.abs(a.delta??0)||a.index-b.index);
  return rows;
}
function renderTasks(){
  const rows=orderedTasks();$('taskCountLabel').textContent=`${rows.length} / ${taskPairs.length} 個任務`;
  $('taskTable').innerHTML=`<thead><tr><th>任務</th><th>請求目標</th><th class="nearest">Nearest</th><th class="emptiest">Emptiest</th><th>差值</th><th></th></tr></thead><tbody>${rows.map(p=>`<tr data-task-row="${p.index}" class="${p.index===selectedTask?'selected':''}"><td>${p.index+1}</td><td>${escape(p.target)}</td><td>${finished(p.nearest)?seconds(p.nearest!.cycle_ms):p.nearest?'未完成':'未執行'}</td><td>${finished(p.emptiest)?seconds(p.emptiest!.cycle_ms):p.emptiest?'未完成':'未執行'}</td><td class="${color(p.delta)}">${signed(p.delta)}</td><td><button data-select-task="${p.index}">看差異 →</button></td></tr>`).join('')}</tbody>`;
  for(const row of $('taskTable').querySelectorAll<HTMLElement>('[data-task-row]'))row.onclick=()=>selectTask(Number(row.dataset.taskRow));
}
function selectTask(index:number,scroll=false){
  selectedTask=index;renderCharts();renderTasks();renderTaskDetail();
  if(scroll)$('taskTable').querySelector(`[data-task-row="${index}"]`)?.scrollIntoView({block:'nearest'});
}
const horizontal=(t:Task|undefined)=>t?(t.duration_ms.empty_xy??0)+(t.duration_ms.loaded_xy??0):null;
const handling=(t:Task|undefined)=>t?(t.duration_ms.empty_vertical??0)+(t.duration_ms.loaded_vertical??0)+(t.duration_ms.grip_release??0):null;
function renderTaskDetail(){
  const p=taskPairs.find(p=>p.index===selectedTask);if(!p)return;
  const n=p.nearest,e=p.emptiest,valid=p.delta!=null;
  $('detailTitle').textContent=`任務 ${p.index+1} · ${p.target}`;
  const finding=!valid?'至少一邊尚未完成，不能比較本次總時間。':p.delta===0?'兩種策略本次總時間相同。':`${p.delta!>0?'Nearest':'Emptiest'} 本次少用 ${seconds(Math.abs(p.delta!))}。`;
  const rows:[string,string,string][]=[
    ['任務開始深度',n?String(n.depth):'—',e?String(e.depth):'—'],
    ['開始所在 stack',n?.source??'—',e?.source??'—'],
    ['Blocker 搬移',n?`${n.blocker_relocations} 次`:'—',e?`${e.blocker_relocations} 次`:'—'],
    ['取箱階段',seconds(n?.retrieval_ms),seconds(e?.retrieval_ms)],
    ['歸還階段',seconds(n?.return_ms),seconds(e?.return_ms)],
    ['水平動作',seconds(horizontal(n)),seconds(horizontal(e))],
    ['升降 / 取放動作',seconds(handling(n)),seconds(handling(e))],
    ['本次總時間',seconds(n?.cycle_ms),seconds(e?.cycle_ms)],
  ];
  const observations:string[]=[];
  if(valid){
    const components:[string,number][]=[['取箱階段',e!.retrieval_ms!-n!.retrieval_ms!],['歸還階段',e!.return_ms!-n!.return_ms!]];
    const largest=components.sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]))[0];
    observations.push(largest[1]===0?'取箱與歸還的階段成本皆相同。':`較大的階段差出現在${largest[0]}：Emptiest − Nearest = ${signed(largest[1])}。`);
    if(n!.depth!==e!.depth)observations.push(`開始時深度已不同（${n!.depth} / ${e!.depth}），兩邊先前累積的庫存狀態不同。`);
    else observations.push(`本次開始深度相同（${n!.depth}）；仍可從搬移次數與移動成本觀察差異。`);
    if(n!.cumulative_ms!=null&&e!.cumulative_ms!=null)observations.push(`截至本次，累積差值為 ${signed(e!.cumulative_ms-n!.cumulative_ms)}。`);
  }
  $('taskDetail').innerHTML=`<div class="task-finding ${color(p.delta)}">${finding}</div><p class="detail-context">同一個請求，兩條各自演化的庫存流程。</p><table class="detail-table"><thead><tr><th>觀察項目</th><th class="nearest">Nearest</th><th class="emptiest">Emptiest</th></tr></thead><tbody>${rows.map(([label,nValue,eValue])=>`<tr><td>${label}</td><td>${escape(nValue)}</td><td>${escape(eValue)}</td></tr>`).join('')}</tbody></table><p class="breakdown-note">階段與動作是同一總時間的兩種拆法，不能相加。</p><div class="task-replay"><h3>需要理解搬運過程？</h3><p>只播放這個任務，播完即停止。</p>${POLICIES.map(policy=>`<button class="${cls(policy)}" data-task-replay="${policy}" ${!runs[policy]?.tasks[p.index]?'disabled':''}>${name(policy)} · 本次 3D ↗</button>`).join('')}</div><div class="task-observations"><h3>從數值讀到什麼</h3>${observations.map(text=>`<p>${escape(text)}</p>`).join('')||'<p>請先查看執行狀態；缺少的成本不會當成 0。</p>'}</div>`;
  for(const button of $('taskDetail').querySelectorAll<HTMLButtonElement>('[data-task-replay]'))button.onclick=()=>void openReplay(button.dataset.taskReplay as Policy).catch(showReplayError);
}

$('run').onclick=()=>void perform(async()=>{
  const tasks=Number($<HTMLInputElement>('taskCount').value),seed=Number($<HTMLInputElement>('workloadSeed').value);
  if(!Number.isInteger(tasks)||tasks<1||tasks>100||!Number.isSafeInteger(seed))throw Error('請輸入 1–100 個任務與整數種子。');
  $('run').textContent='正在執行兩種策略…';message(`正在以相同的 ${tasks} 個請求執行 Nearest 與 Emptiest…`);
  const result=await api('/s2/comparisons',{seed,tasks});await loadComparison(result);
});
$('taskCount').oninput=updatePlan;$('workloadSeed').oninput=updatePlan;
$('taskOrder').onchange=renderTasks;$('taskFilter').oninput=renderTasks;
$('toggleSetup').onclick=()=>document.body.classList.toggle('settings-open');$('toggleDetails').onclick=()=>document.body.classList.toggle('details-open');
$('openForm').onsubmit=event=>{event.preventDefault();void perform(async()=>loadComparison(await api('/s2/studies/'+encodeURIComponent($<HTMLInputElement>('comparisonId').value.trim()))))};
$('savedSeed').onchange=()=>void perform(()=>loadComparison(study!,Number($<HTMLSelectElement>('savedSeed').value)));

async function init(){
  fixture=await api('/fixture');updatePlan();
  const q=new URLSearchParams(location.search),id=q.get('comparison')??q.get('study');
  if(id)await perform(async()=>loadComparison(await api('/s2/studies/'+encodeURIComponent(id)),q.has('seed')?Number(q.get('seed')):undefined));
}
void init().catch(error=>message(String(error),true));

const dialog=$<HTMLDialogElement>('sceneDialog');
function closeScene(){replayToken++;playing=false;dialog.close();viewer?.renderer.setAnimationLoop(null)}
$('closeScene').onclick=closeScene;dialog.oncancel=()=>closeScene();
async function ensureViewer(config:Config,snapshot:Snapshot){
  if(!viewer){const {Viewer}=await import('./viewer');viewer=new Viewer($('viewport'),config,snapshot,()=>{})}
  viewer.renderer.setAnimationLoop(()=>{viewer!.controls.update();viewer!.renderer.render(viewer!.scene,viewer!.camera)});
  viewer.resize();return viewer;
}
function showReplayError(error:unknown){playing=false;trace=undefined;$('viewport').style.visibility='hidden';$('replayStatus').textContent=error instanceof Error?error.message:String(error);$<HTMLButtonElement>('play').disabled=true}
function paintReplay(){
  if(!trace||!replayTask||!viewer)return;
  const atEnd=relativeTime>=replayDuration;
  const seq=relativeTime===0?replayTask.start_seq:atEnd&&replayTask.end_seq!=null?replayTask.end_seq:undefined;
  const state=stateAt(trace,replayTask.start_t+relativeTime,seq);
  viewer.selected=replayTask.target;viewer.update(state.snapshot,state.pose);
  const phase=state.snapshot.active?.phase;
  const phases:Record<string,string>={MoveXY:'水平移動',LowerEmptyGripper:'降下空夾具',Grip:'抓取箱子',RaiseLoaded:'提起箱子',LowerLoaded:'放下箱子',Release:'釋放箱子',RetractEmptyGripper:'收回空夾具',empty_xy:'空車水平移動',loaded_xy:'載箱水平移動',empty_vertical:'空車升降',loaded_vertical:'載箱升降',grip:'抓取箱子',release:'放置箱子',grip_release:'抓取 / 放置'};
  $('phase').textContent=atEnd?'本次任務結束':relativeTime===0?'本次任務起點':phase?(phases[phase]??phase):'任務交接';
  $('clock').textContent=`本次 ${seconds(relativeTime)} / ${seconds(replayDuration)}`;
  $<HTMLInputElement>('timeline').value=String(relativeTime);
  $('custody').textContent=`機器人載箱：${state.snapshot.robot.cargo??'無'} · 工作站：${state.snapshot.ws??'無'}`;
  $('play').textContent=playing?'Ⅱ 暫停':'▶ 播放本次任務';
}
async function openReplay(policy:Policy){
  const run=runs[policy],task=run?.tasks.find(t=>t.index===selectedTask);
  if(!run||!task)throw Error('此策略尚未開始這個任務。');
  const token=++replayToken;playing=false;trace=undefined;replayPolicy=policy;replayTask=task;relativeTime=0;
  if(!dialog.open)dialog.showModal();
  $('replayPolicies').hidden=false;$('replayControls').hidden=false;$('viewport').style.visibility='hidden';
  $('dialogTitle').textContent=`任務 ${task.index+1} · ${task.target}`;$('dialogSubtitle').textContent=`${name(policy)} · 只播放本次取箱與歸還流程`;
  $('replayStatus').textContent='正在準備本次重播…';$<HTMLButtonElement>('play').disabled=true;
  $('replayTaskLabel').textContent=`第 ${task.index+1} / ${taskPairs.length} 個任務`;
  $<HTMLButtonElement>('previousTask').disabled=task.index===0;$<HTMLButtonElement>('nextTask').disabled=task.index===taskPairs.length-1;
  const buttons=[...dialog.querySelectorAll<HTMLButtonElement>('[data-replay-policy]')];
  buttons.forEach(button=>{button.disabled=true;button.classList.toggle('active',button.dataset.replayPolicy===policy)});
  try{
    let artifact=traceCache.get(run.run_id);
    if(!artifact){
      const result=await api('/s2/runs/'+encodeURIComponent(run.run_id)+'/replay',{});
      if(result.status!=='verified'||await hash(result.expected)!==await hash(run.digests)||await hash(result.actual)!==await hash(run.digests))throw Error(`無法重播這次結果：${result.reason??'結果不一致'}。已保存的比較數值仍可閱讀。`);
      artifact=await validateTransientTrace(result.trace);traceCache.set(run.run_id,artifact);
    }
    if(token!==replayToken||!dialog.open)return;
    await ensureViewer(artifact.manifest.fixture,artifact.records[0].snapshot!);
    if(token!==replayToken||!dialog.open){if(!dialog.open)viewer?.renderer.setAnimationLoop(null);return}
    trace=artifact;replayDuration=Math.max(0,(task.end_t??run.summary.stop_t)-task.start_t);
    $<HTMLInputElement>('timeline').max=String(replayDuration);$<HTMLButtonElement>('play').disabled=replayDuration===0;
    $('viewport').style.visibility='visible';$('replayStatus').textContent='本次任務 · 播完即停止';paintReplay();
  }finally{if(token===replayToken)buttons.forEach(button=>button.disabled=!runs[button.dataset.replayPolicy as Policy]?.tasks.some(t=>t.index===selectedTask))}
}
for(const button of dialog.querySelectorAll<HTMLButtonElement>('[data-replay-policy]'))button.onclick=()=>void openReplay(button.dataset.replayPolicy as Policy).catch(showReplayError);
$('previewInitial').onclick=()=>void(async()=>{
  ++replayToken;playing=false;trace=undefined;replayTask=undefined;if(!dialog.open)dialog.showModal();
  $('replayPolicies').hidden=true;$('replayControls').hidden=true;$('dialogTitle').textContent='共同初始配置';$('dialogSubtitle').textContent='兩種策略都從這個庫存狀態開始。';$('replayStatus').textContent='27 bins · 75% occupancy';
  const scene=await ensureViewer(fixture.config,fixture.snapshot);scene.selected='';scene.update(fixture.snapshot,fixture.snapshot.robot);$('viewport').style.visibility='visible';
})().catch(showReplayError);
$('layer').onchange=()=>{if(viewer){viewer.cutaway=Number($<HTMLSelectElement>('layer').value);viewer.update(viewer.snapshot,viewer.pose)}};
$('top').onclick=()=>viewer?.top();$('camera').onclick=()=>viewer?.home();
$('timeline').oninput=()=>{playing=false;relativeTime=Number($<HTMLInputElement>('timeline').value);paintReplay()};
$('play').onclick=()=>{if(!trace)return;if(relativeTime>=replayDuration)relativeTime=0;playing=!playing;paintReplay()};
$('reset').onclick=()=>{playing=false;relativeTime=0;paintReplay()};
for(const [id,step] of [['previousTask',-1],['nextTask',1]] as const)$(id).onclick=()=>{if(selectedTask==null)return;selectTask(selectedTask+step,true);void openReplay(replayPolicy).catch(showReplayError)};
let previousFrame=performance.now();
function tick(now:number){if(playing&&dialog.open&&trace){relativeTime=Math.min(replayDuration,relativeTime+Math.min(100,now-previousFrame)*Number($<HTMLSelectElement>('speed').value));if(relativeTime>=replayDuration)playing=false;paintReplay()}previousFrame=now;requestAnimationFrame(tick)}
requestAnimationFrame(tick);
