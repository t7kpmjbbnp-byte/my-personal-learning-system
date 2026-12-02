const { test, expect } = require("@playwright/test");

async function openUniverse(page, viewport) {
  await page.setViewportSize(viewport);
  await page.addInitScript(() => {
    localStorage.setItem("sach_troi_session", "playwright-smoke-only");
  });
  await page.goto("/03_KNOWLEDGE_GRAPH/universe.html");
  await expect(page).toHaveTitle(/SÁCH TRỜI|Vũ trụ tri thức/i);
  await expect(page.locator("#universeView")).toBeVisible();
}

test("universe scene renders on desktop without horizontal overflow", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  await expect(page.locator("#fullscreenToggle")).toBeVisible();
  await expect(page.getByRole("region", { name: "Bản đồ vũ trụ tương tác" })).toBeVisible();
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
});

test("universe scene fits a narrow phone viewport", async ({ page }) => {
  await openUniverse(page, { width: 390, height: 844 });
  await expect(page.locator("#fullscreenToggle")).toBeVisible();
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
    universe: document.querySelector("#universeView").getBoundingClientRect(),
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
  expect(dimensions.universe.width).toBeGreaterThan(300);
});

test("fullscreen control is operable and has an accessible label", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  const fullscreen = page.locator("#fullscreenToggle");
  await expect(fullscreen).toHaveAttribute("aria-label", /toàn màn hình/i);
  await fullscreen.click();
  await expect(fullscreen).toHaveAttribute("aria-label", /thoát chế độ toàn màn hình/i);
});

test("Scene 1 cosmic backdrop helper loads without adding a second graphics engine", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  const helper = await page.evaluate(() => ({
    available: typeof window.SachTroiCosmicBackdrop?.create === "function",
    threeScript: [...document.scripts].map((script) => script.src).find((src) => src.includes("three@0.149.0/build/three.min.js")) || null,
  }));
  expect(helper.available).toBe(true);
  expect(helper.threeScript).toContain("three@0.149.0");
});
