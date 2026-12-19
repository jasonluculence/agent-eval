const { test, expect } = require("@playwright/test");
test("empty workspace, live capture, review, reload and import", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText("Compare your first run")).toBeVisible();
  await expect(page.getByText("Sample", { exact: true })).toHaveCount(0);
  await page.getByText("Start live run").click();
  await page.getByLabel("Run name").fill("Route inventory");
  await page.locator('input[name="tasks"]').setInputFiles("routes.jsonl");
  await page.getByRole("button", { name: "Run comparison" }).click();
  await expect(page.getByText(/Live capture/)).toBeVisible();
  await expect(page.getByText(/baseline .* ms/i)).toBeVisible();
  await expect(page.getByText("server.py", { exact: true })).toBeVisible();
  if (process.env.CAPTURE)
    await page.screenshot({ path: "preview.png", fullPage: true });
  await page.getByLabel("Reason").fill("Verified both route counts");
  await page.getByText("Save review").click();
  await expect(page.getByText("Saved", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Reason")).toHaveValue(
    "Verified both route counts",
  );
  await page.getByText("Import traces").click();
  await page.getByLabel("Run name").fill("Trial");
  for (const [name, path] of Object.entries({
    tasks: "tasks.jsonl",
    baseline: "base.jsonl",
    candidate: "new.jsonl",
  }))
    await page.locator("input[name=" + name + "]").setInputFiles(path);
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("tool_order")).toBeVisible();
  await expect(page.getByText(/Imported traces/)).toBeVisible();
});
