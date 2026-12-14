const { test, expect } = require("@playwright/test");

const url = "/03_KNOWLEDGE_GRAPH/command-center.html";

const workspaceGroup = view => ["launchpad","registry","products"].includes(view) ? "library" : ["agents","activity","performance","architecture","settings"].includes(view) ? "system" : view;
async function openWorkspace(page, view) {
  const group = workspaceGroup(view);
  const primary = page.locator('.navlink[data-section="' + group + '"]');
  if (!(await primary.isVisible())) await page.locator("#menu").click();
  if (group === view) { await primary.click(); return; }
  const secondary = page.locator('.subnavlink[data-section="' + view + '"]');
  if (!(await secondary.isVisible())) await primary.click();
  await secondary.click();
}


test("search and category filters keep the stage, selection and inspector in sync", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(url);
  await expect(page.locator("#countNodes")).not.toHaveText("—");
  await openWorkspace(page,"architecture");
  await expect(page.locator("#architecture")).toHaveAttribute("open", "");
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

for (const width of [320, 390, 1366, 1920]) {
  test(`navigation remains usable without horizontal overflow at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: width === 1920 ? 1080 : 768 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(url);
    if (width <= 850) await page.locator("#menu").click();
    await expect(page.getByRole("navigation", { name: "Điều hướng SÁCH TRỜI" })).toBeVisible();
    await openWorkspace(page,"architecture");
    await expect(page.locator("#architecture")).toHaveAttribute("open", "");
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

test("captures Command Center before/after browser evidence", async ({ browser, baseURL }, testInfo) => {
  test.skip(!process.env.ST_WEB_BASE_SHA, "Run in the dedicated evidence step with the PR base SHA");
  test.setTimeout(90000);
  const fs = require("node:fs/promises");
  const { execFileSync } = require("node:child_process");
  const { gzipSync } = require("node:zlib");
  const path = require("node:path");
  const base = process.env.ST_WEB_BASE_SHA;
  expect(base).toMatch(/^[0-9a-f]{40}$/);
  const rel = "03_KNOWLEDGE_GRAPH/command-center.html";
  const original = execFileSync("git", ["show", base + ":" + rel]);
  const candidate = await fs.readFile(rel);
  const temp = "03_KNOWLEDGE_GRAPH/.command-center-baseline-" + process.pid + ".html";
  const samples = [];
  const variants = [
    { name: "base", route: "/" + temp, content: original },
    { name: "candidate", route: url, content: candidate }
  ];
  const dims = [{ width: 1366, height: 768 }, { width: 390, height: 844 }];
  await fs.writeFile(temp, original, { flag: "wx" });
  try {
    for (const viewport of dims) {
      for (let repeat = 0; repeat < 3; repeat++) {
        // Alternate order to reduce systematic warm-up bias.
        for (const variant of repeat % 2 ? [...variants].reverse() : variants) {
          const context = await browser.newContext({ viewport, reducedMotion: "reduce", baseURL });
          try {
            const page = await context.newPage();
            const errors = [];
            page.on("pageerror", e => errors.push(e.message));
            await page.addInitScript(() => {
              const m = window.__stLabMetrics = { lcp: null, cls: null, longTasks: null };
              const supported = PerformanceObserver.supportedEntryTypes || [];
              if (supported.includes("largest-contentful-paint")) {
                new PerformanceObserver(list => { for (const e of list.getEntries()) m.lcp = e.startTime; }).observe({ type: "largest-contentful-paint", buffered: true });
              }
              if (supported.includes("layout-shift")) {
                m.cls = 0;
                new PerformanceObserver(list => { for (const e of list.getEntries()) if (!e.hadRecentInput) m.cls += e.value; }).observe({ type: "layout-shift", buffered: true });
              }
              if (supported.includes("longtask")) {
                m.longTasks = 0;
                new PerformanceObserver(list => { m.longTasks += list.getEntries().length; }).observe({ type: "longtask", buffered: true });
              }
            });
            const response = await page.goto(variant.route, { waitUntil: "load" });
            expect(response.ok()).toBe(true);
            await expect(page.locator("#countNodes")).not.toHaveText("—");
            await page.evaluate(() => document.fonts.ready);
            // Fixed quiet observation window; these are lab observations, not field CWV.
            await page.waitForTimeout(750);
            const metrics = await page.evaluate(() => {
              const n = performance.getEntriesByType("navigation")[0];
              const resources = performance.getEntriesByType("resource");
              return { ...window.__stLabMetrics, domContentLoadedMs: n.domContentLoadedEventEnd,
                loadMs: n.loadEventEnd, documentTransferBytes: n.transferSize,
                resourceTransferBytes: resources.reduce((total, r) => total + r.transferSize, 0),
                resourceCount: resources.length, domNodes: document.querySelectorAll("*").length,
                horizontalOverflow: document.documentElement.scrollWidth > innerWidth,
                navigationVisible: !!document.querySelector(".links")?.getClientRects().length,
                navigationAvailable: !!document.querySelector(".links")?.getClientRects().length || !!document.querySelector("#menu")?.getClientRects().length };
            });
            let jsHeapUsedBytes = null;
            const cdp = await context.newCDPSession(page);
            await cdp.send("Performance.enable");
            const heap = await cdp.send("Performance.getMetrics");
            jsHeapUsedBytes = heap.metrics.find(m => m.name === "JSHeapUsedSize")?.value ?? null;
            await cdp.detach();
            samples.push({ variant: variant.name, viewport, repeat: repeat + 1,
              sourceBytes: variant.content.length, sourceGzipBytes: gzipSync(variant.content).length,
              ...metrics, jsHeapUsedBytes, pageErrors: errors });
            if (variant.name === "candidate") {
              expect(errors).toEqual([]);
              expect(metrics.horizontalOverflow).toBe(false);
              expect(metrics.navigationAvailable).toBe(true);
            }
            if (repeat === 2) {
              await page.screenshot({ path: testInfo.outputPath(variant.name + "-" + viewport.width + ".png"), fullPage: true, animations: "disabled" });
              await page.screenshot({ path: testInfo.outputPath(variant.name + "-viewport-" + viewport.width + ".png"), animations: "disabled" });
            }
          } finally { await context.close(); }
        }
      }
    }
  } finally { await fs.unlink(temp); }
  const evidence = { baseSha: base, candidateSha: process.env.ST_WEB_HEAD_SHA || null,
    browser: browser.version(), node: process.version, platform: process.platform,
    playwright: require("@playwright/test/package.json").version,
    caveats: ["Local HTTP server on CI, fresh browser contexts, 750ms observation after load; no real device or network simulation", "LCP and CLS are initial lab observations, not field metrics; no INP claim", "JSHeapUsedSize is not browser RSS or GPU memory", "gzip is measured on the HTML source only; resource transfer is reported separately", "No timing pass/fail gate until a stable baseline exists"], samples };
  const reportPath = testInfo.outputPath("command-center-evidence.json");
  await fs.writeFile(reportPath, JSON.stringify(evidence, null, 2));
  console.log("COMMAND_CENTER_EVIDENCE " + JSON.stringify(evidence));
});

test("Event Horizon theme, Eco and quick search work without changing learning data", async ({ page }) => {
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(url);
  await expect(page.locator("body")).toHaveAttribute("data-theme", "space");
  await expect(page.locator(".orbitart svg")).toBeVisible();
  for (const [name,theme] of [["Blue Singularity","blue"],["Violet Singularity","aurora"],["Event Horizon","space"]]) {
    await page.getByRole("button",{name,exact:true}).click();
    await expect(page.locator("body")).toHaveAttribute("data-theme",theme);
  }
  await page.locator("#eco").click();
  await expect(page.locator("body")).toHaveClass(/\beco\b/);
  await expect(page.locator("#eco")).toHaveAttribute("aria-pressed","true");
  await page.locator("#quicksearch").click();
  await expect(page.locator("#palette")).toBeVisible();
  await page.locator("#query").fill("kien truc");
  await page.locator("#results button").first().click();
  await expect(page.locator("#palette")).not.toBeVisible();
  await expect(page.locator("#architecture")).toHaveAttribute("open","");
  await expect(page.locator("#search")).toBeVisible();
  expect(errors).toEqual([]);
});

test("Event Horizon launchpad exposes all 12 existing companion pages", async ({ page, request }) => {
  await page.goto(url);
  const links = page.locator("#launchpad a.launchitem");
  await expect(links).toHaveCount(12);
  const targets = await links.evaluateAll(nodes => nodes.map(a => a.href));
  expect(new Set(targets).size).toBe(12);
  for (const target of targets) {
    expect(new URL(target).origin).toBe(new URL(page.url()).origin);
    const response = await request.get(target);
    expect(response.ok(), target).toBe(true);
  }
  await page.locator("#quicksearch").click();
  await page.locator("#query").fill("OCR");
  await page.locator("#results button").first().click();
  await expect(page.locator("#palette")).not.toBeVisible();
  await expect(page.locator("#launchpad")).toBeVisible();
  await expect(page.locator('#launchpad a[href="./repository-registry.html"]')).toContainText("66 hồ sơ");
  await expect(page.locator("#agents a.agent")).toHaveCount(6);
  await expect(page.locator("#agents a.agent").filter({hasText:"LangGraph"})).toHaveAttribute("href", /\/pull\/174$/);
  await expect(page.locator("#agents a.agent").filter({hasText:"REA Agents"})).toContainText("Đã đánh giá");
  await expect(page.locator("#agents a.agent").filter({hasText:"Codex"})).toContainText("Chưa xác nhận");
  await expect(page.locator(".notice")).toContainText("không phải giám sát live");
  await expect(page.locator(".foot")).toContainText("4dfc1e8");
});

test("Glass Dock switches actual workspace panels, history and settings without duplicate content", async ({ page }, testInfo) => {
  await page.setViewportSize({ width:1366, height:768 });
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.goto(url);
  await expect(page.locator("#overview")).toHaveAttribute("data-view","overview");
  await expect(page.locator("#overview-shortcuts")).toBeVisible();
  const buttons=page.locator(".navlink");
  await expect(buttons).toHaveCount(5);
  const views=[["learning","#learning-tools"],["universe","#universe"],["agents","#agents"],["registry","#registry"],["products","#products"],["launchpad","#launchpad"],["activity","#activity"],["performance","#performance"],["architecture","#architecture"],["settings","#settings"]];
  const initialCount=await page.locator("main section, main details").count();
  for(let round=0;round<2;round++){
    for(const [view,selector] of views){
      await openWorkspace(page,view);
      await expect(page.locator("#overview")).toHaveAttribute("data-view",view);
      await expect(page.locator(selector)).toBeVisible();
      await expect(page.locator('.navlink[aria-current]')).toHaveCount(1);
      await expect(page.locator(`.navlink[data-section="${workspaceGroup(view)}"]`)).toHaveAttribute("aria-current",workspaceGroup(view)===view?"page":"location");
      if(workspaceGroup(view)!==view)await expect(page.locator(`.subnavlink[data-section="${view}"]`)).toHaveAttribute("aria-current","page");
      await expect(page.locator("#overview-shortcuts")).toBeHidden();
      expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    }
  }
  expect(await page.locator("main section, main details").count()).toBe(initialCount);
  await page.goBack();
  await expect(page.locator("#overview")).toHaveAttribute("data-view","architecture");
  await page.goForward();
  await expect(page.locator("#overview")).toHaveAttribute("data-view","settings");
  await page.locator("#docktoggle").click();
  await expect(page.locator("#docktoggle")).toHaveAttribute("aria-expanded","true");
  await expect(page.locator("body")).toHaveClass(/\bdock-expanded\b/);
  await page.locator("#settings-dock").click();
  await expect(page.locator("#docktoggle")).toHaveAttribute("aria-expanded","false");
  await page.locator("#settings-eco").click();
  await expect(page.locator("#eco")).toHaveAttribute("aria-pressed","true");
  await page.locator('.navlink[data-section="overview"]').focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#overview-shortcuts")).toBeVisible();
  await expect(page.locator("#agents")).toBeVisible();
  await expect(page.locator("#agents .ai-overview")).toBeVisible();
  await expect(page.locator("#option-learning")).toBeVisible();
  await expect(page.locator("#overview-shortcuts")).toHaveCSS("animation-name","none");
  await page.locator("#eco").click();
  await openWorkspace(page,"products");
  await expect(page.locator("#products")).toBeVisible();
  await expect(page.locator("#learning")).toBeHidden();
  await expect(page.locator("#products")).toHaveCSS("animation-name","panel-in");
  await page.screenshot({path:testInfo.outputPath("dock-products-1366.png"),animations:"disabled"});
  await page.locator('.navlink[data-section="overview"]').click();
  await page.screenshot({path:testInfo.outputPath("dock-overview-1366.png"),animations:"disabled"});
  await page.setViewportSize({width:1920,height:1080});
  await page.screenshot({path:testInfo.outputPath("dock-overview-1920.png"),animations:"disabled"});
  expect(errors).toEqual([]);
});

test("Option 3 split overview and Liquid Glass magnification are functional and reversible", async ({ page }, testInfo) => {
  await page.setViewportSize({width:1366,height:768});
  await page.emulateMedia({reducedMotion:"no-preference"});
  const errors=[];
  page.on("pageerror", e=>errors.push(e.message));
  await page.goto(url);
  await expect(page.locator("#option-learning")).toBeVisible();
  await expect(page.locator("#option-universe")).toBeVisible();
  await expect(page.locator("#option-tutor")).toBeVisible();
  const hero=await page.locator("#learning").boundingBox();
  const learning=await page.locator("#option-learning").boundingBox();
  expect(learning.x).toBeGreaterThan(hero.x+hero.width-1);
  const learningButton=page.locator('.navlink[data-section="learning"]');
  await learningButton.focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.locator('.navlink[data-section="universe"]')).toBeFocused();
  await page.keyboard.press("ArrowUp");
  await expect(learningButton).toBeFocused();
  await expect(page.locator("#docktoggle")).toHaveAttribute("aria-controls","side");
  await expect(page.locator("#overview")).toHaveAttribute("data-view","overview");
  const button=page.locator('.navlink[data-section="library"]');
  const lens=button.locator(".dock-lens");
  const before=await lens.boundingBox();
  const origin=await button.boundingBox();
  await page.mouse.move(origin.x+origin.width/2,origin.y+origin.height/2);
  await expect(button).toHaveAttribute("data-magnified","true");
  await expect.poll(async()=> (await lens.boundingBox()).width/before.width).toBeGreaterThan(1.6);
  const adjacent=page.locator('.navlink[data-section="system"]');
  const adjacentMag=await adjacent.evaluate(el=>Number(el.style.getPropertyValue("--mag")));
  expect(adjacentMag).toBeGreaterThan(0);
  expect(adjacentMag).toBeLessThan(1);
  await expect.poll(async()=>Math.abs(parseFloat(await adjacent.evaluate(el=>el.style.getPropertyValue("--mag-shift"))))).toBeGreaterThan(0);
  const after=await button.boundingBox();
  expect(Math.abs(after.y-origin.y)).toBeLessThan(1);
  expect(Math.abs(after.height-origin.height)).toBeLessThan(1);
  await page.screenshot({path:testInfo.outputPath("option3-magnified-1366.png"),animations:"disabled"});
  await page.mouse.move(800,70);
  await expect.poll(async()=> (await lens.boundingBox()).width/before.width).toBeLessThan(1.02);
  await page.screenshot({path:testInfo.outputPath("option3-overview-1366.png"),animations:"disabled"});
  await page.locator("#eco").click();
  await page.mouse.move(origin.x+origin.width/2,origin.y+origin.height/2);
  await expect(button).not.toHaveAttribute("data-magnified","true");
  await expect.poll(async()=> (await lens.boundingBox()).width/before.width).toBeLessThan(1.02);
  await page.locator("#eco").click();
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.mouse.move(origin.x+origin.width/2,origin.y+origin.height/2);
  await expect(button).not.toHaveAttribute("data-magnified","true");
  await expect(lens).toHaveCSS("transform","none");
  await page.setViewportSize({width:1920,height:1080});
  await page.screenshot({path:testInfo.outputPath("option3-overview-1920.png"),animations:"disabled"});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.emulateMedia({reducedMotion:"no-preference"});
  await button.hover();
  await expect(button).toHaveAttribute("data-magnified","true");
  await expect.poll(async()=> (await lens.boundingBox()).width/before.width).toBeGreaterThan(1.6);
  await page.screenshot({path:testInfo.outputPath("option3-magnified-1920.png"),animations:"disabled"});
  await page.mouse.move(800,70);
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.locator("#menu").click();
  await button.click();
  await expect(page.locator("#overview")).toHaveAttribute("data-view","launchpad");
  await expect(page.locator("#launchpad")).toBeVisible();
  await expect(page.locator('.navlink[data-section="library"]')).toHaveAttribute("aria-current","location");
  await expect(page.locator('.subnavlink[data-section="launchpad"]')).toHaveAttribute("aria-current","page");
  await page.locator("#menu").click();
  await page.locator('.navlink[data-section="system"]').click();
  await expect(page.locator("#overview")).toHaveAttribute("data-view","agents");
  await expect(page.locator("#agents .agentlist")).toBeVisible();
  await expect(page.locator("#option-learning")).toBeHidden();
  expect(errors).toEqual([]);
});

test("Real benchmark and registry charts support hover, pin and keyboard without mutating totals", async ({page})=>{
  await page.setViewportSize({width:1366,height:768});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.goto(url);
  await openWorkspace(page,"performance");
  const bars=page.locator(".perf-bar");
  await expect(bars).toHaveCount(4);
  await expect(page.locator("#perf-value")).toHaveText("132");
  await bars.nth(2).hover();
  await expect(page.locator("#perf-value")).toHaveText("64");
  await bars.nth(2).click();
  await expect(bars.nth(2)).toHaveAttribute("aria-pressed","true");
  await page.mouse.move(800,70);
  await expect(page.locator("#perf-value")).toHaveText("64");
  await bars.nth(2).focus();
  await page.keyboard.press("ArrowRight");
  await expect(bars.nth(3)).toBeFocused();
  await expect(page.locator("#perf-value")).toHaveText("92");
  await page.keyboard.press("Enter");
  await expect(bars.nth(3)).toHaveAttribute("aria-pressed","true");
  await openWorkspace(page,"registry");
  await expect(page.locator("#registry-donut")).toBeVisible();
  await expect(page.locator(".reg-arc")).toHaveCount(9);
  await expect(page.locator("#reg-value")).toHaveText("66");
  const choices=page.locator(".reg-choice");
  const counts=await choices.evaluateAll(bs=>bs.map(b=>Number(b.dataset.count)));
  expect(counts.reduce((a,b)=>a+b,0)).toBe(66);
  const tested=choices.filter({hasText:"Đã kiểm thử"});
  await tested.hover();
  await expect(page.locator("#reg-value")).toHaveText("10");
  await tested.click();
  await expect(tested).toHaveAttribute("aria-pressed","true");
  await page.mouse.move(800,70);
  await expect(page.locator("#reg-value")).toHaveText("10");
  await tested.click();
  await expect(page.locator("#reg-value")).toHaveText("66");
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  expect(errors).toEqual([]);
});

test("Astryx foundation tokens preserve keyboard focus and dark themes without a framework", async ({page})=>{
  await page.setViewportSize({width:1366,height:768});
  await page.goto(url);
  const nav=page.locator('.navlink[data-section="learning"]');
  for(const theme of ["space","blue","aurora"]){
    await page.locator('.themebtn[data-theme="'+theme+'"]').click();
    await page.keyboard.press("Tab");
    await nav.focus();
    await expect(nav).toBeFocused();
    await expect(nav).toHaveCSS("outline-width","2px");
    await expect(nav).toHaveCSS("outline-style","solid");
    await expect(nav).toHaveCSS("outline-offset","-4px");
    const actual=await nav.evaluate(el=>getComputedStyle(el).outlineColor);
    const expected=await nav.evaluate(el=>{const t=document.createElement("span");t.style.color="var(--accent)";el.append(t);const v=getComputedStyle(t).color;t.remove();return v});
    expect(actual).toBe(expected);
  }
  await page.keyboard.press("ArrowDown");
  await expect(page.locator('.navlink[data-section="universe"]')).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#universe")).toBeVisible();
  await openWorkspace(page,"settings");
  await expect(page.locator('#settings a[href*="meta/astryx/tree/"]')).toBeVisible();
  await expect(page.locator("#settings")).toHaveCSS("padding-top","16px");
  await page.setViewportSize({width:390,height:844});
  await expect(page.locator("#settings")).toHaveCSS("padding-top","12px");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});

test("Mastery scale and real tutor handoff preserve source and do not claim saved progress",async({page})=>{await page.goto(url);await expect(page.locator(".level-scale span")).toHaveCount(6);await expect(page.locator(".level-scale span").last()).toHaveText("5");await page.locator('#option-tutor [data-jump="learning"]').click();await expect(page.locator("#tutor-composer")).toBeVisible();await expect(page.locator("#tutor-prepare")).toBeDisabled();await page.locator("#tutor-topic").fill("Ho ra máu");await expect(page.locator("#tutor-prepare")).toBeEnabled();await page.locator("#tutor-prepare").click();await expect(page.locator("#tutor-ready")).toBeVisible();const prompt=await page.locator("#tutor-prompt").inputValue();expect(prompt).toContain("Ho ra máu");expect(prompt).toContain("không tự tạo câu bù");expect(new URL(await page.locator("#tutor-open").getAttribute("href")).searchParams.get("q")).toBe(prompt);await expect(page.locator("#tutor-status")).toContainText("chưa gửi");await page.locator("#tutor-topic").fill("");await expect(page.locator("#tutor-ready")).toBeHidden();await expect(page.locator("#tutor-open")).not.toHaveAttribute("href",/.+/);await page.locator('.navlink[data-section="universe"]').click();await expect(page.locator('#universe a[href="./universe.html"]')).toBeVisible();});


// Event Horizon V1.1: preserve V1 and test the approved separate workspace.
const hybridUrl = "/03_KNOWLEDGE_GRAPH/event-horizon-v1-1.html";
test("V1.1 groups resolve to existing workspace routes and V1 panels", async ({ page, request }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(hybridUrl);
  const groups = ["overview", "learning", "universe", "library", "system"];
  await expect(page.locator(".navlink")).toHaveCount(groups.length);
  for (const group of groups) {
    await page.locator('.navlink[href="#' + group + '"]').click();
    await expect(page.locator("#" + group)).toBeVisible();
    await expect(page.locator(".view:visible")).toHaveCount(1);
    await expect(page.locator('.navlink[href="#' + group + '"]')).toHaveAttribute("aria-current", "page");
  }
  await page.goBack();
  await expect(page.locator("#library")).toBeVisible();
  const routes = await page.locator("a[href]").evaluateAll(links => [...new Set(links.map(a => a.href))]);
  const prefix = "https://t7kpmjbbnp-byte.github.io/my-personal-learning-system/";
  const local = routes.filter(href => href.startsWith(prefix));
  expect(local.length).toBeGreaterThanOrEqual(12);
  const pages = [...new Set(local.map(href => href.slice(prefix.length).split("#")[0]))];
  for (const target of pages) {
    const response = await request.get("/03_KNOWLEDGE_GRAPH/" + target);
    expect(response.ok(), target).toBeTruthy();
  }
  for (const href of local.filter(href => href.includes("command-center.html#"))) {
    const section = href.split("#")[1];
    await page.goto("/03_KNOWLEDGE_GRAPH/command-center.html#" + section);
    await expect(page.locator(".main")).toHaveAttribute("data-view", section);
    await expect(page.locator("#" + section)).toBeVisible();
  }
  expect(errors).toEqual([]);
});

for (const width of [320, 390, 768, 1366]) {
  test("V1.1 navigation and tutor remain usable at " + width + "px", async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(hybridUrl);
    for (const group of ["overview", "learning", "universe", "library", "system"]) {
      await page.locator('.navlink[href="#' + group + '"]').click();
      await expect(page.locator("#" + group)).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    }
    await page.locator("#theme").selectOption("blue");
    await expect(page.locator("html")).toHaveAttribute("data-theme", "blue");
    await page.locator("#eco").click();
    await expect(page.locator("#eco")).toHaveAttribute("aria-pressed", "true");
    await page.locator("#search").fill("kho cong cu");
    await expect(page.locator("#search-results a[href$='repository-registry.html']")).toBeVisible();
    await page.locator('.navlink[href="#learning"]').click();
    await expect(page.locator("#prepare")).toBeDisabled();
    await page.locator("#topic").fill("Ho ra máu");
    await page.locator("#prepare").click();
    await expect(page.locator("#ready")).toBeVisible();
    const prompt = await page.locator("#prompt").inputValue();
    expect(prompt).toContain("Ho ra máu");
    expect(prompt).toContain("không tự tạo câu bù");
    expect(new URL(await page.locator("#chatlink").getAttribute("href")).searchParams.get("q")).toBe(prompt);
    await expect(page.locator("#tutor-status")).toContainText("chưa gửi");
    await page.locator("#topic").fill("");
    await expect(page.locator("#ready")).toBeHidden();
    await expect(page.locator("#chatlink")).not.toHaveAttribute("href", /.+/);
    expect(errors).toEqual([]);
  });
}

test("V1.1 M3 semantic roles, touch targets and focus continuity", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(hybridUrl);
  await page.locator('#overview a.action[href="#learning"]').focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#learning")).toBeVisible();
  await expect(page.locator("#main")).toBeFocused();
  await expect(page).toHaveTitle(/Học tập/);
  for (const theme of ["space", "blue", "aurora"]) {
    await page.locator("#theme").selectOption(theme);
    const audit = await page.evaluate(() => {
      const style = getComputedStyle(document.documentElement);
      const lum = hex => {
        const channels = hex.trim().slice(1).match(/../g).map(x => parseInt(x, 16) / 255);
        return channels.map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4)
          .reduce((sum,c,i) => sum+c*[.2126,.7152,.0722][i],0);
      };
      const pairs = [["--text","--surface"],["--muted","--surface-2"],["--primary","--on-primary"],["--secondary","--surface-2"]];
      const ratios = pairs.map(([a,b]) => {
        const values = [lum(style.getPropertyValue(a)),lum(style.getPropertyValue(b))].sort((x,y)=>y-x);
        return (values[0]+.05)/(values[1]+.05);
      });
      const targets = [...document.querySelectorAll(".navlink,.control,.action")].filter(e => e.getClientRects().length).map(e=>e.getBoundingClientRect());
      return { ratios, targets: targets.map(r=>[r.width,r.height]) };
    });
    expect(audit.ratios.every(r=>r>=4.5), theme+" semantic text color pairs").toBeTruthy();
    expect(audit.targets.every(([w,h])=>w>=48&&h>=48), theme+" priority controls").toBeTruthy();
  }
});


test("Unified workspace contextual returns resolve to original panels", async ({ page }) => {
  for (const [file, section] of [
    ["repository-registry.html", "registry"],
    ["architecture.html", "architecture"],
    ["knowledge-map.html", "universe"]
  ]) {
    await page.goto("/03_KNOWLEDGE_GRAPH/" + file);
    const back = page.locator('a[href="./command-center.html#' + section + '"]');
    await expect(back).toBeVisible();
    await back.click();
    await expect(page).toHaveURL(new RegExp("command-center\\.html#" + section + "$"));
    await expect(page.locator("#overview")).toHaveAttribute("data-view", section);
    await expect(page.locator("#" + section)).toBeVisible();
  }
});

const lobbyUrl = "/03_KNOWLEDGE_GRAPH/index.html";
const universeUrl = "/03_KNOWLEDGE_GRAPH/universe.html";
const fixtureToken = "fixture-navigation-only";
const workerOrigin = "https://sach-troi-sync.h4grph4ms2.workers.dev";

async function stubWorkspaceRequests(page, baseURL, { eventsStatus = 200 } = {}) {
  const origin = new URL(baseURL).origin;
  await page.route("**/*", async route => {
    const request = route.request();
    const requestUrl = new URL(request.url());
    if (requestUrl.origin === origin) return route.continue();
    if (requestUrl.origin !== workerOrigin || request.method() !== "GET" ||
        request.headers().authorization !== "Bearer " + fixtureToken) {
      return route.abort();
    }
    if (requestUrl.href === workerOrigin + "/v1/states") {
      return route.fulfill({ json: { states: [] } });
    }
    if (requestUrl.href === workerOrigin + "/v1/events?topicId=__SACH_TROI_AUTH_CHECK__") {
      return route.fulfill({
        status: eventsStatus,
        json: eventsStatus === 401 ? { error: "unauthorized" } : { events: [] }
      });
    }
    return route.abort();
  });
}

test("Lobby returns to learning and Universe redirects without a session", async ({ page, baseURL }) => {
  await stubWorkspaceRequests(page, baseURL);
  await page.goto(lobbyUrl);
  await expect(page.locator("#cosmicLoginButton")).toBeVisible();
  await expect(page.locator("#ownerLoginDialog")).toBeHidden();
  await page.locator('.workspace-return[href="./command-center.html#learning"]').click();
  await expect(page).toHaveURL(/command-center\.html#learning$/);
  await expect(page.locator("#learning")).toBeVisible();
  await openWorkspace(page, "universe");
  await page.locator('#universe a[href="./universe.html"]').click();
  await expect(page).toHaveURL(/index\.html\?login=required$/);
});

test("Authenticated Universe returns from the page and the Lobby iframe", async ({ page, baseURL }) => {
  await stubWorkspaceRequests(page, baseURL);
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(lobbyUrl);
  await page.evaluate(token => localStorage.setItem("sach_troi_session", token), fixtureToken);
  await page.goto(universeUrl);
  await expect(page).toHaveURL(/universe\.html$/);
  const returnLink = '.toolbar a[href="./command-center.html#universe"]';
  const back = page.locator(returnLink);
  await expect(back).toBeVisible();
  await expect(back).toHaveAttribute("target", "_top");
  await expect(page.locator('.toolbar a[href="./index.html"]')).toHaveAttribute("target", "_top");
  await back.click();
  await expect(page).toHaveURL(/command-center\.html#universe$/);
  await expect(page.locator("#universe")).toBeVisible();

  await page.goto(lobbyUrl);
  const openMap = page.getByRole("button", { name: "Mở bản đồ SÁCH TRỜI", exact: true });
  await expect(openMap).toBeEnabled();
  await openMap.click();
  await expect(page.locator(".cosmic-login-content")).toHaveClass(/\bmap-ready\b/);
  const frame = page.frameLocator("#cosmicMapFrame");
  const view = frame.locator("#universeView");
  await expect(view).toBeVisible();
  expect(await view.evaluate(element => element.ownerDocument.URL)).toBe(
    new URL(universeUrl + "?fromLobby=1", baseURL).href
  );
  const embedded = frame.locator(returnLink);
  await expect(embedded).toBeVisible();
  await embedded.focus();
  await expect(embedded).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/command-center\.html#universe$/);
  await expect(page.locator("#universe")).toBeVisible();
});

test("Lobby clears a session rejected with 401 and opens login on click", async ({ page, baseURL }) => {
  await stubWorkspaceRequests(page, baseURL, { eventsStatus: 401 });
  await page.goto(lobbyUrl);
  await page.evaluate(token => localStorage.setItem("sach_troi_session", token), fixtureToken);
  const rejectedSession = page.waitForResponse(workerOrigin + "/v1/events?topicId=__SACH_TROI_AUTH_CHECK__");
  await page.reload();
  expect((await rejectedSession).status()).toBe(401);
  await expect(page.locator("#cosmicLoginStatus")).toContainText("PHIÊN ĐĂNG NHẬP HẾT HẠN");
  expect(await page.evaluate(() => localStorage.getItem("sach_troi_session"))).toBeNull();
  await page.getByRole("button", { name: "Mở SÁCH TRỜI", exact: true }).click();
  await expect(page.locator("#ownerLoginDialog")).toBeVisible();
  const iframe = page.locator("#cosmicMapFrame");
  await expect(iframe).toBeHidden();
  await expect(iframe).not.toHaveAttribute("src");
});

test("V2 journey from Lobby to study, Tutor, 3D and back", async ({page,baseURL})=>{
  await stubWorkspaceRequests(page,baseURL);
  await page.setViewportSize({width:1366,height:768});
  await page.goto(lobbyUrl);
  await page.evaluate(token=>localStorage.setItem("sach_troi_session",token),fixtureToken);
  await page.locator(".workspace-return").click();
  const topic=page.locator("#study-browser details").filter({hasText:"Ho ra máu"});
  await topic.locator("summary").click();
  await expect(topic.locator(".study-files a")).toHaveCount(3);
  await topic.getByText("Ôn với Tutor").click();
  await expect(page.locator("#tutor-topic")).toHaveValue("Ho ra máu");
  await page.locator("#tutor-prepare").click();
  await expect(page.locator("#tutor-prompt")).toHaveValue(/Ho ra máu/);
  await page.locator("#learning a[href='./universe.html']").click();
  const view=page.locator("#universeView");
  await expect(view).toHaveClass(/universe-3d-ready/,{timeout:10000});
  await page.locator("#galaxies [data-galaxy]").first().evaluate(el=>el.dispatchEvent(new MouseEvent("click",{bubbles:true})));
  await expect(view).toHaveClass(/mother-3d-ready/);
  await page.locator("#motherSystemExplore").click();
  await expect(view).toHaveClass(/scene3-active/);
  await page.locator("#planetBack").click();
  await expect(view).toHaveClass(/mother-3d-ready/);
  await page.locator("#galaxyBack").click();
  await expect(view).toHaveClass(/universe-3d-ready/);
  await page.locator('.toolbar a[href="./command-center.html#universe"]').click();
  await expect(page).toHaveURL(/command-center\.html#universe$/);
  await openWorkspace(page,"learning");
  await expect(page.locator("#study-browser output")).toHaveText("8 chuyên đề · 144 câu");
});
