const { test, expect } = require("@playwright/test");

test("local OCR intake renders on a phone viewport without horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const workerRequests = [];
  page.on("request", request => {
    if (request.url().includes("sach-troi-sync.h4grph4ms2.workers.dev")) workerRequests.push(request.url());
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
    name: "sample.jpg", mimeType: "image/jpeg",
    buffer: Buffer.from([0xff, 0xd8, 0xff, 0xd9]),
  });
  await expect(page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" })).toBeEnabled();
  await expect(page.getByRole("status")).toContainText("sẵn sàng OCR");
  await fileInput.setInputFiles({
    name: "sample.heic", mimeType: "image/heic",
    buffer: Buffer.from([0, 0, 0, 0]),
  });
  await expect(page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" })).toBeDisabled();
  await expect(page.getByRole("status")).toContainText("Định dạng không hỗ trợ");
});

test("runs browser OCR on a generated Vietnamese-language page and exposes editable text", async ({ page }) => {
  test.setTimeout(240_000);
  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  const dataUrl = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 1500;
    canvas.height = 420;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#000";
    ctx.font = "bold 76px Arial";
    ctx.fillText("TRIỆU CHỨNG TIÊU HÓA", 45, 125);
    ctx.fillText("ĐAU BỤNG - BUỒN NÔN", 45, 250);
    ctx.font = "48px Arial";
    ctx.fillText("GAN VÀ MẬT", 45, 345);
    return canvas.toDataURL("image/png");
  });
  await page.getByLabel("Tệp PDF hoặc ảnh").setInputFiles({
    name: "ocr-vietnamese-fixture.png", mimeType: "image/png",
    buffer: Buffer.from(dataUrl.split(",")[1], "base64"),
  });
  await page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" }).click();
  await expect(page.getByRole("status")).toContainText("Hoàn tất 1 trang", { timeout: 220_000 });
  const result = page.getByRole("textbox", { name: "Văn bản OCR trang 1" });
  await expect(result).toBeVisible();
  await expect(result).toHaveValue(/TRIỆU CHỨNG TIÊU HÓA/i);
  await result.fill("Nội dung đã được người học hiệu đính.");
  await expect(result).toHaveValue("Nội dung đã được người học hiệu đính.");
  await expect(page.getByRole("button", { name: "Tải TXT" })).toBeEnabled();
});
