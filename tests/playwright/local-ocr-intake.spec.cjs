const { test, expect } = require("@playwright/test");

test("local OCR intake renders on a phone viewport without horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const workerRequests = [];
  page.on("request", request => {
    if (request.url().includes("sach-troi-sync.h4grph4ms2.workers.dev")) {
      workerRequests.push(request.url());
    }
  });
  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  await expect(page).toHaveTitle(/OCR cục bộ/i);
  await expect(page.getByRole("heading", { name: "OCR cục bộ trên thiết bị" })).toBeVisible();
  await expect(page.getByLabel("Tệp PDF hoặc ảnh")).toBeVisible();
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
  }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
  expect(workerRequests).toEqual([]);
});

test("local OCR accepts supported image types and rejects HEIC", async ({ page }) => {
  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  const fileInput = page.getByLabel("Tệp PDF hoặc ảnh");
  await fileInput.setInputFiles({
    name: "sample.jpg",
    mimeType: "image/jpeg",
    buffer: Buffer.from([0xff, 0xd8, 0xff, 0xd9]),
  });
  await expect(page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" })).toBeEnabled();
  await expect(page.getByRole("status")).toContainText("sẵn sàng OCR");

  await fileInput.setInputFiles({
    name: "sample.heic",
    mimeType: "image/heic",
    buffer: Buffer.from([0, 0, 0, 0]),
  });
  await expect(page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" })).toBeDisabled();
  await expect(page.getByRole("status")).toContainText("Định dạng không hỗ trợ");
});
