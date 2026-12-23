const { test, expect, webkit, devices } = require("@playwright/test");
const APP = "/03_KNOWLEDGE_GRAPH/app/index.html";
const TABS = ["home", "library", "study", "progress"];

async function open(page) {
  await page.goto(APP);
  await expect(page.getByRole("heading", { name: "SÁCH TRỜI", exact: true })).toBeVisible();
}
async function selected(page, id) {
  await expect(page.locator('[data-tab="' + id + '"]')).toHaveAttribute("aria-current", "page");
  await expect(page.locator('[data-panel="' + id + '"]')).toBeVisible();
  for (const other of TABS.filter(x => x !== id))
    await expect(page.locator('[data-panel="' + other + '"]')).toBeHidden();
}

test("navigation, history and unknown hash fallback", async ({ page }) => {
  await open(page);
  await selected(page, "home");
  for (const id of TABS.slice(1)) {
    await page.locator('[data-tab="' + id + '"]').click();
    await selected(page, id);
    await expect(page).toHaveURL(new RegExp("#" + id + "$"));
  }
  await page.goBack();
  await selected(page, "study");
  await page.goto(APP + "#unexpected");
  await selected(page, "home");
});

test("small viewports, desktop and reduced motion", async ({ page }, testInfo) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [390, 428, 1280]) {
    await page.setViewportSize({ width, height: 844 });
    await open(page);
    for (const id of TABS) {
      await page.locator('[data-tab="' + id + '"]').click();
      await selected(page, id);
      const size = await page.evaluate(() => ({
        client: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth,
        targets: [...document.querySelectorAll("[data-tab]")].map(el => {
          const r = el.getBoundingClientRect(); return [r.width, r.height];
        }),
        transition: getComputedStyle(document.querySelector('[data-tab][aria-current="page"]')).transitionDuration
      }));
      expect(size.scroll).toBeLessThanOrEqual(size.client);
      for (const [w, h] of size.targets) { expect(w).toBeGreaterThanOrEqual(44); expect(h).toBeGreaterThanOrEqual(44); }
      expect(size.transition.split(",").every(t => parseFloat(t) === 0)).toBeTruthy();
    }
    await page.locator('[data-tab="home"]').click();
    await page.screenshot({ path: testInfo.outputPath("pwa-home-" + width + ".png"), fullPage: true });
  }
});

test("real handoffs do not claim direct AI integration", async ({ page, request }) => {
  await open(page);
  await expect(page.locator('[data-panel="home"] a[href="../index.html"]')).toBeVisible();
  await page.locator('[data-tab="library"]').click();
  await expect(page.locator('a[href="../source-intake.html"]')).toBeVisible();
  await expect(page.locator('a[href="https://chatgpt.com/library"]')).toBeVisible();
  await page.locator('[data-tab="study"]').click();
  await expect(page.getByRole("link", { name: "Mở ChatGPT", exact: true })).toHaveAttribute("href", "https://chatgpt.com/");
  for (const url of ["/03_KNOWLEDGE_GRAPH/index.html", "/03_KNOWLEDGE_GRAPH/source-intake.html"])
    expect((await request.get(url)).ok()).toBeTruthy();
});

test("manifest, scope and original PNG icon files", async ({ page, request }) => {
  await open(page);
  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute("href", "./manifest.webmanifest");
  await expect(page.locator('link[rel="apple-touch-icon"]')).toHaveAttribute("href", "./icons/icon-192.png");
  const response = await request.get("/03_KNOWLEDGE_GRAPH/app/manifest.webmanifest");
  expect(response.ok()).toBeTruthy();
  const manifest = await response.json();
  expect(manifest).toMatchObject({ name: "SÁCH TRỜI", short_name: "SÁCH TRỜI", start_url: "./index.html", scope: "./", display: "standalone", theme_color: "#081426", background_color: "#081426" });
  for (const size of [192, 512]) {
    const icon = manifest.icons.find(i => i.sizes === size + "x" + size);
    expect(icon).toBeTruthy();
    const r = await request.get("/03_KNOWLEDGE_GRAPH/app/" + icon.src.replace(/^\.\//, ""));
    expect(r.ok()).toBeTruthy();
    const png = await r.body();
    expect(png.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
    expect(png.readUInt32BE(16)).toBe(size);
    expect(png.readUInt32BE(20)).toBe(size);
  }
});

test("offline shell, scope, cache isolation and non-allowlisted network", async ({ page, context }) => {
  await page.goto("/");
  await page.evaluate(async () => {
    await caches.open("unrelated-test-cache");
    await caches.open("sach-troi-pwa-shell-test-old");
  });
  await open(page);
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  const state = await page.evaluate(async () => {
    const registration = await navigator.serviceWorker.getRegistration();
    const cache = await caches.open("sach-troi-pwa-shell-v1");
    const names = await caches.keys();
    const paths = (await cache.keys()).map(r => new URL(r.url).pathname.split("/app/")[1]).sort();
    const before = paths.slice();
    return { scope: registration.scope, paths, names, after: (await cache.keys()).map(r => new URL(r.url).pathname.split("/app/")[1]).sort(), before };
  });
  expect(state.scope).toMatch(/\/03_KNOWLEDGE_GRAPH\/app\/$/);
  expect(state.paths).toEqual(["app.css","app.js","icons/icon-192.png","icons/icon-512.png","index.html","manifest.webmanifest"]);
  // Assert the real responses bypass the service worker; cache keys alone
  // would not catch a worker that returns cached HTML to a POST or query.
  for (const [url, method] of [["./index.html?network-probe=1", "GET"], ["./index.html", "POST"], ["../source-intake.html", "GET"]]) {
    const responsePromise = page.waitForResponse(r =>
      r.url() === new URL(url, page.url()).href && r.request().method() === method);
    await page.evaluate(async ({url, method}) => {
      await fetch(url, method === "POST" ? { method, body: "isolated-test" } : { cache: "no-store" });
    }, {url, method});
    expect((await responsePromise).fromServiceWorker()).toBe(false);
  }
  const keysAfterProbes = await page.evaluate(async () =>
    (await (await caches.open("sach-troi-pwa-shell-v1")).keys()).map(r => new URL(r.url).pathname.split("/app/")[1]).sort());
  expect(keysAfterProbes).toEqual(state.before);
  expect(state.names).toContain("unrelated-test-cache");
  expect(state.names).not.toContain("sach-troi-pwa-shell-test-old");
  await context.setOffline(true);
  await page.reload();
  await selected(page, "home");
  await expect(page.locator("[data-network]")).toContainText("Ngoại tuyến");
  await page.goto("/03_KNOWLEDGE_GRAPH/app/");
  await selected(page, "home");
  await expect(page.locator("[data-network]")).toContainText("Ngoại tuyến");
  await page.locator('[data-tab="library"]').click();
  await selected(page, "library");
  await context.setOffline(false);
});

test("iPhone-sized WebKit emulation navigation", async ({ baseURL }, testInfo) => {
  const browser = await webkit.launch();
  try {
    const context = await browser.newContext({ ...devices["iPhone 13"], baseURL, reducedMotion: "reduce" });
    const page = await context.newPage();
    await open(page);
    for (const id of TABS) {
      await page.locator('[data-tab="' + id + '"]').tap();
      await selected(page, id);
      const viewport = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
      expect(viewport[0]).toBeLessThanOrEqual(viewport[1]);
    }
    await page.locator('[data-tab="home"]').tap();
    await page.screenshot({ path: testInfo.outputPath("pwa-home-iphone-webkit.png"), fullPage: true });
  } finally { await browser.close(); }
});
