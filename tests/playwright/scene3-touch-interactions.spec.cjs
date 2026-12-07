const { test, expect } = require("@playwright/test");

const TOPIC_ID = "cls.morphology.x-quang-bung-khong-chuan-bi";

async function openPlanetScene(page, lessonCount) {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript(({ topicId, count }) => {
    localStorage.setItem("sach_troi_session", "playwright-smoke-only");
    localStorage.setItem("sach_troi_universe_v1", JSON.stringify({
      version: 1,
      topics: {
        [topicId]: {
          level: 0,
          studied: false,
          forgets: 0,
          history: [],
          lessons: Array.from({ length: count }, (_, index) => ({
            id: `fixture-satellite-${index + 1}`,
            title: `Fixture Satellite ${index + 1}`,
            description: "Synthetic browser-test fixture; not learner data.",
            progress: { level: 0, completed: false, history: [] }
          }))
        }
      }
    }));
  }, { topicId: TOPIC_ID, count: lessonCount });

  await page.goto("/03_KNOWLEDGE_GRAPH/universe.html");
  await expect(page.locator("#universeView")).toBeVisible();
  await page.waitForFunction(() => window.THREE?.REVISION === "149");
  await expect(page.locator("#universeView")).toHaveClass(/universe-3d-ready/, { timeout: 8000 });

  const galaxy = page.locator("#galaxies [data-galaxy]").first();
  await galaxy.evaluate(element => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  await expect(page.locator("#universeView")).toHaveClass(/mother-3d-ready/, { timeout: 8000 });

  const motherPlanet = page.locator("#galaxies .mother-planet-node[data-topic]").first();
  await expect(motherPlanet).toBeAttached();
  expect(await motherPlanet.getAttribute("data-topic")).toBe(TOPIC_ID);
  await motherPlanet.evaluate(element => element.dispatchEvent(new MouseEvent("click", { bubbles: true })));

  await expect(page.locator("#planetVisual")).toHaveClass(/webgl-ready/, { timeout: 8000 });
  await expect(page.locator("#planet3d")).toHaveCount(1);
  await expect(page.locator("#satelliteDetail")).toBeHidden();
}

async function getFirstVisibleSatelliteTarget(page) {
  return page.evaluate(() => {
    const canvas = document.querySelector("#planet3d");
    const rect = canvas.getBoundingClientRect();
    const prototype = window.THREE.Vector3.prototype;
    const originalProject = prototype.project;
    window.__satelliteProjectionProbe = [];
    prototype.project = function(camera) {
      const result = originalProject.call(this, camera);
      window.__satelliteProjectionProbe.push({ x: this.x, y: this.y, z: this.z });
      return result;
    };

    // A deliberate off-canvas tap asks the production picker to project every
    // satellite without selecting one. Reduced motion keeps the camera stable.
    const outsideX = rect.left - 120;
    const outsideY = rect.top - 120;
    canvas.dispatchEvent(new PointerEvent("pointerdown", {
      bubbles: true, pointerId: 900, pointerType: "touch",
      clientX: outsideX, clientY: outsideY
    }));
    canvas.dispatchEvent(new PointerEvent("pointerup", {
      bubbles: true, pointerId: 900, pointerType: "touch",
      clientX: outsideX, clientY: outsideY
    }));

    const points = window.__satelliteProjectionProbe;
    prototype.project = originalProject;
    const visibleIndex = points.findIndex(point =>
      Number.isFinite(point.x) && Number.isFinite(point.y) &&
      point.z >= -1 && point.z <= 1 &&
      rect.left <= rect.left + (point.x + 1) * rect.width / 2 &&
      rect.left + (point.x + 1) * rect.width / 2 <= rect.right &&
      rect.top <= rect.top + (1 - point.y) * rect.height / 2 &&
      rect.top + (1 - point.y) * rect.height / 2 <= rect.bottom
    );
    if (visibleIndex < 0) throw new Error("No projected satellite is visible in the test viewport.");
    const point = points[visibleIndex];
    return {
      index: visibleIndex,
      x: rect.left + (point.x + 1) * rect.width / 2,
      y: rect.top + (1 - point.y) * rect.height / 2
    };
  });
}

async function dispatchTap(page, target) {
  await page.locator("#planet3d").evaluate((canvas, point) => {
    canvas.dispatchEvent(new PointerEvent("pointerdown", {
      bubbles: true, pointerId: 1001, pointerType: "touch",
      clientX: point.x, clientY: point.y
    }));
    canvas.dispatchEvent(new PointerEvent("pointerup", {
      bubbles: true, pointerId: 1001, pointerType: "touch",
      clientX: point.x, clientY: point.y
    }));
  }, target);
}

test.describe("Scene 3 satellite pointer interactions", () => {
  for (const lessonCount of [4, 6, 8, 10]) {
    test(`a tap selects the projected satellite in a ${lessonCount}-lesson synthetic system`, async ({ page }) => {
      await openPlanetScene(page, lessonCount);
      const target = await getFirstVisibleSatelliteTarget(page);
      await dispatchTap(page, target);

      await expect(page.locator("#satelliteDetail")).toBeVisible();
      await expect(page.locator("#satelliteDetail h3"))
        .toHaveText(`Fixture Satellite ${target.index + 1}`);
    });
  }

  test("a pinch does not select when the stationary pointer is released first", async ({ page }) => {
    await openPlanetScene(page, 8);
    const target = await getFirstVisibleSatelliteTarget(page);

    await page.locator("#planet3d").evaluate((canvas, point) => {
      const stationary = { x: point.x, y: point.y };
      const moving = { x: point.x + 110, y: point.y };
      const send = (type, pointerId, position) => canvas.dispatchEvent(new PointerEvent(type, {
        bubbles: true,
        pointerId,
        pointerType: "touch",
        clientX: position.x,
        clientY: position.y
      }));

      send("pointerdown", 2101, stationary);
      send("pointerdown", 2102, moving);
      send("pointermove", 2102, { x: moving.x + 35, y: moving.y });
      // Reverse the release order: the stationary finger leaves first.
      send("pointerup", 2101, stationary);
      send("pointerup", 2102, { x: moving.x + 35, y: moving.y });
    }, target);

    await expect(page.locator("#satelliteDetail")).toBeHidden();
  });

  test("a fully cancelled multi-pointer sequence resets for the next clean tap", async ({ page }) => {
    await openPlanetScene(page, 8);
    const target = await getFirstVisibleSatelliteTarget(page);

    await page.locator("#planet3d").evaluate((canvas, point) => {
      const send = (type, pointerId, x) => canvas.dispatchEvent(new PointerEvent(type, {
        bubbles: true,
        pointerId,
        pointerType: "touch",
        clientX: x,
        clientY: point.y
      }));

      send("pointerdown", 2201, point.x + 110);
      send("pointerdown", 2202, point.x);
      send("pointercancel", 2201, point.x + 110);
      send("pointercancel", 2202, point.x);
    }, target);

    await expect(page.locator("#satelliteDetail")).toBeHidden();
    await dispatchTap(page, target);
    await expect(page.locator("#satelliteDetail")).toBeVisible();
    await expect(page.locator("#satelliteDetail h3"))
      .toHaveText(`Fixture Satellite ${target.index + 1}`);
  });

  test("a two-pointer pinch ending over a satellite does not open that lesson", async ({ page }) => {
    await openPlanetScene(page, 8);
    const target = await getFirstVisibleSatelliteTarget(page);

    await page.locator("#planet3d").evaluate((canvas, point) => {
      const first = { x: point.x + 110, y: point.y };
      const second = { x: point.x, y: point.y };
      const send = (type, pointerId, position) => canvas.dispatchEvent(new PointerEvent(type, {
        bubbles: true,
        pointerId,
        pointerType: "touch",
        clientX: position.x,
        clientY: position.y
      }));

      send("pointerdown", 2001, first);
      send("pointerdown", 2002, second);
      send("pointermove", 2001, { x: first.x + 35, y: first.y });
      send("pointerup", 2001, { x: first.x + 35, y: first.y });
      // The remaining pointer is stationary and ends exactly over a satellite.
      send("pointerup", 2002, second);
    }, target);

    await expect(page.locator("#satelliteDetail")).toBeHidden();
  });
});

test("mobile task selection reveals ChatGPT and offers a same-tab fallback", async ({ page }) => {
  await page.route("https://chatgpt.com/**", route =>
    route.fulfill({ status: 200, contentType: "text/html", body: "<title>Local chat stub</title>" }));
  await openPlanetScene(page, 8);
  await dispatchTap(page, await getFirstVisibleSatelliteTarget(page));
  const detail = page.locator("#satelliteDetail");
  await expect(detail).toBeVisible();
  const start = detail.locator("#satelliteStartLearning");
  await expect(start).toBeHidden();
  await detail.locator("[data-task]").first().click();
  await expect(start).toBeInViewport({ ratio: 0.95 });
  expect(await start.evaluate(el => {
    const rect = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2));
  })).toBe(true);
  const prompt = new URL(await start.getAttribute("href")).searchParams.get("q");
  expect(prompt).toContain("BÀI HỌC:");
  await expect(start).toHaveAttribute("target", "_blank");
  await detail.locator("#satelliteLaunchActions summary").click();
  await expect(detail.locator("#satellitePromptCopy")).toHaveValue(prompt);
  const fallback = detail.locator("#satelliteOpenChatSameTab");
  await expect(fallback).toHaveAttribute("target", "_self");
  await fallback.click();
  await expect(page).toHaveURL("https://chatgpt.com/");
  await expect(page).toHaveTitle("Local chat stub");
});

test.describe("touch ChatGPT navigation", () => {
  test.use({ isMobile: true, hasTouch: true });

  test("the primary ChatGPT link keeps the prompt and navigates the current tab", async ({ page }) => {
    await page.route("https://chatgpt.com/**", route =>
      route.fulfill({ status: 200, contentType: "text/html", body: "<title>Local chat stub</title>" }));
    await openPlanetScene(page, 8);
    await dispatchTap(page, await getFirstVisibleSatelliteTarget(page));
    const detail = page.locator("#satelliteDetail");
    await detail.locator("[data-task]").first().tap();
    const start = detail.locator("#satelliteStartLearning");
    await expect(start).toHaveAttribute("target", "_self");
    const expectedUrl = await start.getAttribute("href");
    expect(new URL(expectedUrl).searchParams.get("q")).toContain("BÀI HỌC:");
    await start.tap();
    await expect(page).toHaveURL(expectedUrl);
    await expect(page).toHaveTitle("Local chat stub");
  });
});
