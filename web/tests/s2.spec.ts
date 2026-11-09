import {test,expect} from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
const state=(page:any)=>page.evaluate(()=> (window as any).__S2_TEST__?.getState());

test('S2 real persistent task replay, return custody and immutable compact result',async({page})=>{
  const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/s2.html');await expect(page.locator('#message')).toContainText('Ready');
  await page.locator('#tasks').fill('3');
  const response=page.waitForResponse(r=>r.url().endsWith('/api/s2/trajectories'));
  await page.locator('#s2run').click();const result=await (await response).json();
  await expect(page.locator('#verification')).toContainText('Verified replay');
  const before=JSON.stringify(result);
  const s=await state(page);expect(s.webgl).toBeGreaterThan(0);
  expect(s.result.summary.completed).toBe(3);expect(s.result.records).toBeUndefined();
  const pickup=s.trace.intervals.find((i:any)=>i.purpose==='return'&&i.phase==='Grip');
  for(const t of [pickup.start,pickup.due]){
    await page.locator('#timeline').fill(String(t));const frame=await state(page);
    if(t===pickup.start){expect(frame.snapshot.ws).toBe(pickup.bin);expect(frame.snapshot.robot.cargo).toBeNull()}
    else{expect(frame.snapshot.ws).toBeNull();expect(frame.snapshot.robot.cargo).toBe(pickup.bin)}
  }
  const screenshot=path.resolve('../evidence/screenshots/s2-return-custody.png');fs.mkdirSync(path.dirname(screenshot),{recursive:true});await page.screenshot({path:screenshot,fullPage:true});
  const network:string[]=[];page.on('request',r=>{if(r.method()==='POST')network.push(r.url())});
  const start=Date.now();await page.locator('#taskSelect').selectOption('2');
  let frame=await state(page);expect(frame.snapshot.robot.cargo).toBeNull();expect(frame.snapshot.ws).toBeNull();
  expect(frame.time).toBe(result.tasks[2].start_t);
  await page.locator('#timeline').fill(String(result.summary.stop_t));frame=await state(page);
  expect(Object.values(frame.snapshot.stacks).flat()).toHaveLength(27);
  expect(frame.snapshot.claims).toEqual({});expect(frame.snapshot.locks).toEqual({});
  await page.locator('#reset').click();expect((await state(page)).result.result_digest).toBe(result.result_digest);
  expect(JSON.stringify(result)).toBe(before);expect(network).toHaveLength(0);
  expect(errors).toEqual([]);
  fs.writeFileSync(path.resolve('../evidence/s2-browser-seek.json'),JSON.stringify({tasks:3,task_navigation_wall_ms:Date.now()-start,network_posts_during_seek:network.length,webgl_calls:frame.webgl,run_id:result.run_id,digests:result.digests},null,2));
});

test('S2 unverified replay cannot animate and preserves original result',async({page})=>{
  await page.goto('/s2.html');await expect(page.locator('#message')).toContainText('Ready');
  await page.route('**/api/s2/runs/*/replay',route=>route.fulfill({json:{status:'not_verified',reason:'implementation_or_dependencies_unavailable',expected:{events:'a'},actual:null,trace:null}}));
  await page.locator('#tasks').fill('2');await page.locator('#s2run').click();
  await expect(page.locator('#verification')).toContainText('Historical replay not verified');
  await expect(page.locator('#play')).toBeDisabled();await expect(page.locator('#taskSelect')).toBeDisabled();
  expect((await state(page)).trace).toBeUndefined();expect((await state(page)).result.summary.completed).toBe(2);
});

test('S2 full paired study and exact result to verified replay',async({page})=>{
  test.setTimeout(120000);
  await page.goto('/s2.html');await expect(page.locator('#message')).toContainText('Ready');
  await page.locator('#s2study').click();await expect(page.locator('#s2study')).toBeDisabled();
  await expect(page.locator('#studySummary')).toContainText('20 planned trajectories',{timeout:90000});
  await expect(page.locator('#studySummary')).toContainText('10/10 valid pairs');
  const button=page.locator('#pairs tr[data-seed="0"] button[data-policy="emptiest_stack_v1"]');
  const id=await button.getAttribute('data-run-id');await button.click();
  await expect(page.locator('#verification')).toContainText('Verified replay',{timeout:30000});
  const s=await state(page);expect(s.result.run_id).toBe(id);expect(s.result.tasks).toHaveLength(100);
  expect(s.study.summary.planned_pairs).toBe(10);
  await expect(page.locator('#cumulative svg polyline')).toHaveCount(2);
  await page.locator('#taskSelect').selectOption('99');
  const frame=await state(page);expect(frame.time).toBe(s.result.tasks[99].start_t);
  fs.mkdirSync(path.resolve('../evidence/screenshots'),{recursive:true});
  await page.screenshot({path:path.resolve('../evidence/screenshots/s2-study-replay.png'),fullPage:true});
  await page.reload();await expect(page.locator('#verification')).toContainText('Verified replay',{timeout:30000});
  await expect(page.locator('#studySummary')).toContainText('10/10 valid pairs');
  await expect(page.locator('#cumulative svg polyline')).toHaveCount(2);
});
