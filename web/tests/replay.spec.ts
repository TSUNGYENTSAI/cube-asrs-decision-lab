import {test,expect} from '@playwright/test';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import path from 'node:path';
const root=path.resolve('..');
const read=(name:string)=>JSON.parse(fs.readFileSync(path.join(root,'evidence',name+'.json'),'utf8'));
const state=(page:any)=>page.evaluate(()=> (window as any).__ASRS_TEST__.getState());
async function importArtifact(page:any,a:any){await page.locator('details').evaluate((el:any)=>el.open=true);await page.locator('#import').setInputFiles({name:'run.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(a))});}
async function seek(page:any,t:number){await page.locator('#timeline').fill(String(t));}

test('all 27 mesh picks with cutaway and orbit drag suppression',async({page})=>{
  await page.goto('/');await expect(page.locator('#message')).toContainText('Ready');
  await page.locator('#top').click();
  const fixture=await page.request.get('/api/fixture').then(r=>r.json());
  for(const stack of Object.values(fixture.config.stacks) as any[]){for(let k=0;k<stack.bins.length;k++){
    await page.locator('#layer').selectOption(String(k+1));
    const point=await page.evaluate((id)=> (window as any).__ASRS_TEST__.project(id),stack.bins[k]);
    await page.mouse.click(point.x,point.y);await expect(page.locator('#target')).toHaveValue(stack.bins[k]);
  }}
  const original=await page.locator('#target').inputValue();const canvas=page.locator('canvas').first();const rect=(await canvas.boundingBox())!;await page.mouse.move(rect.x+rect.width*.4,rect.y+rect.height*.5);await page.mouse.down();await page.mouse.move(rect.x+rect.width*.4+70,rect.y+rect.height*.5+30,{steps:8});await page.mouse.up();await expect(page.locator('#target')).toHaveValue(original);
  expect((await state(page)).webgl).toBeGreaterThan(0);
});

test('B00 both policies, phase boundaries, immutable replay and real 3D screenshots',async({page})=>{
  const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/');await expect(page.locator('#message')).toContainText('Ready');
  for(const [policy,time] of [['nearest_stack_v1',55000],['emptiest_stack_v1',67000]] as const){
    await page.locator('#target').selectOption('B00');await page.locator('#policy').selectOption(policy);
    const response=page.waitForResponse(r=>r.url().endsWith('/api/trials')&&r.request().method()==='POST');await page.locator('#run').click();const a=await (await response).json();
    await expect(page.locator('#message')).toContainText('Recorded run ready');await page.locator('#reset').click();expect(a.summary.completion_ms).toBe(time);
    const network:string[]=[];page.on('request',r=>{if(r.method()==='POST')network.push(r.url())});
    for(const phase of ['Grip','RaiseLoaded','Release']){
      const i=a.intervals.find((i:any)=>i.phase===phase);
      for(const t of [i.start,i.start+(i.due-i.start)/2,i.due]){
        await seek(page,t);const s=await state(page);const actual=a.records.findLast((r:any)=>r.t<=t);expect(s.snapshot).toEqual(actual.snapshot);
        expect(s.meshes.filter((m:any)=>m.visible&&m.id===s.snapshot.robot.cargo)).toHaveLength(s.snapshot.robot.cargo?1:0);
        if(s.snapshot.robot.cargo){const cargo=s.meshes.find((m:any)=>m.id===s.snapshot.robot.cargo);expect(cargo.position[2]).toBeCloseTo(s.pose.grip_z-.5)}
      }
    }
    const dock=a.intervals.find((i:any)=>i.phase==='MoveXY'&&i.to.xy[1]===-1);await seek(page,dock.due);expect((await state(page)).snapshot.ws).toBeNull();
    await seek(page,time);expect((await state(page)).snapshot.ws).toBe('B00');expect((await state(page)).snapshot.robot.cargo).toBeNull();
    fs.mkdirSync(path.join(root,'evidence/screenshots'),{recursive:true});await page.screenshot({path:path.join(root,`evidence/screenshots/${policy}-ws.png`),fullPage:true});
    await page.locator('#reset').click();await page.locator('#next').click();await page.locator('#prev').click();await page.locator('#target').selectOption('B26');await expect(page.locator('#setupNotice')).toContainText('Setup changed');expect((await state(page)).artifact.artifact_digest).toBe(a.artifact_digest);expect(network).toHaveLength(0);
  }
  expect(errors).toEqual([]);
});

test('partial stops with attached cargo; corrupt and unsupported artifacts rejected',async({page})=>{
  await page.goto('/');await expect(page.locator('#message')).toContainText('Ready');const partial=read('partial-mid-raise');await importArtifact(page,partial);await expect(page.locator('#message')).toContainText('Partial / terminal');await seek(page,3500);
  const s=await state(page);expect(s.snapshot.robot.cargo).toBe('B03');expect(s.snapshot.ws).toBeNull();expect(s.pose.grip_z).toBe(4.5);
  await page.screenshot({path:path.join(root,'evidence/screenshots/partial-mid-raise.png'),fullPage:true});
  await page.locator('#play').click();await page.waitForTimeout(500);expect((await state(page)).t).toBeLessThanOrEqual(3500);await page.locator('#play').click();
  const broken=structuredClone(partial);broken.intervals[1].from.grip_z=99;
  const canonical=(v:any):string=>Array.isArray(v)?'['+v.map(canonical).join(',')+']':v!==null&&typeof v==='object'?'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}':JSON.stringify(v);
  const {artifact_digest,...payload}=broken;broken.artifact_digest=createHash('sha256').update(canonical(payload)).digest('hex');
  await importArtifact(page,broken);await expect(page.locator('#message')).toContainText('Discontinuous phase pose');
  for(const change of ['schema','seq','hash']){const a=structuredClone(partial);if(change==='schema')a.manifest.schema='future';if(change==='seq')a.records[1].seq=999;if(change==='hash')a.records[0].snapshot.ws='B00';await importArtifact(page,a);await expect(page.locator('#message')).toHaveClass('error');expect((await state(page)).artifact.artifact_digest).toBe(partial.artifact_digest)}
});

test('seeded random selection and visible busy/error behavior',async({page})=>{
  await page.goto('/');await expect(page.locator('#message')).toContainText('Ready');await page.locator('#random').click();await expect(page.locator('#randomInfo')).toContainText('draw 0');const target=await page.locator('#target').inputValue();
  const response=page.waitForResponse(r=>r.url().endsWith('/api/trials'));await page.locator('#run').click();const a=await(await response).json();expect(a.manifest.target).toBe(target);expect(a.manifest.selection.resolved_target).toBe(target);
  await expect(page.locator('#message')).toContainText('Recorded run ready');await page.locator('#reset').click();await page.route('**/api/trials',async route=>{await new Promise(r=>setTimeout(r,200));await route.fulfill({status:409,body:'busy'})});await page.locator('#run').click();await expect(page.locator('#run')).toBeDisabled();await expect(page.locator('#message')).toContainText('409');await expect(page.locator('#run')).toBeEnabled();
});

test('artifact verification works without secure-context Web Crypto',async({page})=>{
  await page.addInitScript(()=>Object.defineProperty(globalThis.crypto,'subtle',{value:undefined}));
  await page.goto('/');await expect(page.locator('#message')).toContainText('Ready');
  await importArtifact(page,read('partial-mid-raise'));
  await expect(page.locator('#message')).toContainText('Partial / terminal');
  await seek(page,3500);
  expect((await state(page)).snapshot.robot.cargo).toBe('B03');
});
