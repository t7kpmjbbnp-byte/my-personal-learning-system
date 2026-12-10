const { test, expect } = require("@playwright/test");

const url = "/03_KNOWLEDGE_GRAPH/command-center.html";

test("search and category filters keep the stage, selection and inspector in sync", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(url);
  await expect(page.locator("#countNodes")).not.toHaveText("—");
  await expect(page.locator('[data-stage="governance"]')).toHaveAttribute("aria-pressed", "true");

  await page.locator('[data-filter="content"]').click();
  await expect(page.locator('[data-stage="intake"]')).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".component.active")).toHaveCount(1);
  const selected = await page.locator(".component.active b").innerText();
  await expect(page.locator("#inspector h2")).toHaveText(selected);

  await page.locator('[data-filter="all"]').click();
  await page.locator("#search").fill("Socratic Tutor");
  await expect(page.locator('[data-stage="governance"]')).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator('[data-node="socratic"]')).toBeVisible();
  await page.locator('[data-node="socratic"]').click();
  await expect(page.locator("#inspector h2")).toHaveText("Socratic Tutor");
  await expect(page.locator('[data-node="socratic"]')).toBeFocused();

  await page.locator("#search").fill("zz-no-matching-component-zz");
  await expect(page.locator(".component")).toHaveCount(0);
  await expect(page.locator("#inspector h2")).toHaveCount(0);

  await page.locator('[data-allnode="universe"]').click();
  await expect(page.locator("#search")).toHaveValue("");
  await expect(page.locator('[data-stage="experience"]')).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator('[data-node="universe"]')).toHaveAttribute("aria-pressed", "true");
  expect(errors).toEqual([]);
});

for (const width of [320, 390, 1366]) {
  test(`navigation remains usable without horizontal overflow at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 768 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(url);
    await expect(page.getByRole("navigation", { name: "Điều hướng SÁCH TRỜI" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Kho công cụ & repo" })).toBeVisible();
    await expect(page.locator("#search")).toBeVisible();
    await page.locator('[data-stage="operations"]').focus();
    await page.keyboard.press("Enter");
    await expect(page.locator('[data-stage="operations"]')).toBeFocused();
    await expect(page.locator('[data-stage="operations"]')).toHaveAttribute("aria-pressed", "true");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await expect(page.locator('[data-stage="operations"]')).toHaveCSS("transition-duration", "0s");
  });
}
