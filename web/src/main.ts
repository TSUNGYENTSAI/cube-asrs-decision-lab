import './style.css';
import {mountEvaluation} from './evaluation';
import {Viewer} from './viewer';
import {validateArtifact,stateAt,type Artifact,type Config,type Snapshot} from './evidence';

const $=<T extends HTMLElement=HTMLElement>(id:string)=>document.getElementById(id) as T;
$('app').innerHTML=`<div class="shell"><header><div class="brandmark">▦</div><div><h1>ASRS Research Lab</h1><p>Single-target retrieval experiment</p></div><div class="study"><strong>One target. Two placement policies.</strong><p>Same initial scene · independent trials · inspect in place</p></div><a href="/s2.html" class="badge">Open S2 · Persistent research →</a></header>
<main><aside class="card setup"><div class="eyebrow">01 / Retrieval setup</div><h2>Choose a target</h2><p>One bin to the workstation.<br>Every trial starts from the same scene.</p><div class="fixture"><small>Fixed fixture · m1-grid27-v1</small><strong>3 × 3 stacks · max height 4</strong><p>27 bins · 75% occupancy · 9 free slots<br>1 robot R0 · 1 edge workstation W0</p></div><label for="target">1 &nbsp; Selected target</label><select id="target"></select><p id="targetHelp"></p><button id="initial">Select in initial scene</button><div class="random-row"><label for="seed">Seed</label><input id="seed" type="number" value="20261107"></div><button id="random">↻ Random Target</button><small id="randomInfo">No draw yet</small><label for="policy">2 &nbsp; Blocker placement policy</label><select id="policy"><option value="nearest_stack_v1">Nearest Stack</option><option value="emptiest_stack_v1">Emptiest Stack</option></select><p id="policyHelp"></p><div class="spacer"></div><button class="primary" id="run">▶ Run Trial</button><div id="evaluationActions"></div><small>Simulation uses synthetic time. WS Release completes the trial.</small></aside>
<section class="scene card"><div class="scene-head"><h2 id="sceneTitle">Initial scene</h2><p id="sceneSubtitle">Orbit to inspect · scroll to zoom · right drag to pan</p></div><div class="toolbar"><label for="layer">Show layers</label><select id="layer"><option value="1">1 · bottom</option><option value="2">1–2</option><option value="3">1–3</option><option value="4" selected>All 4</option></select><button id="camera">Reset camera</button><button id="top">Top view</button><span>Hidden bins retain custody</span></div><div id="viewport"></div><div class="replay"><div class="replay-top"><b id="phase">Awaiting a real artifact</b><span id="clock">t — · seq —</span></div><input id="timeline" type="range" min="0" max="1" value="0" step="1" disabled aria-label="Simulation time"><div class="replay-actions"><button id="play" disabled>▶ Play</button><button id="prev" disabled>← Seq</button><button id="next" disabled>Seq →</button><button id="reset" disabled>Reset Replay</button><select id="speed" aria-label="Playback speed"><option value="1">1×</option><option value="4">4×</option><option value="10" selected>10×</option></select></div></div></section>
<aside class="card results"><div class="eyebrow">02 / Recorded evidence</div><h2>Run & inspect</h2><div id="message" role="status">Connecting to local runner…</div><div id="runInfo"></div><div id="metrics"><p>Run a trial to see measured results.</p></div><div id="setupNotice"></div><h3>Decision / custody</h3><div id="inspector"><p>No recorded decisions yet.</p></div><details><summary>Open an existing artifact</summary><form id="openForm"><input id="runId" placeholder="Immutable run ID" aria-label="Run ID"><button>Open Run</button></form><label class="filelabel">Import run JSON <input id="import" type="file" accept=".json"></label><small>Unsupported or corrupt evidence is rejected.</small></details><div id="evaluationResults"></div></aside></main><footer><span>m1-grid27-v1 · m1-motion-v1 · constant-speed synthetic model</span><span>Fresh trial ≠ Reset Replay · Owner acceptance pending</span></footer></div>`;

let config:Config, initial:Snapshot,viewer:Viewer;
let artifact:Artifact|undefined,playing=false,t=0,explicitSeq:number|undefined,busy=false;
let selection:{seed:number,draw_index:number,resolved_target:string}|undefined;
let draw=0;
let lastSeed='';
let currentState:ReturnType<typeof stateAt>|undefined;
export async function api(path:string,body?:unknown){const response=await fetch('/api'+path,body===undefined?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!response.ok)throw Error(`${response.status}: ${await response.text()}`);return response.json()}
function error(e:unknown){$('message').textContent=e instanceof Error?e.message:String(e);$('message').className='error'}
function status(s:string){$('message').textContent=s;$('message').className=''}
export function setBusy(value:boolean){busy=value;for(const id of ['run','random','compare']){const el=$(id);if(el)(el as HTMLButtonElement).disabled=value}if(value)status('Executing fresh world…')}
function setupNotice(){const diff=artifact&&(artifact.manifest.target!==$<HTMLSelectElement>('target').value||artifact.manifest.policy!==$<HTMLSelectElement>('policy').value);$('setupNotice').textContent=diff?'Setup changed. Replay still shows the captured run above.':''}
function choose(id:string,manual=true){$<HTMLSelectElement>('target').value=id;if(manual)selection=undefined;const stack=Object.entries(config.stacks).find(([,s])=>s.bins.includes(id))!;const k=stack[1].bins.indexOf(id);$('targetHelp').textContent=`${id} · ${stack[0]} · original depth ${stack[1].bins.length-1-k}`;viewer.selected=artifact?.manifest.target??id;if(!artifact){viewer.cutaway=k+1;$<HTMLSelectElement>('layer').value=String(k+1)}viewer.update(viewer.snapshot,viewer.pose);setupNotice()}
export async function openArtifact(raw:unknown,autoplay=false){
  playing=false;
  // On rejection retain the last trusted scene. Never animate rejected data.
  const checked=await validateArtifact(raw);
  if(checked.manifest.fixture.id!==config.id)throw Error('Viewer supports only m1-grid27-v1');
  artifact=checked;viewer.pinSelected=true;t=0;explicitSeq=undefined;viewer.selected=artifact.manifest.target;
  viewer.cutaway=4;$<HTMLSelectElement>('layer').value='4';
  $<HTMLInputElement>('timeline').max=String(artifact.summary.stop_t);$<HTMLInputElement>('timeline').disabled=false;
  for(const id of ['play','prev','next','reset'])$<HTMLButtonElement>(id).disabled=false;
  $('sceneTitle').textContent=`${artifact.manifest.target} · ${artifact.manifest.policy=== 'nearest_stack_v1'?'Nearest':'Emptiest'}`;
  $('sceneSubtitle').textContent=`Immutable run ${artifact.manifest.run_id}`;
  $('runInfo').replaceChildren();const tag=document.createElement('p');tag.className='run-id';tag.textContent=artifact.manifest.run_id;$('runInfo').append(tag);
  const s=artifact.summary;
  $('metrics').innerHTML=`<div class="outcome ${s.outcome==='completed'?'success':'partial'}">${s.outcome} · ${s.valid?'valid evidence':'invalid evidence'}</div><div class="metric"><span>Retrieval completion</span><b>${s.completion_ms===null?'—':(s.completion_ms/1000).toFixed(1)+' s'}</b></div><div class="metric"><span>Blocker transfers</span><b>${s.blocker_transfers}</b></div><div class="metric"><span>Robot XY distance</span><b>${Object.values(s.xy_distance).reduce((a,b)=>a+b,0)} cells</b></div><small>Completed components · simulation time</small>${Object.entries(s.duration_ms).map(([k,v])=>`<div class="component"><span>${k.replaceAll('_',' ')}</span><b>${(v/1000).toFixed(1)} s</b></div>`).join('')}<p id="stopReason"></p>`;
  $('stopReason').textContent=s.reason;status(s.outcome==='completed'?'Recorded run ready. Playback reads this artifact.':`Partial / terminal run: ${s.outcome}. Playback stops at ${s.stop_t} ms.`);
  const params=new URLSearchParams(location.search);params.set('run',artifact.manifest.run_id);history.replaceState(null,'','?'+params);setupNotice();render();playing=autoplay;
}
function render(){
  if(!artifact)return;
  currentState=stateAt(artifact,t,explicitSeq);const {record,snapshot,pose}=currentState;
  viewer.update(snapshot,pose);$<HTMLInputElement>('timeline').value=String(currentState.t);
  $('clock').textContent=`t ${(currentState.t/1000).toFixed(3)} s · seq ${record.seq}`;
  $('phase').textContent=snapshot.active?`${snapshot.active.phase} · ${snapshot.active.bin}`:record.kind==='terminal'?artifact.summary.outcome:record.kind;
  const decision=artifact.records.findLast(r=>r.seq<=record.seq&&(r.kind==='decision'||r.kind==='rejection'));
  $('inspector').replaceChildren();const p=document.createElement('p');p.id='custody';p.textContent=`Cargo: ${snapshot.robot.cargo??'empty'} · WS: ${snapshot.ws??'empty'} · revision ${snapshot.revision}`;$('inspector').append(p);
  if(decision){const p=document.createElement('p');p.textContent=`${decision.bin} → ${decision.proposal??'none'} · ${decision.validation?.reason}`;$('inspector').append(p);const table=document.createElement('table');table.innerHTML='<thead><tr><th>Stack</th><th>Free</th><th>Dist</th><th>Key ↑</th></tr></thead><tbody>'+decision.candidates?.map(c=>`<tr class="${c.stack===decision.proposal?'chosen':''}"><td>${c.stack}</td><td>${c.free}</td><td>${c.distance}</td><td>${c.key.join(', ')}</td></tr>`).join('')+'</tbody>';$('inspector').append(table)}
  $('play').textContent=playing?'Ⅱ Pause':'▶ Play';
}
export async function openRun(id:string){try{await openArtifact(await api('/runs/'+encodeURIComponent(id)))}catch(e){error(e)}}
$('run').onclick=async()=>{if(busy)return;setBusy(true);try{const body={target:$<HTMLSelectElement>('target').value,policy:$<HTMLSelectElement>('policy').value,...(selection?{seed:selection.seed,draw_index:selection.draw_index}:{})};await openArtifact(await api('/trials',body),true)}catch(e){error(e)}finally{setBusy(false)}};
$('random').onclick=async()=>{if(busy)return;setBusy(true);try{const seed=$<HTMLInputElement>('seed').value;if(seed!==lastSeed){draw=0;lastSeed=seed}selection=await api(`/random-target?seed=${encodeURIComponent(seed)}&draw_index=${draw}`);choose(selection!.resolved_target,false);$('randomInfo').textContent=`Seed ${selection!.seed} · draw ${draw} · ${selection!.resolved_target}`;draw++;status('Resolved target saved for the next trial.')}catch(e){error(e)}finally{setBusy(false)}};
$('target').onchange=()=>choose($<HTMLSelectElement>('target').value);
$('policy').onchange=()=>{$('policyHelp').textContent=$<HTMLSelectElement>('policy').value==='nearest_stack_v1'?'Nearest source distance, then stack rank.':'Most free slots, then source distance and rank.';setupNotice()};$('policy').dispatchEvent(new Event('change'));
$('initial').onclick=()=>{artifact=undefined;viewer.pinSelected=false;currentState=undefined;playing=false;const params=new URLSearchParams(location.search);params.delete('run');history.replaceState(null,'',location.pathname+(params.size?'?'+params:''));$('sceneTitle').textContent='Initial scene';$('sceneSubtitle').textContent='Orbit to inspect · scroll to zoom · right drag to pan';$('runInfo').replaceChildren();$('metrics').innerHTML='<p>Run a trial to see measured results.</p>';$('inspector').replaceChildren();$('phase').textContent='Initial scene';$('clock').textContent='t — · seq —';for(const id of ['play','prev','next','reset','timeline'])$<HTMLButtonElement>(id).disabled=true;viewer.update(initial,initial.robot);choose($<HTMLSelectElement>('target').value,false);status('Select any initial bin with layer cutaway.')};
$('layer').onchange=()=>{viewer.cutaway=+$<HTMLSelectElement>('layer').value;viewer.update(viewer.snapshot,viewer.pose)};
$('camera').onclick=()=>viewer.home();$('top').onclick=()=>viewer.top();$('play').onclick=()=>{if(!artifact)return;if(t>=artifact.summary.stop_t){t=0;explicitSeq=undefined}playing=!playing;render()};
$('timeline').oninput=()=>{playing=false;explicitSeq=undefined;t=+$<HTMLInputElement>('timeline').value;render()};
function step(delta:number){if(!artifact)return;playing=false;const current=currentState?.record.seq??0;explicitSeq=Math.max(0,Math.min(artifact.records.length-1,current+delta));t=artifact.records[explicitSeq].t;render()}
$('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1);$('reset').onclick=()=>{playing=false;t=0;explicitSeq=undefined;render()};
$('openForm').onsubmit=e=>{e.preventDefault();void openRun($<HTMLInputElement>('runId').value)};
$('import').onchange=async()=>{const file=$<HTMLInputElement>('import').files?.[0];if(file)try{await openArtifact(JSON.parse(await file.text()))}catch(e){error(e)}};
let last=performance.now();function frame(time:number){if(artifact&&playing){explicitSeq=undefined;t=Math.min(artifact.summary.stop_t,t+(time-last)*+$<HTMLSelectElement>('speed').value);if(t>=artifact.summary.stop_t)playing=false;render()}last=time;requestAnimationFrame(frame)}requestAnimationFrame(frame);
async function init(){try{const data=await api('/fixture');config=data.config;initial=data.snapshot;viewer=new Viewer($('viewport'),config,initial,id=>choose(id));$<HTMLSelectElement>('target').innerHTML=Object.values(config.stacks).flatMap(s=>s.bins).map(id=>`<option>${id}</option>`).join('');choose('B00');await mountEvaluation({api,openRun,setBusy,error});status('Ready · real salabim runner connected.');const id=new URLSearchParams(location.search).get('run');if(id)await openRun(id);
// Read-only development inspection for browser evidence; no state mutation or runner access.
if(import.meta.env.DEV)Object.assign(window,{__ASRS_TEST__:{project:(id:string)=>viewer.projectBin(id),getState:()=>({artifact,t,seq:currentState?.record.seq,snapshot:viewer.snapshot,pose:viewer.pose,meshes:[...viewer.bins.entries()].map(([id,m])=>({id,visible:m.visible,position:m.position.toArray()})),camera:viewer.camera.position.toArray(),webgl:viewer.renderer.info.render.calls})}});
}catch(e){error(e)}}
void init();
