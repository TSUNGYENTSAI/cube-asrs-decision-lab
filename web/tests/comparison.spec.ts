import { test, expect } from "@playwright/test";

test("one workload → three policies → paired task details → bounded replay → reopen", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(page.locator("#taskCount")).toHaveValue("100");
  await expect(page.locator("canvas")).toHaveCount(0);
  const response = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/persistent/comparisons") &&
      r.request().method() === "POST",
  );
  await page.locator("#run").click();
  const comparison = await (await response).json();
  expect(comparison.pairs).toHaveLength(1);
  expect(comparison.pairs[0].eligible).toBe(true);
  expect(comparison.pairs[0].slots).toHaveLength(3);
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(100);
  await expect(page.locator("#cumulativeChart polyline")).toHaveCount(3);
  await expect(page.locator("#overallTable")).toContainText("100 / 100");
  await expect(page.locator("#overallTable")).toContainText("Random − Nearest");
  expect(comparison.pairs[0].contrasts[0].eligible).toBe(true);
  expect(comparison.policies).toContain("random_legal_stack_v2");
  await expect(page.locator("canvas")).toHaveCount(0);

  for (const [width, height] of [
    [1440, 900],
    [1366, 768],
    [1280, 720],
  ]) {
    await page.setViewportSize({ width, height });
    expect(
      await page.evaluate(() => document.documentElement.scrollHeight),
    ).toBe(height);
    const run = await page.locator("#run").boundingBox();
    expect(run!.y + run!.height).toBeLessThanOrEqual(height);
    expect(
      await page.locator("#taskScroll").evaluate((el) => el.clientHeight),
    ).toBeGreaterThan(140);
  }
  await page.locator("#taskOrder").selectOption("sequence");
  await page.locator('[data-select-task="0"]').click();
  await expect(page.locator("#detailTitle")).toContainText("任務 1 ·");
  await expect(page.locator("#taskDetail")).toContainText("取箱階段");

  for (const policy of [
    "nearest_stack_v1",
    "emptiest_stack_v1",
    "random_legal_stack_v2",
  ]) {
    const button = page.locator(`[data-task-replay="${policy}"]`);
    if (policy === "nearest_stack_v1") await button.click();
    else await page.locator(`[data-replay-policy="${policy}"]`).click();
    await expect(page.locator("#replayStatus")).toHaveText(
      "本次任務 · 播完即停止",
    );
    await expect(page.locator("#replayTaskLabel")).toHaveText(
      "第 1 / 100 個任務",
    );
    await expect(page.locator("#clock")).toContainText("本次 0.0 s");
    const maximum = Number(await page.locator("#timeline").getAttribute("max"));
    await page.locator("#timeline").fill(String(Math.max(0, maximum - 1)));
    await page.locator("#play").click();
    await expect(page.locator("#phase")).toHaveText("本次任務結束");
    await expect(page.locator("#timeline")).toHaveValue(String(maximum));
  }
  await page.locator("#closeScene").click();
  const saved = page.url();
  const finding = await page.locator("#overallFinding").innerText();
  await page.reload();
  await expect(page.locator("#overallFinding")).toHaveText(finding);
  expect(page.url()).toBe(saved);
  await expect(page.locator("#taskTable tbody tr")).toHaveCount(100);
  await expect(page.locator("#overallTable")).toContainText("Random");
  await expect(page.locator("#includeRandom")).toBeChecked();
  expect(errors).toEqual([]);
});
