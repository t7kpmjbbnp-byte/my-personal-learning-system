#!/usr/bin/env node
"use strict";

// Browser-level regression test for the native Graphify HTML viewer.
// Uses a local HTTP origin so localStorage behavior matches normal browser use.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { chromium } = require("playwright");

async function main() {
  const htmlPath = path.resolve(process.argv[2] || "");
  if (!htmlPath || !fs.existsSync(htmlPath)) {
    throw new Error("Pass the generated graph.html path as the first argument.");
  }

  const server = http.createServer((req, res) => {
    if (req.url !== "/graph.html") {
      res.writeHead(404).end("Not found");
      return;
    }
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    fs.createReadStream(htmlPath).pipe(res);
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });

  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const pageErrors = [];
  page.on("pageerror", error => pageErrors.push(error.message));

  try {
    const address = server.address();
    await page.goto(`http://127.0.0.1:${address.port}/graph.html`, { waitUntil: "domcontentloaded" });
    await page.waitForSelector(".legend-item .legend-color", { timeout: 45000 });

    const picker = page.locator(".legend-item .legend-color").first();
    const row = picker.locator("xpath=..");
    const communityId = await row.getAttribute("data-community");
    assert.ok(communityId, "community legend row must expose its stable ID");

    const nodeId = await page.evaluate(cid => {
      if (typeof nodesDS === "undefined") throw new Error("Graphify node dataset is not accessible");
      const node = nodesDS.get().find(item => String(item.community) === cid);
      return node && node.id;
    }, communityId);
    assert.ok(nodeId, "selected community must contain at least one graph node");

    const defaultColor = await page.evaluate(id => nodesDS.get(id)?.color?.background, nodeId);
    assert.ok(defaultColor, "graph node must have a default background color");

    const changedColor = "#ff00ff";
    await picker.evaluate((element, color) => {
      element.value = color;
      element.dispatchEvent(new Event("input", { bubbles: true }));
    }, changedColor);

    await page.waitForFunction(({ cid, id, color }) => {
      const legendRow = document.querySelector('.legend-item[data-community="' + cid + '"]');
      const node = nodesDS.get(id);
      return legendRow
        && legendRow.querySelector(".legend-dot").style.background === "rgb(255, 0, 255)"
        && node && node.color && node.color.background === color;
    }, { cid: communityId, id: nodeId, color: changedColor });

    const storageKey = await page.evaluate(
      () => "graphify-community-colors:" + location.pathname
    );
    const savedColor = await page.evaluate(
      ({ key, cid }) => JSON.parse(localStorage.getItem(key) || "{}")[cid],
      { key: storageKey, cid: communityId }
    );
    assert.equal(savedColor, changedColor, "color choice must be persisted");

    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForSelector(".legend-item .legend-color");
    const persistedPicker = page.locator(
      '.legend-item[data-community="' + communityId + '"] .legend-color'
    );
    assert.equal(await persistedPicker.inputValue(), changedColor, "picker must restore saved color after reload");
    assert.equal(
      await page.evaluate(id => nodesDS.get(id)?.color?.background, nodeId),
      changedColor,
      "graph nodes must restore saved color after reload"
    );

    const communityCheckbox = page.locator(
      '.legend-item[data-community="' + communityId + '"] .legend-cb'
    );
    await communityCheckbox.uncheck();
    await page.waitForFunction(id => nodesDS.get(id)?.hidden === true, nodeId);
    await communityCheckbox.check();
    await page.waitForFunction(id => nodesDS.get(id)?.hidden !== true, nodeId);

    await page.locator("#reset-community-colors").click();
    const resetState = await page.evaluate(
      ({ cid, id, key }) => {
        const legendRow = document.querySelector('.legend-item[data-community="' + cid + '"]');
        return {
          picker: legendRow?.querySelector(".legend-color")?.value,
          nodeColor: nodesDS.get(id)?.color?.background,
          expectedDefault: COMMUNITY_DEFAULT_COLORS.get(Number(cid)),
          savedColors: localStorage.getItem(key),
        };
      },
      { cid: communityId, id: nodeId, key: storageKey }
    );
    console.log("Graphify reset diagnostic:", JSON.stringify(resetState));
    assert.equal(resetState.picker, String(defaultColor).toLowerCase(), "reset must restore picker default");
    assert.equal(resetState.nodeColor, defaultColor, "reset must restore graph node default");
    assert.equal(resetState.savedColors, null, "reset must clear persisted community colors");
    assert.deepEqual(pageErrors, [], "native Graphify viewer must not raise browser errors");

    console.log("Graphify native viewer browser test: PASS");
    console.log("Verified: community list, node recolor, localStorage persistence, reload restore, group visibility, reset.");
  } finally {
    await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
