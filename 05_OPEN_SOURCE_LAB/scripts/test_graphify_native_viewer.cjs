#!/usr/bin/env node
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require("playwright");

async function main() {
  const htmlPath = process.argv[2];
  if (!htmlPath || !fs.existsSync(htmlPath)) {
    throw new Error("Usage: test_graphify_native_viewer.cjs <generated-graph.html>");
  }

  let html = fs.readFileSync(htmlPath, "utf8");
  const externalVisScript = html.match(/<script src="https:\/\/unpkg\.com\/vis-network@9\.1\.6\/standalone\/umd\/vis-network\.min\.js"[\s\S]*?<\/script>/);
  assert.ok(externalVisScript, "Graphify viewer no longer contains the expected pinned vis-network script.");

  // Keep this test deterministic and offline: the color-picker behavior does
  // not depend on vis-network's canvas renderer, so replace only that library
  // with a minimal in-memory API-compatible test double.
  const visStub = `
class DataSet {
  constructor(items = []) { this.items = new Map(items.map(item => [item.id, { ...item }])); }
  update(items) {
    for (const item of items) {
      this.items.set(item.id, { ...(this.items.get(item.id) || {}), ...item });
    }
  }
  get(id) { return this.items.get(id) || null; }
  getIds() { return [...this.items.keys()]; }
}
class Network {
  constructor() { this.handlers = new Map(); }
  on(name, callback) {
    const callbacks = this.handlers.get(name) || [];
    callbacks.push(callback);
    this.handlers.set(name, callbacks);
  }
  once(name, callback) { callback(); }
  getConnectedNodes() { return []; }
  selectNodes() {}
  getPositions(ids) {
    return Object.fromEntries(ids.map((id, index) => [id, { x: index * 10, y: index * 10 }]));
  }
  setOptions() {}
  fit() {}
  focus() {}
  moveTo() {}
  destroy() {}
}
window.vis = { DataSet, Network };
const graphifyStorage = new Map();
Object.defineProperty(window, "localStorage", {
  configurable: true,
  value: {
    getItem: key => graphifyStorage.has(key) ? graphifyStorage.get(key) : null,
    setItem: (key, value) => graphifyStorage.set(key, String(value)),
    removeItem: key => graphifyStorage.delete(key)
  }
});
window.__graphifyStorage = graphifyStorage;
`;
  html = html.replace(externalVisScript[0], `<script>${visStub}</script>`);

  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage();
    const pageErrors = [];
    page.on("pageerror", error => pageErrors.push(error.message));
    await page.setContent(html, { waitUntil: "domcontentloaded" });
    await page.locator(".legend-color").first().waitFor();

    const picker = page.locator(".legend-color").first();
    const row = page.locator(".legend-item").first();
    const dot = row.locator(".legend-dot");
    const communityId = await row.getAttribute("data-community");
    const defaultColor = await picker.inputValue();
    const defaultDotColor = await dot.evaluate(element => element.style.background);

    assert.ok(await page.locator(".legend-item").count() > 0, "No community legend rows were rendered.");
    assert.equal(await page.locator(".legend-color").count(), await page.locator(".legend-item").count(),
      "Each community must expose its own color picker.");

    await picker.evaluate(element => {
      element.value = "#123456";
      element.dispatchEvent(new Event("input", { bubbles: true }));
    });
    assert.equal((await picker.inputValue()).toLowerCase(), "#123456");
    assert.equal(await dot.evaluate(element => element.style.background), "rgb(18, 52, 86)");

    const saved = await page.evaluate(() => [...window.__graphifyStorage.entries()]);
    const savedEntry = saved.find(([key]) => key.startsWith("graphify-community-colors:"));
    assert.ok(savedEntry, "Changing a community color did not write a local preference.");
    assert.equal(JSON.parse(savedEntry[1])[communityId], "#123456");

    await page.locator("#reset-community-colors").click();
    assert.equal((await picker.inputValue()).toLowerCase(), defaultColor.toLowerCase(),
      "Reset colors did not restore the original community color.");
    assert.equal(await dot.evaluate(element => element.style.background), defaultDotColor,
      "Reset colors did not restore the legend swatch.");
    assert.equal(await page.evaluate(() => window.__graphifyStorage.size), 0,
      "Reset colors did not remove saved color preferences.");
    assert.deepEqual(pageErrors, [], "Graphify viewer raised browser page errors.");

    console.log(`PASS: ${await page.locator(".legend-item").count()} community color pickers, change, local preference, and reset verified.`);
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
