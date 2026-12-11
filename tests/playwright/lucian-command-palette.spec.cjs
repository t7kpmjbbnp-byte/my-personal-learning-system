const { test, expect } = require("@playwright/test");

test("Lucian palette reuses real routes and supports keyboard, filtering and focus", async ({ page }) => {
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto("/03_KNOWLEDGE_GRAPH/command-center.html");
  await page.locator("#quicksearch").focus();
  await page.keyboard.press("Control+k");
  const input = page.locator("#query");
  await expect(input).toBeFocused();
  await expect(input).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator("#results [role=option]")).toHaveCount(20);
  await input.fill("kien truc");
  await expect(page.locator("#results [role=option]")).toHaveCount(2);
  await expect(page.locator("#results mark").first()).toHaveText("Kiến trúc");
  await input.press("ArrowDown");
  await expect(page.locator("#results [aria-selected=true]")).toContainText("Bản đồ kiến trúc");
  await input.press("ArrowUp");
  await input.press("Enter");
  await expect(page).toHaveURL(/#architecture$/);
  await expect(page.locator("#architecture")).toBeVisible();
  await expect(page.locator("#overview")).toBeFocused();
  await page.locator("#quicksearch").click();
  await input.fill("zz-no-such-item");
  await expect(page.locator("#palette-status")).toContainText("Không tìm thấy");
  await expect(input).not.toHaveAttribute("aria-activedescendant", /.+/);
  await input.press("Enter");
  await expect(page.locator("#palette")).toBeVisible();
  await input.press("Escape");
  await expect(page.locator("#quicksearch")).toBeFocused();
  await page.locator("#quicksearch").click();
  await input.fill("tiep nhan nguon");
  await input.press("Enter");
  await expect(page).toHaveURL(/source-intake\.html$/);
  expect(errors).toEqual([]);
});

test("Lucian palette stays within mobile viewport and respects reduced motion", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/03_KNOWLEDGE_GRAPH/command-center.html");
  await page.locator("#quicksearch").click();
  await expect(page.locator("#results .result").first()).toHaveCSS("transition-duration","0s");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.locator("#query").fill("hoc tap");
  await expect(page.locator("#results [role=option]").first()).toContainText("Học tập");
});
