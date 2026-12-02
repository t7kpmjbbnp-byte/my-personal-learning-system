const { test, expect } = require("@playwright/test");

const path = "/03_KNOWLEDGE_GRAPH/prototypes/wormhole-visual-lab.html";

test("visual lab renders two isolated systems and selects each system", async ({ page }) => {
  const pageErrors = [];
  const externalRequests = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  page.on("request", request => {
    if (!request.url().startsWith("http://127.0.0.1:4173/")) externalRequests.push(request.url());
  });

  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(path);
  await expect(page).toHaveTitle(/Visual Lab/);
  const canvas = page.locator("#universe");
  await expect(canvas).toBeVisible();
  await expect(page.locator("#selectedTitle")).toHaveText("CLS Tiêu hóa");

  // System centers are laid out symmetrically around the canvas center.
  const rect = await canvas.boundingBox();
  await page.mouse.click(rect.x + rect.width / 2 - 245, rect.y + rect.height / 2 - 38);
  await expect(page.locator("#selectedTitle")).toHaveText("CLS Tiêu hóa");
  await page.mouse.click(rect.x + rect.width / 2 + 245, rect.y + rect.height / 2 + 50);
  await expect(page.locator("#selectedTitle")).toHaveText("Triệu chứng học tiêu hóa");

  expect(pageErrors).toEqual([]);
  expect(externalRequests).toEqual([]);
});

test("zoom controls, reset and drag interaction remain operable", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(path);
  const canvas = page.locator("#universe");
  const before = await canvas.evaluate(node => ({ width: node.width, height: node.height }));
  await page.getByRole("button", { name: "Phóng to" }).click();
  await page.getByRole("button", { name: "Thu nhỏ" }).click();
  await page.getByRole("button", { name: "Về trung tâm" }).click();
  await page.getByRole("button", { name: "Đặt lại góc nhìn" }).click();
  const after = await canvas.evaluate(node => ({ width: node.width, height: node.height }));
  expect(after.width).toBe(before.width);
  expect(after.height).toBe(before.height);
  const space = page.locator("#space");
  const box = await space.boundingBox();
  await page.mouse.move(box.x + 400, box.y + 300);
  await page.mouse.down();
  await page.mouse.move(box.x + 430, box.y + 320);
  await page.mouse.up();
  await expect(canvas).toBeVisible();
});

test("reduced motion stays off and the layout fits an iPhone-sized viewport", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(path);
  await expect(page.getByRole("button", { name: "Chuyển động: tắt" })).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator("#universe")).toBeVisible();
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
    canvas: document.querySelector("#universe").getBoundingClientRect()
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
  expect(dimensions.canvas.width).toBeGreaterThan(300);
});
