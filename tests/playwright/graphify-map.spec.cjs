const { test, expect } = require("@playwright/test");

test.describe("Graphify repository map", () => {
  test("loads, lays out, filters and inspects Graphify code graph data", async ({ page }) => {
    const pageErrors = [];
    page.on("pageerror", error => pageErrors.push(error.message));

    await page.goto("/03_KNOWLEDGE_GRAPH/graphify-map.html");
    await expect(page).toHaveTitle(/Graphify Repository Map/);
    await expect(page.locator("#map")).toBeVisible();
    await expect(page.locator("#nodes")).toHaveText("18");
    await expect(page.locator("#edges")).toHaveText("17");

    await page.locator("#scope").selectOption("code");
    await expect(page.locator("#nodes")).toHaveText("0");
    await expect(page.locator("#edges")).toHaveText("0");

    const graph = {
      nodes: [
        { id: "src:alpha", name: "alpha()", file_path: "src/alpha.js", type: "function" },
        { id: "src:beta", name: "beta()", file_path: "src/beta.js", type: "function" },
        { id: "test:alpha", name: "alpha.test.js", file_path: "test/alpha.test.js", type: "file" }
      ],
      edges: [
        { source: { id: "src:alpha" }, target: { id: "src:beta" }, type: "calls" },
        { source: "src:alpha", target: "test:alpha", type: "tested_by" },
        { source: "missing", target: "src:beta", type: "invalid_endpoint" }
      ]
    };

    await page.locator("#file").setInputFiles({
      name: "graph.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(graph))
    });
    await expect(page.locator("#nodes")).toHaveText("3");
    await expect(page.locator("#edges")).toHaveText("2");
    await expect(page.locator("#mode")).toContainText("GRAPHIFY");

    await page.locator("#hot button").first().click();
    await expect(page.locator("#detail")).toContainText("GRAPHIFY EXTRACTED");
    await expect(page.locator("#detail")).toContainText("alpha()");

    await page.locator("#scope").selectOption("system");
    await expect(page.locator("#nodes")).toHaveText("18");
    await expect(page.locator("#edges")).toHaveText("17");

    await page.locator("#scope").selectOption("all");
    await expect(page.locator("#nodes")).toHaveText("21");
    await expect(page.locator("#edges")).toHaveText("19");

    await page.locator("#search").fill("beta");
    await page.waitForTimeout(650);
    const canvasData = await page.locator("#map").evaluate(canvas => canvas.toDataURL("image/png"));
    expect(canvasData.length).toBeGreaterThan(1000);
    expect(pageErrors).toEqual([]);
  });

  test("rejects duplicate node IDs without corrupting the current graph", async ({ page }) => {
    await page.goto("/03_KNOWLEDGE_GRAPH/graphify-map.html");
    await page.locator("#scope").selectOption("code");
    page.once("dialog", dialog => dialog.accept());
    await page.locator("#file").setInputFiles({
      name: "duplicate-ids.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify({
        nodes: [{ id: "dup", name: "one" }, { id: "dup", name: "two" }],
        edges: []
      }))
    });
    await expect(page.locator("#nodes")).toHaveText("0");
  });

  test("keeps the explorer usable at an iPhone-sized viewport", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/03_KNOWLEDGE_GRAPH/graphify-map.html");
    await expect(page.locator("#map")).toBeVisible();
    await expect(page.locator("#search")).toBeVisible();
    await expect(page.locator("#scope")).toBeVisible();
    await expect(page.locator("#nodes")).toHaveText("18");
  });
});
