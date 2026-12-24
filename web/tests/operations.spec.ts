import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const RUNS = ["cheapest", "farther"];
let index: { order: number; saved_after_next: number };
const traces: Record<string, any> = {};

test.beforeAll(() => {
  const output = mkdtempSync(join(tmpdir(), "asrs-traces-"));
  execFileSync("../.venv/bin/python", [
    "-c",
    `import json, pathlib
from asrs.experiments.operations_traces import export_moment
from asrs.simulation.operations import check_motion
output = pathlib.Path(${JSON.stringify(output)})
export_moment(output, split="validation", index=0, order=3)
for run in ("cheapest", "farther"):
    path = output / "return-moment" / f"{run}.json"
    trace = json.loads(path.read_text())
    path.write_text(json.dumps({**trace, "custody": check_motion(trace)}))`,
  ]);
  const read = (name: string) =>
    JSON.parse(readFileSync(join(output, "return-moment", `${name}.json`), "utf8"));
  index = read("index");
  for (const run of RUNS) traces[run] = read(run);
});

async function serve(page: Page, files = traces) {
  await page.route("**/api/operations/traces", (route) =>
    route.fulfill({ json: [{ name: "return-moment", index, runs: RUNS }] }),
  );
  for (const run of RUNS)
    await page.route(`**/api/operations/traces/return-moment/${run}`, (route) =>
      route.fulfill({ json: files[run] }),
    );
}

test("both runs play on one clock and end at their recorded times", async ({
  page,
}) => {
  await serve(page);
  await page.goto("/operations.html");
  await expect(page.locator("#play")).toBeEnabled();
  await expect(page.locator("canvas")).toHaveCount(2);
  const row = traces.cheapest.rows[index.order];
  await expect(page.locator("#timeline")).toHaveValue(String(row.start_ms));
  await page.locator("#speed").selectOption("120");
  await page.locator("#play").click();
  for (const [side, run] of [["left", "cheapest"], ["right", "farther"]]) {
    const seconds = traces[run].completion_ms / 1000;
    const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
    await expect(page.locator(`#${side}Status`)).toHaveText(`全部完成：${clock}`);
    const total = traces[run].orders.length;
    await expect(page.locator(`#${side}Orders`)).toHaveText(`${total} / ${total}`);
  }
});

test("an address restores the same runs and moment", async ({ page }) => {
  await serve(page);
  await page.goto("/operations.html?case=return-moment&left=farther&right=&t=20");
  await expect(page.locator("#play")).toBeEnabled();
  await expect(page.locator("canvas")).toHaveCount(1);
  await expect(page.locator("#left")).toHaveValue("farther");
  await expect(page.locator("#timeline")).toHaveValue("20000");
});

test("a changed trace is rejected instead of played", async ({ page }) => {
  const changed = structuredClone(traces);
  changed.farther.completion_ms -= 1000;
  await serve(page, changed);
  await page.goto("/operations.html");
  await expect(page.locator("#message")).toContainText("digest 不符");
  await expect(page.locator("#play")).toBeDisabled();
});
