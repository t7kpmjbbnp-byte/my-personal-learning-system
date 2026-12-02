import { chromium } from "playwright";
import fs from "node:fs/promises";

const browser = await chromium.launch({
  headless: true,
  args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--disable-dev-shm-usage"]
});
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 2,
  reducedMotion: "reduce"
});
const page = await context.newPage();
const errors = [];
page.on("pageerror", error => errors.push(error.stack || error.message));
page.on("console", message => {
  if (message.type() === "error") errors.push(message.text());
});

try {
  await page.addInitScript(() => {
    localStorage.setItem("sach_troi_session", "playwright-smoke-only");
    const nativeRaf = window.requestAnimationFrame.bind(window);
    const nativeCancel = window.cancelAnimationFrame.bind(window);
    const stats = { scheduled: 0, cancelled: 0, pending: new Set() };
    Object.defineProperty(window, "__scene3RafStats", { value: stats });
    window.requestAnimationFrame = callback => {
      let id;
      id = nativeRaf(timestamp => {
        stats.pending.delete(id);
        callback(timestamp);
      });
      stats.pending.add(id);
      stats.scheduled++;
      return id;
    };
    window.cancelAnimationFrame = id => {
      if (stats.pending.delete(id)) stats.cancelled++;
      nativeCancel(id);
    };
  });

  await page.route("https://sach-troi-sync.h4grph4ms2.workers.dev/**", async route => {
    const headers = {
      "access-control-allow-origin": "http://127.0.0.1:4173",
      "access-control-allow-methods": "GET, POST, OPTIONS",
      "access-control-allow-headers": "authorization, content-type",
      "access-control-max-age": "86400",
      "content-type": "application/json"
    };
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers });
      return;
    }
    await route.fulfill({
      status: 200,
      headers,
      body: JSON.stringify({ ok: true, state: null, states: [], events: [], topics: [] })
    });
  });

  await page.goto("http://127.0.0.1:4173/universe.html", { waitUntil: "networkidle", timeout: 45000 });
  await page.locator("#universeView").waitFor({ state: "visible", timeout: 15000 });
  await page.waitForFunction(() => window.THREE?.REVISION === "149", undefined, { timeout: 15000 });
  await page.waitForFunction(
    () => document.querySelector("#universeView")?.classList.contains("universe-3d-ready"),
    undefined,
    { timeout: 15000 }
  );

  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  await galaxy.waitFor({ state: "attached", timeout: 15000 });
  await galaxy.evaluate(element => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await page.waitForFunction(
    () => document.querySelector("#universeView")?.classList.contains("mother-3d-ready"),
    undefined,
    { timeout: 15000 }
  );

  const motherPlanet = page.locator("#galaxies .mother-planet-node[data-topic]").first();
  await motherPlanet.waitFor({ state: "attached", timeout: 15000 });
  await motherPlanet.evaluate(element => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await page.waitForFunction(() => {
    const host = document.querySelector("#planetVisual");
    const canvas = document.querySelector("#planet3d");
    return host?.classList.contains("active")
      && host.classList.contains("webgl-ready")
      && canvas?.width > 100
      && canvas?.height > 100;
  }, undefined, { timeout: 20000 });

  // Let the one-time camera transition finish; then verify the Scene 3 render loop is idle.
  await page.waitForTimeout(1600);
  const before = await page.evaluate(() => ({
    scheduled: window.__scene3RafStats.scheduled,
    pending: window.__scene3RafStats.pending.size,
    reducedMotion: matchMedia("(prefers-reduced-motion: reduce)").matches
  }));
  await page.waitForTimeout(350);
  const after = await page.evaluate(() => ({
    scheduled: window.__scene3RafStats.scheduled,
    pending: window.__scene3RafStats.pending.size
  }));

  if (!before.reducedMotion) throw new Error("prefers-reduced-motion was not enabled");
  if (after.scheduled !== before.scheduled || after.pending !== 0) {
    throw new Error(`Scene 3 continued scheduling RAF: ${JSON.stringify({ before, after })}`);
  }
  if (errors.length) throw new Error(`Browser errors: ${errors.join(" | ")}`);

  await fs.mkdir("artifacts", { recursive: true });
  await page.screenshot({ path: "artifacts/scene3-reduced-motion.png", fullPage: true });
  console.log("PASS Scene 3 mobile reduced-motion: WebGL initialized, RAF became idle, no browser errors.");
} catch (error) {
  console.error("FAIL Scene 3 reduced-motion", error);
  throw error;
} finally {
  await context.close();
  await browser.close();
}
