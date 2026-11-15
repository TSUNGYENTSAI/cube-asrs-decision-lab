import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";

test("Independent Retrieval retains B00 55/67 seconds, 27 fresh pairs and saved result references", async ({
  page,
}) => {
  await page.goto("/");
  await page.locator("#experimentMode").selectOption("independent");
  await page.locator("#target").selectOption("B00");
  await page.locator("#run").click();
  await expect(page.locator("#overallTable")).toContainText("55.0 s");
  await expect(page.locator("#overallTable")).toContainText("67.0 s");
  await expect(page.locator("#taskDetail")).not.toContainText("歸還階段");
  await expect(page.locator("#context")).toContainText("工作站 Release 即完成");
  const resultUrl = page.url();
  expect(resultUrl).toContain("retrieval=");
  expect(resultUrl).toContain("peer=");
  await page.locator('[data-task-replay="nearest_stack_v1"]').click();
  await expect(page.locator("#replayStatus")).toContainText(
    "工作站 Release 即完成",
  );
  await page.locator("#timeline").fill("55000");
  await expect(page.locator("#custody")).toContainText("工作站：B00");
  await page.locator("#closeScene").click();
  await page.reload();
  await expect(page.locator("#overallTable")).toContainText("67.0 s");
  await page.locator("#target").selectOption("all");
  await page.locator("#run").click();
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(27);
  await expect(page.locator("#scopeBadge")).toHaveText("27 / 27 有效配對");
  const evaluationUrl = page.url();
  expect(evaluationUrl).toContain("targets=");
  await page.reload();
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(27);
});

test("saved drafts and multi-seed study preserve trajectory-level meaning", async ({
  page,
}) => {
  await page.goto("/");
  await page.locator("#taskCount").fill("3");
  await page.locator("#seedCount").fill("2");
  await page
    .locator(".saved")
    .filter({ has: page.locator("#saveDraft") })
    .locator("summary")
    .click();
  await page.locator("#definitionName").fill("Two seed design");
  await page.locator("#saveDraft").click();
  await page.reload();
  await page
    .locator(".saved")
    .filter({ has: page.locator("#saveDraft") })
    .locator("summary")
    .click();
  await page.locator("#loadDefinition").click();
  await expect(page.locator("#taskCount")).toHaveValue("3");
  await expect(page.locator("#seedCount")).toHaveValue("2");
  await page.locator("#run").click();
  await expect(page.locator("#studyOverview")).toBeVisible();
  await expect(page.locator("#studyFinding")).toContainText("2 / 2");
  await expect(page.locator("#studyFinding")).toContainText("跨 Seed SD");
  await page.locator('[data-trajectory="1"]').click();
  await expect(page.locator("#context")).toContainText("seed 1");
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(3);
  await expect(page.locator("#detailTitle")).toContainText("任務 1");
  const snapshots = await page.evaluate(() =>
    JSON.parse(localStorage.getItem("asrs-workbench-definitions-v2")!),
  );
  const frozen = snapshots.find((s: any) => s.resultUrl);
  expect(frozen.definition.seeds).toEqual([0, 1]);
  await page.locator("#taskCount").fill("4");
  await expect(page.locator("#setupNotice")).toBeVisible();
  expect(
    await page.evaluate(
      () =>
        JSON.parse(localStorage.getItem("asrs-workbench-definitions-v2")!).find(
          (s: any) => s.resultUrl,
        ).definition.tasks,
    ),
  ).toBe(3);
});

test("partial independent artifact keeps custody and ends as interrupted; invalid artifact cannot animate", async ({
  page,
}) => {
  const artifact = JSON.parse(
    execFileSync(
      "./.venv/bin/python3",
      [
        "-c",
        "import json; from asrs.simulation.independent import run_trial; print(json.dumps(run_trial(horizon=3500)))",
      ],
      { cwd: "..", encoding: "utf8" },
    ),
  );
  await page.route("**/api/runs/" + artifact.manifest.run_id, (route) =>
    route.fulfill({ json: artifact }),
  );
  await page.goto("/?retrieval=" + artifact.manifest.run_id);
  await expect(page.locator("#overallFinding")).toContainText("未完整配對");
  await page.locator('[data-task-replay="nearest_stack_v1"]').click();
  await expect(page.locator("#replayStatus")).toContainText("中斷紀錄");
  await page.locator("#timeline").fill("3500");
  await expect(page.locator("#phase")).toContainText("中斷停止");
  await expect(page.locator("#custody")).toContainText("機器人載箱：B03");
  await expect(page.locator("#custody")).toContainText("工作站：無");
  const oldCanvas = await page.locator("#viewport canvas").elementHandle();
  await page.locator("#closeScene").click();
  const rebound = JSON.parse(
    execFileSync(
      "./.venv/bin/python3",
      [
        "-c",
        "import json; from asrs.simulation.domain import fixture; from asrs.strategies.relocation import POLICIES; from asrs.simulation.independent import run_trial; c=fixture(); c['stacks']['S8']['bins'].pop(); print(json.dumps([run_trial(config=c, policy=p) for p in POLICIES]))",
      ],
      { cwd: "..", encoding: "utf8" },
    ),
  );
  await page.route("**/api/trials", (route) =>
    route.fulfill({
      json: rebound.find(
        (a: any) => a.manifest.policy === route.request().postDataJSON().policy,
      ),
    }),
  );
  await page.locator("#run").click();
  await expect(page.locator("#scopeBadge")).toHaveText("1 / 1 有效配對");
  await page.locator('[data-task-replay="nearest_stack_v1"]').click();
  await expect(page.locator("#replayStatus")).toContainText(
    "工作站 Release 即完成",
  );
  await expect(page.locator("#viewport canvas")).toHaveCount(1);
  expect(await oldCanvas!.evaluate((el) => el.isConnected)).toBe(false);
  await page.locator("#closeScene").click();
  await page.unroute("**/api/runs/" + artifact.manifest.run_id);
  artifact.summary.completion_ms = 0;
  await page.route("**/api/runs/" + artifact.manifest.run_id, (route) =>
    route.fulfill({ json: artifact }),
  );
  await page.goto("/?retrieval=" + artifact.manifest.run_id);
  await expect(page.locator("#message")).toContainText("hash mismatch");
  await expect(page.locator("canvas")).toHaveCount(0);
});

test("partial persistent task stops at observed prefix; unverified replay preserves readable costs", async ({
  page,
}) => {
  // Real short-horizon native result/trace; only transport is substituted because the UI does not expose stop injection.
  const native = JSON.parse(
    execFileSync(
      "./.venv/bin/python3",
      [
        "-c",
        "import json,tempfile; from asrs.simulation.persistent import read_result,replay; from asrs.experiments.persistent import evaluate_persistent; root=tempfile.mkdtemp(); s=evaluate_persistent(root,seeds=[0],tasks=2,horizon=3500,wall_budget=10); runs=[read_result(slot['run_id'],root) for slot in s['slots']]; r=runs[0]; print(json.dumps({'study':s,'runs':runs,'result':r,'trace':replay(r)['trace']}))",
      ],
      { cwd: "..", encoding: "utf8" },
    ),
  );
  const { result, trace, study, runs } = native;
  await page.route(
    "**/api/persistent/studies/" + study.experiment_id,
    (route) => route.fulfill({ json: study }),
  );
  for (const run of runs)
    await page.route("**/api/persistent/runs/" + run.run_id, (route) =>
      route.fulfill({ json: run }),
    );
  await page.route(
    "**/api/persistent/runs/" + result.run_id + "/replay",
    (route) =>
      route.fulfill({
        json: {
          status: "verified",
          expected: result.digests,
          actual: result.digests,
          trace,
        },
      }),
  );
  await page.goto("/?comparison=" + study.experiment_id);
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(2);
  await expect(page.locator("#overallFinding")).toContainText("不完整");
  await page.locator('[data-task-replay="nearest_stack_v1"]').click();
  await expect(page.locator("#replayStatus")).toContainText("中斷紀錄");
  await page.locator("#timeline").fill("3500");
  await expect(page.locator("#phase")).toContainText("中斷停止");
  await expect(page.locator("#phase")).not.toHaveText("本次任務結束");
  await page.locator("#closeScene").click();
  await page.unroute("**/api/persistent/runs/" + result.run_id + "/replay");
  await page.route(
    "**/api/persistent/runs/" + result.run_id + "/replay",
    (route) =>
      route.fulfill({
        json: {
          status: "not_verified",
          reason: "normalized_digest_mismatch",
          trace: null,
        },
      }),
  );
  await page.reload();
  await page.locator('[data-task-replay="nearest_stack_v1"]').click();
  await expect(page.locator("#replayStatus")).toContainText("無法重播");
  await expect(page.locator("#play")).toBeDisabled();
  await page.locator("#closeScene").click();
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(2);
});

test("factor design rebinds 31-bin replay and supports 500 tasks in the same workflow", async ({
  page,
}) => {
  test.slow(); // Real 500-task execution includes traced profiling for three policies.
  await page.goto("/");
  await page.locator("#caseId").selectOption("O86");
  await page.locator("#taskCount").fill("3");
  await page.locator("#run").click();
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(3);
  await expect(page.locator("#scenarioLabel")).toContainText("31 bins");
  await page.locator('[data-task-replay="nearest_stack_v1"]').click();
  await expect(page.locator("#replayStatus")).toContainText("本次任務");
  await expect(page.locator("#viewport canvas")).toHaveCount(1);
  await page.locator("#closeScene").click();
  let releaseFixture!: () => void;
  const fixtureGate = new Promise<void>((resolve) => {
    releaseFixture = resolve;
  });
  await page.route("**/api/fixture", async (route) => {
    await fixtureGate;
    await route.continue();
  });
  await page.reload();
  try {
    await expect(page.locator("#caseId")).toBeDisabled();
    await expect(page.locator("#run")).toBeDisabled();
  } finally {
    releaseFixture();
  }
  await expect(page.locator("#run")).toBeEnabled();
  await expect(page.locator("#caseId")).toHaveValue("O86");
  await page.locator("#caseId").selectOption("H500");
  await expect(page.locator("#taskCount")).toHaveValue("500");
  const response = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/persistent/comparisons") &&
      response.request().postDataJSON()?.tasks === 500,
    { timeout: 120000 },
  );
  await page.locator("#run").click();
  const completed = await response;
  expect(completed.ok()).toBe(true);
  const result = await completed.json();
  expect(result.tasks_per_trajectory).toBe(500);
  expect(result.summary.outcomes).toEqual({ completed: 3 });
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(500);
  await expect(page.locator("#overallTable")).toContainText("500 / 500");
});

test("matrix overview selects case and seed and reopens the selected trajectory", async ({
  page,
}) => {
  const native = JSON.parse(
    execFileSync(
      "./.venv/bin/python3",
      [
        "-c",
        "import json,tempfile; from asrs.experiments.persistent import evaluate_matrix; from asrs.simulation.persistent import read_result; root=tempfile.mkdtemp(); m=evaluate_matrix(root,seeds=[0,1],case_ids=['O50','Reference'],tasks=2); print(json.dumps({'matrix':m,'runs':[read_result(slot['run_id'],root) for e in m['studies'] for slot in e['study']['slots']]}))",
      ],
      { cwd: "..", encoding: "utf8" },
    ),
  );
  await page.route(
    "**/api/persistent/studies/" + native.matrix.experiment_id,
    (route) => route.fulfill({ json: native.matrix }),
  );
  for (const r of native.runs)
    await page.route("**/api/persistent/runs/" + r.run_id, (route) =>
      route.fulfill({ json: r }),
    );
  await page.goto("/?matrix=" + native.matrix.experiment_id);
  await expect(page.locator("#factorOverview")).toContainText("95%");
  await page.locator('[data-case="Reference"]').click();
  await expect(page.locator("#caseId")).toHaveValue("Reference");
  await page.locator('[data-trajectory="1"]').click();
  await expect(page.locator("#context")).toContainText("seed 1");
  expect(page.url()).toContain("matrix=");
  expect(page.url()).toContain("case=Reference");
  await page.reload();
  await expect(page.locator("#context")).toContainText("seed 1");
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(2);
  const missing = native.matrix.studies[1].study.pairs[1].slots[0].run_id;
  await page.route("**/api/persistent/runs/" + missing, (route) =>
    route.fulfill({
      status: 404,
      json: { detail: "unavailable_persistent_result" },
    }),
  );
  await page.reload();
  await expect(page.locator("#studyOverview")).toBeVisible();
  await expect(page.locator("#studyFinding")).toContainText("2 / 2");
  await expect(page.locator("#studyTable")).toContainText("子結果目前不可用");
});

test("Random failure preserves the heuristic pair and never substitutes zero cost", async ({
  page,
}) => {
  const native = JSON.parse(
    execFileSync(
      "./.venv/bin/python3",
      [
        "-c",
        `import json,tempfile
from asrs.strategies.relocation import PERSISTENT_POLICIES, RANDOM_POLICY
from asrs.simulation.persistent import run_trajectory,read_result
from asrs.experiments.persistent import evaluate_persistent
def run(spec):
    if spec['policy']==RANDOM_POLICY: raise RuntimeError('injected_random_failure')
    return run_trajectory(spec)
root=tempfile.mkdtemp()
s=evaluate_persistent(root,seeds=[0],tasks=2,policies=PERSISTENT_POLICIES,horizon=1000000,wall_budget=60,run_fn=run)
runs=[read_result(slot['run_id'],root) for slot in s['slots'] if slot['available']]
print(json.dumps({'study':s,'runs':runs}))`,
      ],
      { cwd: "..", encoding: "utf8" },
    ),
  );
  await page.route(
    "**/api/persistent/studies/" + native.study.experiment_id,
    (route) => route.fulfill({ json: native.study }),
  );
  for (const run of native.runs)
    await page.route("**/api/persistent/runs/" + run.run_id, (route) =>
      route.fulfill({ json: run }),
    );
  await page.goto("/?comparison=" + native.study.experiment_id);
  await expect(page.locator("#scopeBadge")).toHaveText("比較未完整");
  await expect(page.locator("#message")).toContainText(
    "injected_random_failure",
  );
  await expect(page.locator("#overallTable thead")).toContainText("Random");
  const total = page.locator("#overallTable tbody tr").first();
  await expect(total.locator("td").nth(3)).toHaveText("—");
  await expect(total.locator("td").nth(5)).toHaveText("—");
  await expect(page.locator("#overallFinding")).toContainText(
    "Random 總時間 —",
  );
  await expect(
    page.locator('#taskDetail [data-task-replay="random_legal_stack_v2"]'),
  ).toBeDisabled();
});
