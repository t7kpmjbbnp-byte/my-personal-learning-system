import { chromium } from "playwright";
import fs from "node:fs/promises";

const baseUrl = "http://127.0.0.1:4173/index.html";
await fs.mkdir("artifacts", { recursive: true });

async function runViewport(name, width, height, options = {}) {
  const browser = await chromium.launch({
    headless: true,
    args: [
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-webgl",
      "--ignore-gpu-blocklist",
      "--disable-dev-shm-usage",
      "--ignore-certificate-errors"
    ]
  });
  const context = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: name === "mobile" || name === "mobile-reduced-motion" ? 2 : 1,
    reducedMotion: options.reducedMotion || "no-preference"
  });
  const page = await context.newPage();
  const consoleErrors = [];
  const failedRequests = [];
  let loginCalls = 0;
  let stateCalls = 0;
  let eventCalls = 0;

  page.on("console", msg => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", error => consoleErrors.push(error.message));
  page.on("requestfailed", request => failedRequests.push(request.url()));

  await page.addInitScript(() => {
    const nativeRaf = window.requestAnimationFrame.bind(window);
    const nativeCancelRaf = window.cancelAnimationFrame.bind(window);
    const rafStats = { scheduled: 0, cancelled: 0, pending: new Set() };
    Object.defineProperty(window, "__cosmicRafStats", { value: rafStats });
    window.requestAnimationFrame = callback => {
      let id;
      id = nativeRaf(timestamp => {
        rafStats.pending.delete(id);
        callback(timestamp);
      });
      rafStats.pending.add(id);
      rafStats.scheduled++;
      return id;
    };
    window.cancelAnimationFrame = id => {
      if (rafStats.pending.delete(id)) rafStats.cancelled++;
      nativeCancelRaf(id);
    };
    window.prompt = () => { throw new Error("Native prompt must not be used in fullscreen flow"); };
    let activeFullscreenElement = null;
    Object.defineProperty(document, "fullscreenElement", {
      configurable: true,
      get: () => activeFullscreenElement
    });
    Element.prototype.requestFullscreen = async function () {
      activeFullscreenElement = this;
      document.dispatchEvent(new Event("fullscreenchange"));
    };
    document.exitFullscreen = async function () {
      activeFullscreenElement = null;
      document.dispatchEvent(new Event("fullscreenchange"));
    };
  });
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.hostname !== "sach-troi-sync.h4grph4ms2.workers.dev") {
      await route.continue();
      return;
    }
    if (url.pathname.endsWith("/auth/login")) {
      loginCalls++;
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ token: "ci-browser-test-token" }) });
    } else if (url.pathname.endsWith("/v1/states")) {
      stateCalls++;
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ states: [{ topicId: "ci-test-topic" }] }) });
    } else if (url.pathname.endsWith("/v1/events")) {
      eventCalls++;
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ events: [] }) });
    } else {
      await route.fulfill({ status: 404, contentType: "application/json", body: JSON.stringify({ error: "not_found" }) });
    }
  });

  try {
    await page.goto(baseUrl, { waitUntil: "networkidle", timeout: 45000 });
    await page.waitForFunction(() => {
      const button = document.querySelector("#cosmicLoginButton");
      return button && !button.disabled && button.classList.contains("ship-ready");
    }, { timeout: 12000 });

    const scene = await page.evaluate(() => {
      const canvas = document.querySelector("#cosmic3DScene");
      const gl = canvas?.getContext("webgl2") || canvas?.getContext("webgl");
      return {
        canvasWidth: canvas?.width || 0,
        canvasHeight: canvas?.height || 0,
        webgl: Boolean(gl),
        fallback: document.querySelector(".cosmic-login-lobby")?.dataset.sceneFallback === "true",
        shipButtonReady: document.querySelector("#cosmicLoginButton")?.classList.contains("ship-ready")
      };
    });
    if (!scene.webgl || scene.canvasWidth < 100 || scene.canvasHeight < 100) {
      throw new Error(`${name}: WebGL scene did not initialize: ${JSON.stringify(scene)}`);
    }

    if (options.reducedMotion !== "reduce") {
      const cadence = await page.evaluate(async () => {
        const timestamps = [];
        await new Promise(resolve => {
          const sample = timestamp => {
            timestamps.push(timestamp);
            if (timestamps.length < 241) requestAnimationFrame(sample);
            else resolve();
          };
          requestAnimationFrame(sample);
        });
        const intervals = timestamps.slice(1).map((value, index) => value - timestamps[index]).sort((a, b) => a - b);
        const percentile = p => intervals[Math.min(intervals.length - 1, Math.ceil(p * intervals.length) - 1)] || 0;
        const medianFrameMs = percentile(0.5);
        const p95FrameMs = percentile(0.95);
        return {
          frames: timestamps.length,
          durationMs: Math.round(timestamps[timestamps.length - 1] - timestamps[0]),
          medianFrameMs: Number(medianFrameMs.toFixed(2)),
          p95FrameMs: Number(p95FrameMs.toFixed(2)),
          medianFps: Number((1000 / Math.max(0.01, medianFrameMs)).toFixed(1))
        };
      });
      console.log(`BENCH ${name}: ${JSON.stringify(cadence)} (Chromium CI; RAF cadence, not physical-device GPU FPS)`);
    }

    if (options.reducedMotion === "reduce") {
      await page.waitForTimeout(250);
      const reducedStats = await page.evaluate(() => ({
        scheduled: window.__cosmicRafStats.scheduled,
        pending: window.__cosmicRafStats.pending.size
      }));
      if (reducedStats.scheduled !== 0 || reducedStats.pending !== 0) {
        throw new Error(`${name}: reduced-motion mode still schedules animation frames: ${JSON.stringify(reducedStats)}`);
      }
    } else {
      const beforePause = await page.evaluate(() => ({
        scheduled: window.__cosmicRafStats.scheduled,
        cancelled: window.__cosmicRafStats.cancelled
      }));
      await page.evaluate(() => {
        Object.defineProperty(document, "hidden", { configurable: true, value: true });
        document.dispatchEvent(new Event("visibilitychange"));
      });
      await page.waitForTimeout(150);
      const hiddenStats = await page.evaluate(() => ({
        scheduled: window.__cosmicRafStats.scheduled,
        cancelled: window.__cosmicRafStats.cancelled,
        pending: window.__cosmicRafStats.pending.size
      }));
      if (hiddenStats.scheduled !== beforePause.scheduled || hiddenStats.pending !== 0 ||
          hiddenStats.cancelled < beforePause.cancelled + 1) {
        throw new Error(`${name}: lobby RAF did not pause cleanly while hidden: ${JSON.stringify({ beforePause, hiddenStats })}`);
      }
      await page.evaluate(() => {
        Object.defineProperty(document, "hidden", { configurable: true, value: false });
        document.dispatchEvent(new Event("visibilitychange"));
      });
      await page.waitForTimeout(100);
      const resumedStats = await page.evaluate(() => ({
        scheduled: window.__cosmicRafStats.scheduled,
        pending: window.__cosmicRafStats.pending.size
      }));
      if (resumedStats.scheduled <= hiddenStats.scheduled || resumedStats.pending < 1) {
        throw new Error(`${name}: lobby RAF did not resume after visibility returned: ${JSON.stringify(resumedStats)}`);
      }
    }

    const fullscreen = page.locator("#cosmicFullscreenToggle");
    if (!(await fullscreen.isVisible())) throw new Error(`${name}: fullscreen control is not visible`);
    const fullscreenBox = await fullscreen.boundingBox();
    if (!fullscreenBox || fullscreenBox.x < 0 || fullscreenBox.y < 0 ||
        fullscreenBox.x + fullscreenBox.width > width || fullscreenBox.y + fullscreenBox.height > height) {
      throw new Error(`${name}: fullscreen control is outside the viewport: ${JSON.stringify(fullscreenBox)}`);
    }
    await fullscreen.click();
    await page.waitForFunction(() => document.fullscreenElement?.classList.contains("cosmic-login-lobby"));
    if (!(await fullscreen.textContent()).includes("THOÁT TOÀN MÀN HÌNH")) {
      throw new Error(`${name}: fullscreen label did not update after entering fullscreen`);
    }
    await fullscreen.click();
    await page.waitForFunction(() => !document.fullscreenElement);

    await page.screenshot({ path: `artifacts/cosmic-lobby-${name}.png`, fullPage: true });

    // Probe the visible canvas, not the invisible DOM button. The 3D raycaster
    // must hit the ship mesh and activate the normal owner-login flow.
    const tapShipCanvas = async () => page.evaluate(() => {
      const canvas = document.querySelector("#cosmic3DScene");
      const rect = canvas.getBoundingClientRect();
      for (let y = 30; y <= 85; y += 5) {
        for (let x = 20; x <= 80; x += 5) {
          canvas.dispatchEvent(new PointerEvent("pointerdown", {
            bubbles: true,
            clientX: rect.left + rect.width * x / 100,
            clientY: rect.top + rect.height * y / 100,
            pointerId: 1,
            pointerType: "mouse",
            isPrimary: true
          }));
        }
      }
    });

    // The owner flow is intentionally two-step: authenticate first, then
    // activate the ship to launch. Wait for the authenticated UI before the
    // second raycast so the smoke test exercises the real interaction order.
    await tapShipCanvas();
    await page.locator("#ownerLoginDialog").waitFor({ state: "visible", timeout: 8000 });
    await page.locator("#ownerPassword").fill("ci-test-password");
    await page.locator("#ownerLoginSubmit").click();
    await page.waitForFunction(() =>
      document.querySelector("#cosmicLogoutButton")?.classList.contains("visible") &&
      document.querySelector("#ownerLoginDialog")?.hidden,
      { timeout: 8000 }
    );
    const topDocumentPath = await page.evaluate(() => location.pathname);
    await tapShipCanvas();
    const mapFrame = page.locator("#cosmicMapFrame");
    await mapFrame.waitFor({ state: "visible", timeout: 15000 });
    await mapFrame.evaluate(frame => new Promise((resolve, reject) => {
      if (frame.contentDocument?.readyState === "complete" && frame.contentDocument.querySelector("#universeView")) return resolve();
      const timer = setTimeout(() => reject(new Error("Map iframe did not finish loading")), 15000);
      frame.addEventListener("load", () => {
        clearTimeout(timer);
        const view = frame.contentDocument?.querySelector("#universeView");
        if (view && view.getBoundingClientRect().width > 0) resolve();
        else reject(new Error("Map iframe loaded without a visible universe view"));
      }, { once: true });
    }));
    await page.waitForFunction(() => {
      const frame = document.querySelector("#cosmicMapFrame");
      const view = frame?.contentDocument?.querySelector("#universeView");
      return frame && !frame.hidden && view && view.getBoundingClientRect().width > 0 &&
        document.querySelector(".cosmic-login-content")?.classList.contains("map-ready");
    }, { timeout: 15000 });
    const handoff = await page.evaluate(() => ({
      topDocumentPath: location.pathname,
      framePath: document.querySelector("#cosmicMapFrame")?.contentWindow?.location?.pathname || "",
      fullscreenRetained: document.fullscreenElement === document.querySelector(".cosmic-login-lobby"),
      frameVisible: !document.querySelector("#cosmicMapFrame")?.hidden,
      frameOpacity: Number(getComputedStyle(document.querySelector("#cosmicMapFrame")).opacity),
      lobbyOpacity: Number(getComputedStyle(document.querySelector(".cosmic-login-lobby")).opacity),
      framePointerEvents: getComputedStyle(document.querySelector("#cosmicMapFrame")).pointerEvents
    }));
    if (handoff.topDocumentPath !== topDocumentPath || !handoff.framePath.endsWith("/universe.html") ||
        !handoff.fullscreenRetained || !handoff.frameVisible || handoff.frameOpacity < 0.99 ||
        handoff.lobbyOpacity < 0.99 || handoff.framePointerEvents === "none") {
      throw new Error(`${name}: fullscreen/document handoff failed: ${JSON.stringify(handoff)}`);
    }
    if (loginCalls !== 1 || stateCalls !== 1 || eventCalls !== 1) {
      throw new Error(`${name}: mocked owner-login flow counts unexpected: login=${loginCalls}, states=${stateCalls}, events=${eventCalls}`);
    }
    if (consoleErrors.length) throw new Error(`${name}: browser console errors: ${consoleErrors.join(" | ")}`);
    console.log(`PASS ${name}: WebGL ${scene.canvasWidth}x${scene.canvasHeight}; 3D ship raycast -> mocked auth -> Topic State/Event Log -> map launch`);
  } catch (error) {
    console.error(`FAIL ${name}`, error);
    if (failedRequests.length) console.error("Failed requests:", failedRequests.join("\n"));
    if (consoleErrors.length) console.error("Console errors:", consoleErrors.join("\n"));
    throw error;
  } finally {
    await browser.close();
  }
}

await runViewport("desktop", 1440, 900);
await runViewport("mobile", 390, 844);
await runViewport("mobile-reduced-motion", 390, 844, { reducedMotion: "reduce" });
