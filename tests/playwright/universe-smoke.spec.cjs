const { test, expect } = require("@playwright/test");
const vm = require("node:vm");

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

test("Scene 1 releases its WebGL renderer when entering Scene 2 and rebuilds on return", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });
  const originalCanvas = await page.locator("#universe3DCanvas").elementHandle();
  expect(originalCanvas).toBeTruthy();

  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  await galaxy.evaluate((element) => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
  await expect.poll(() => originalCanvas.evaluate((element) => element.isConnected)).toBe(false);
  await expect(page.locator("#universeView")).not.toHaveClass(/universe-3d-ready/);

  await page.locator("#galaxyBack").click();
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });
  await expect(page.locator("#universe3DCanvas")).toHaveCount(1);
  await expect(page.locator("#universe3DCanvas")).toHaveAttribute("data-cosmic-backdrop", "ready");
});

test("Scene 3 releases the hidden mother-system WebGL renderer and rebuilds it on return", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });

  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  await galaxy.evaluate((element) => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
  await expect(page.locator("#motherSystemExplore")).toBeEnabled();
  await page.locator("#motherSystemExplore").click();
  await expect(page.locator("#universeView")).toHaveClass(/scene3-active/);

  // Allow the existing 960 ms scene transition to finish before checking release.
  await expect(page.locator("#motherSystem3D")).toBeHidden({ timeout: 5000 });
  await expect(page.locator("#universeView")).not.toHaveClass(/mother-3d-ready/);

  await page.locator("#planetBack").click();
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
  await expect(page.locator("#motherSystem3D")).toBeVisible();
  await expect(page.locator("#motherSystemCanvas")).toHaveCount(1);
});


test("Scene 3 releases its WebGL renderer on exit and recreates it when reopened", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });
  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  await galaxy.evaluate((element) => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
  await page.locator("#motherSystemExplore").click();
  await expect(page.locator("#planetVisual")).toHaveClass(/webgl-ready/, { timeout: 8000 });
  const originalCanvas = await page.locator("#planet3d").elementHandle();
  expect(originalCanvas).toBeTruthy();
  await page.locator("#planetBack").click();
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });
  await expect.poll(() => originalCanvas.evaluate((element) => element.isConnected)).toBe(false);
  await expect(page.locator("#planetVisual")).not.toHaveClass(/webgl-ready/);
  await page.locator("#motherSystemExplore").click();
  await expect(page.locator("#planetVisual")).toHaveClass(/webgl-ready/, { timeout: 8000 });
  await expect(page.locator("#planet3d")).toHaveCount(1);
});

test("learner map does not load the laptop-only LangGraph bridge", async ({ page }) => {
  await openUniverse(page, { width: 1280, height: 800 });
  await expect(page.locator("#langGraphModal")).toHaveCount(0);
  const hasBridge = await page.evaluate(() =>
    [...document.scripts].some(script => script.src.includes("langgraph-app-bridge.js"))
  );
  expect(hasBridge).toBe(false);
});

test("login gate is static, immediate, and does not initialize WebGL", async ({ page }) => {
  const threeRequests = [];
  page.on("request", request => {
    if (request.url().includes("three.module.js") || request.url().includes("three.min.js")) threeRequests.push(request.url());
  });
  await page.goto("/03_KNOWLEDGE_GRAPH/index.html");
  const login = page.locator("#cosmicLoginButton");
  await expect(login).toBeVisible();
  await expect(login).toBeEnabled();
  await expect(page.locator("#cosmic3DScene")).toHaveCount(0);
  const runtime = await page.evaluate(() => ({
    lobbyModule: [...document.scripts].some(script => script.src.includes("cosmic-lobby-3d.js")),
    canvas: Boolean(document.querySelector("#cosmic3DScene")),
    buttonLabel: document.querySelector("#cosmicLoginButton")?.textContent.trim(),
  }));
  expect(runtime.lobbyModule).toBe(false);
  expect(runtime.canvas).toBe(false);
  expect(runtime.buttonLabel).toContain("MỞ SÁCH TRỜI");
  expect(threeRequests).toHaveLength(0);
  await login.click();
  await expect(page.locator("#ownerLoginDialog")).toBeVisible();
  await page.locator("#ownerLoginCancel").click();
  await expect(page.locator("#ownerLoginDialog")).toBeHidden();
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
  expect(source).toContain("function disposePlanet3D()");
  expect(source).toContain('disposePlanet3D();mapScene="galaxy"');
  expect(source).toContain('disposePlanet3D();$("planetVisual").style.removeProperty("visibility")');
});


test("Scene 1 and 2 keep normal animation but render on demand in reduced motion", async ({ request }) => {
  const response = await request.get("/03_KNOWLEDGE_GRAPH/universe.html");
  expect(response.ok()).toBeTruthy();
  const lines = (await response.text()).split("\n");
  const sourceLine = marker => {
    const line = lines.find(value => value.includes(marker));
    expect(line, marker).toBeTruthy();
    return line;
  };

  for (const [scene, stateName, resume, frameMarker] of [
    ["universe", "universe3DState", "resumeUniverse3D", "universe3DState.animate=()=>"],
    ["galaxy", "motherSystem3D", "resumeMotherSystem3D", "const selectionArrowWorld="],
  ]) {
    const callbacks = new Map();
    const host = { style: { display: "block" } };
    const motion = { matches: false };
    let nextId = 0;
    let draws = 0;
    let clock = 0;
    const runFrame = () => {
      expect(callbacks.size, scene).toBe(1);
      const [[id, callback]] = callbacks;
      callbacks.delete(id);
      clock += 17;
      callback(clock);
    };
    const state = { raf: 0 };
    const ctx = {
      [stateName]: state, mapScene: scene, document: { hidden: false },
      window: { matchMedia: () => motion }, $: () => host,
      performance: { now: () => clock }, lastFrame: -20,
      THREE: { Vector3: class {} }, galaxies: [], planets: [], scene: {}, camera: {},
      renderer: { render: () => { draws++; } },
      requestAnimationFrame: callback => { callbacks.set(++nextId, callback); return nextId; },
    };
    vm.runInNewContext([
      sourceLine("const mapMotionPreference="),
      sourceLine("function reducedMapMotion()"),
      sourceLine("function " + resume + "()"),
      sourceLine(frameMarker),
    ].join("\n"), ctx);

    ctx[resume]();
    runFrame();
    expect(draws, scene).toBe(1);
    expect(callbacks.size, scene).toBe(1);
    motion.matches = true;
    runFrame();
    expect(draws, scene).toBe(2);
    expect(callbacks.size, scene).toBe(0);
    expect(state.raf, scene).toBe(0);

    // Input requests redraw, but coalesces duplicate requests until the next frame.
    ctx[resume]();
    ctx[resume]();
    runFrame();
    expect(draws, scene).toBe(3);
    expect(callbacks.size, scene).toBe(0);

    ctx[resume]();
    ctx.document.hidden = true;
    runFrame();
    ctx[resume]();
    expect(draws, scene).toBe(3);
    expect(callbacks.size, scene).toBe(0);
    ctx.document.hidden = false;
    ctx[resume]();
    ctx.mapScene = "planet";
    runFrame();
    ctx[resume]();
    expect(draws, scene).toBe(3);
    expect(callbacks.size, scene).toBe(0);
    if (scene === "galaxy") {
      // CSS/display fallback can hide Scene 2 before the scene number changes.
      ctx.mapScene = scene;
      ctx[resume]();
      host.style.display = "none";
      runFrame();
      expect(draws, scene).toBe(3);
      expect(callbacks.size, scene).toBe(0);
    }
  }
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
  expect(dimensions.host.height).toBeGreaterThan(300);
  expect(dimensions.canvas.width).toBeGreaterThan(300);
});