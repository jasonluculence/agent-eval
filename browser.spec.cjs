const { test, expect } = require("@playwright/test");
test("investigate, review, reload and import", async ({ page }) => {
  await page.goto("/");
  await page.getByText("Sample", { exact: true }).click();
  await expect(page.getByText("tool_order")).toBeVisible();
  if (process.env.CAPTURE)
    await page.screenshot({ path: "preview.png", fullPage: true });
  await page.getByLabel("Reason").fill("Reversed lookups");
  await page.getByText("Save review").click();
  await expect(page.getByText("Saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Reason")).toHaveValue("Reversed lookups");
  await page.getByText("New comparison").click();
  await page.getByLabel("Run name").fill("Trial");
  for (const [name, path] of Object.entries({
    tasks: "tasks.jsonl",
    baseline: "base.jsonl",
    candidate: "new.jsonl",
  }))
    await page.locator("input[name=" + name + "]").setInputFiles(path);
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Trial" })).toBeVisible();
});
