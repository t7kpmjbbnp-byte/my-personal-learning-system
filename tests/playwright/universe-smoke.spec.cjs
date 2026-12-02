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

test("universe scene fits a narrow phone viewport and initializes its 3D renderer", async ({ page }) => {
  await openUniverse(page, { width: 390, height: 844 });
  await expect(page.locator("#fullscreenToggle")).toBeVisible();
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });
  await expect(page.locator("#universe3DCanvas")).toHaveAttribute("data-cosmic-backdrop", "ready");
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
    universe: document.querySelector("#universeView").getBoundingClientRect(),
    canvas: document.querySelector("#universe3DCanvas").getBoundingClientRect(),
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
  expect(dimensions.universe.width).toBeGreaterThan(300);
  expect(dimensions.canvas.width).toBeGreaterThan(300);
});

test("fullscreen control is operable and has an accessible label", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  const fullscreen = page.locator("#fullscreenToggle");
  await expect(fullscreen).toHaveAttribute("aria-label", /toàn màn hình/i);
  await fullscreen.click();
  await expect(fullscreen).toHaveAttribute("aria-label", /thoát chế độ toàn màn hình/i);
});

test("Scene 1 loads the pinned local Three.js engine and cosmic backdrop helper", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });
  await expect(page.locator("#universe3DCanvas")).toHaveAttribute("data-cosmic-backdrop", "ready");
  const runtime = await page.evaluate(() => ({
    revision: window.THREE?.REVISION || null,
    available: typeof window.SachTroiCosmicBackdrop?.create === "function",
    threeScript: [...document.scripts].map((script) => script.getAttribute("src")).find((src) => src?.includes("./vendor/three-r149.min.js")) || null,
    externalThreeScripts: [...document.scripts].filter((script) => /three(@|\\.min)/i.test(script.src) && /^https?:/.test(script.src)).length,
    rendererReady: document.querySelector("#universeView")?.classList.contains("universe-3d-ready") || false,
  }));
  expect(runtime.revision).toBe("149");
  expect(runtime.available).toBe(true);
  expect(runtime.threeScript).toContain("./vendor/three-r149.min.js");
  expect(runtime.externalThreeScripts).toBe(0);
  expect(runtime.rendererReady).toBe(true);
});

test("mother-system scene can be opened and closed repeatedly without retaining its WebGL canvas", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });

  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  const backToUniverse = page.locator("#galaxyBack");
  for (let cycle = 0; cycle < 3; cycle += 1) {
    // The SVG group is visually covered by the WebGL canvas, so trigger its
    // registered click handler directly instead of relying on pointer hit-testing.
    await galaxy.evaluate((element) => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
    await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
    await expect(page.locator("#motherSystem3D")).toBeVisible();
    await expect(page.locator("#motherSystemCanvas")).toHaveCount(1);

    await backToUniverse.click();
    await expect(page.locator("#universeView")).not.toHaveClass(/mother-3d-ready/);
    await expect(page.locator("#motherSystem3D")).toBeHidden();
    await expect(page.locator("#motherSystemCanvas")).toHaveCount(1);
    await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });
  }
});

test("login lobby render loop is gated by visibility and reduced-motion preferences", async ({ request }) => {
  const response = await request.get("/03_KNOWLEDGE_GRAPH/cosmic-lobby-3d.js");
  expect(response.ok()).toBeTruthy();
  const source = await response.text();

  // Static regression guard: the login module must own one cancellable RAF,
  // stop it while hidden, and avoid scheduling continuous frames for reduced motion.
  expect(source).toContain("function scheduleAnimationFrame()");
  expect(source).toContain("if (reducedMotion || !pageVisible || animationFrameId) return;");
  expect(source).toContain("cancelAnimationFrame(animationFrameId)");
  expect(source).toContain("clock.elapsedTime = elapsedBeforePause;");
  expect(source).toContain("if (reducedMotion) {\n    // Render one stable frame; user-triggered state changes render explicitly.");
});

test("planet scene has resize observers and WebGL context recovery hooks", async ({ request }) => {
  const response = await request.get("/03_KNOWLEDGE_GRAPH/universe.html");
  expect(response.ok()).toBeTruthy();
  const source = await response.text();

  // Static guard for Scene 3 lifecycle wiring; device-level context-loss testing remains separate.
  expect(source).toContain('new ResizeObserver(resize)');
  expect(source).toContain('window.addEventListener("orientationchange",resize');
  expect(source).toContain('document.addEventListener("fullscreenchange",resize)');
  expect(source).toContain('canvas.addEventListener("webglcontextlost",onContextLost,false)');
  expect(source).toContain('canvas.addEventListener("webglcontextrestored",onContextRestored,false)');
  expect(source).toContain('planet3dState.onResize?.()');
});


test("mobile WebGL rendering budget keeps expensive filters and MSAA reduced", async ({ request }) => {
  const response = await request.get("/03_KNOWLEDGE_GRAPH/universe.html");
  expect(response.ok()).toBeTruthy();
  const source = await response.text();
  expect(source).toContain(".nebula-region{filter:blur(12px)}");
  expect(source).toContain(".galaxy-disk{filter:none}");
  expect(source).toContain(".spiral-arm{filter:none}");
  expect(source).toContain("antialias:false,premultipliedAlpha:false,powerPreference:\"low-power\"});renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.35))");
  expect((source.match(/powerPreference:"low-power"/g) || []).length).toBe(3);
  expect(source).toContain("@media (prefers-reduced-motion:reduce)");
});

test("mother-system scene fits and initializes on an iPhone-sized portrait viewport", async ({ page }) => {
  await openUniverse(page, { width: 390, height: 844 });
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  await galaxy.evaluate((element) => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
  await expect(page.locator("#motherSystem3D")).toBeVisible();
  await expect(page.locator("#motherSystemCanvas")).toHaveCount(1);
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
    host: document.querySelector("#motherSystem3D").getBoundingClientRect(),
    canvas: document.querySelector("#motherSystemCanvas").getBoundingClientRect(),
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
  expect(dimensions.host.width).toBeGreaterThan(300);
  expect(dimensions.canvas.width).toBeGreaterThan(300);
  expect(dimensions.canvas.height).toBeGreaterThan(300);
});

test("iPhone 12 Pro Max portrait viewport opens the mother-system scene without horizontal overflow", async ({ page }) => {
  // Safari's CSS viewport for iPhone 12 Pro Max portrait is approximately 428x926.
  // This viewport smoke test does not emulate physical-device GPU or touch behavior.
  await openUniverse(page, { width: 428, height: 926 });
  await expect(page.locator("#fullscreenToggle")).toBeVisible();
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });

  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  await galaxy.evaluate((element) => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
  await expect(page.locator("#motherSystem3D")).toBeVisible();
  await expect(page.locator("#motherSystemCanvas")).toHaveCount(1);

  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
    host: document.querySelector("#motherSystem3D").getBoundingClientRect(),
    canvas: document.querySelector("#motherSystemCanvas").getBoundingClientRect(),
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
  expect(dimensions.host.width).toBeGreaterThan(300);
  expect(dimensions.host.height).toBeGreaterThan(500);
  expect(dimensions.canvas.width).toBeGreaterThan(300);
});
