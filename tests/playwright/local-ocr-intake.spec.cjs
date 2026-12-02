const { test, expect } = require("@playwright/test");

function makeTwoPagePdf() {
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 200] /Resources << /Font << /F1 7 0 R >> >> /Contents 4 0 R >>",
    "<< /Length 51 >>\nstream\nBT /F1 30 Tf 40 110 Td (ABDOMEN EXAMINATION) Tj ET\nendstream",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 200] /Resources << /Font << /F1 7 0 R >> >> /Contents 6 0 R >>",
    "<< /Length 49 >>\nstream\nBT /F1 30 Tf 40 110 Td (LIVER AND BILIARY) Tj ET\nendstream",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((object, index) => {
    offsets.push(Buffer.byteLength(pdf, "binary"));
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`;
  });
  const xref = Buffer.byteLength(pdf, "binary");
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const offset of offsets.slice(1)) pdf += `${String(offset).padStart(10, "0")} 00000 n \n`;
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
  return Buffer.from(pdf, "binary");
}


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
  const backendRequests = [];
  page.on("request", request => {
    if (/sach-troi-sync\\.h4grph4ms2\\.workers\\.dev|dropbox|notion/i.test(request.url())) backendRequests.push(request.url());
  });
  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  const dataUrl = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 1500;
    canvas.height = 520;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#000";
    ctx.font = "bold 76px Arial";
    ctx.fillText("TRIỆU CHỨNG TIÊU HÓA", 45, 125);
    ctx.fillText("ĐAU BỤNG - BUỒN NÔN", 45, 250);
    ctx.font = "48px Arial";
    ctx.fillText("GAN VÀ MẬT", 45, 345);
    ctx.font = "bold 58px Arial";
    ctx.fillText("SAAG 1.8 g/dL", 45, 410);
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
  await expect(result).toHaveValue(/ĐAU BỤNG - BUỒN NÔN/i);
  await expect(result).toHaveValue(/SAAG/i);
  await result.fill("SAAG 1.8 g/dL\nPMN 600/mm³\nWBC <250/mm³\nHA 120 mmHg\nNa 135 mmol/L\nNội dung đã được người học hiệu đính.");
  await expect(result).toHaveValue(/SAAG 1.8 g\/dL/);
  await expect(page.getByText("CẦN ĐỐI CHIẾU 5 DÒNG CÓ SỐ / ĐƠN VỊ / KÝ HIỆU")).toBeVisible();
  await expect(page.getByText("SAAG 1.8 g/dL")).toBeVisible();
  await expect(page.getByText("PMN 600/mm³")).toBeVisible();
  await expect(page.getByText("WBC <250/mm³")).toBeVisible();
  await expect(page.getByText("HA 120 mmHg")).toBeVisible();
  await expect(page.getByText("Na 135 mmol/L")).toBeVisible();
  await expect(page.getByRole("button", { name: "Tải TXT" })).toBeEnabled();
  expect(backendRequests).toEqual([]);
});

test("renders and OCRs every page of a two-page PDF locally", async ({ page }) => {
  test.setTimeout(240_000);
  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  await page.getByLabel("Tệp PDF hoặc ảnh").setInputFiles({
    name: "two-page-medical-fixture.pdf",
    mimeType: "application/pdf",
    buffer: makeTwoPagePdf(),
  });
  await page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" }).click();
  await expect(page.getByRole("status")).toContainText("Hoàn tất 2 trang", { timeout: 220_000 });
  await expect(page.getByRole("textbox", { name: "Văn bản OCR trang 1" })).toHaveValue(/ABDOMEN EXAMINATION/i);
  await expect(page.getByRole("textbox", { name: "Văn bản OCR trang 2" })).toHaveValue(/LIVER AND BILIARY/i);
  await expect(page.getByRole("button", { name: "Tải JSON" })).toBeEnabled();
});

test("rejects files over 25 MiB before OCR starts", async ({ page }) => {
  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  await page.getByLabel("Tệp PDF hoặc ảnh").setInputFiles({
    name: "oversized.png",
    mimeType: "image/png",
    buffer: Buffer.alloc(25 * 1024 * 1024 + 1, 0),
  });
  await expect(page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" })).toBeDisabled();
  await expect(page.getByRole("status")).toContainText("vượt quá 25 MiB");
});

test("shows a recoverable error for a corrupt PDF without locking the OCR button", async ({ page }) => {
  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  await page.getByLabel("Tệp PDF hoặc ảnh").setInputFiles({
    name: "corrupt.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 this is not a valid PDF document"),
  });
  const runButton = page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" });
  await expect(runButton).toBeEnabled();
  await runButton.click();
  await expect(page.getByRole("status")).toContainText("OCR chưa hoàn tất", { timeout: 30_000 });
  await expect(runButton).toBeEnabled();
});


test("hands edited local OCR text to the existing intake review without uploading the source file", async ({ page }) => {
  test.setTimeout(240_000);
  const jobId = "00000000-0000-4000-8000-000000000196";
  const sourceSha256 = "a".repeat(64);
  const resultSha256 = "b".repeat(64);
  const report = { sourceSha256, pages: [{ pageNumber: 1, text: "OCR text edited for review", ocrConfidence: 95 }] };
  let handoffPayload;
  await page.addInitScript(() => localStorage.setItem("sach_troi_session", "synthetic-owner-session"));
  await page.route("https://sach-troi-sync.h4grph4ms2.workers.dev/v1/intake/local-results", async route => {
    handoffPayload = route.request().postDataJSON();
    await route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({ job: {
        id: jobId, title: "Handoff fixture", status: "NEEDS_REVIEW",
        createdAt: new Date().toISOString(), sourceStorage: "DEVICE_ONLY",
        sha256: sourceSha256, pageCount: 1, resultSha256
      } })
    });
  });
  await page.route("https://sach-troi-sync.h4grph4ms2.workers.dev/v1/states", route =>
    route.fulfill({ status: 200, contentType: "application/json", body: "{}" }));
  await page.route("https://sach-troi-sync.h4grph4ms2.workers.dev/v1/intake/jobs/" + jobId, route =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ job: {
      id: jobId, title: "Handoff fixture", status: "NEEDS_REVIEW",
      createdAt: new Date().toISOString(), sourceStorage: "DEVICE_ONLY",
      sha256: sourceSha256, pageCount: 1, resultSha256
    } }) }));
  await page.route("https://sach-troi-sync.h4grph4ms2.workers.dev/v1/intake/jobs/" + jobId + "/report", route =>
    route.fulfill({ status: 200, contentType: "application/json", headers: { "x-result-sha256": resultSha256 }, body: JSON.stringify(report) }));

  await page.goto("/03_KNOWLEDGE_GRAPH/source-intake-local-ocr.html");
  const dataUrl = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 1200; canvas.height = 300;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#000"; ctx.font = "bold 72px Arial";
    ctx.fillText("LOCAL OCR HANDOFF TEST", 30, 150);
    return canvas.toDataURL("image/png");
  });
  await page.getByLabel("Tệp PDF hoặc ảnh").setInputFiles({
    name: "handoff-fixture.png", mimeType: "image/png",
    buffer: Buffer.from(dataUrl.split(",")[1], "base64")
  });
  await page.getByRole("button", { name: "Bắt đầu OCR trên thiết bị" }).click();
  await expect(page.locator("#status")).toContainText("Hoàn tất 1 trang", { timeout: 220_000 });
  await page.getByRole("textbox", { name: "Văn bản OCR trang 1" }).fill("OCR text edited for review");
  await page.getByRole("button", { name: "Chuyển kết quả vào Trạm tiếp nhận" }).click();
  await page.waitForURL(new RegExp("source-intake\\.html\\?job=" + jobId));
  expect(handoffPayload.title).toBe("handoff-fixture");
  expect(handoffPayload.sourceFileName).toBe("handoff-fixture.png");
  expect(handoffPayload.pages[0].text).toBe("OCR text edited for review");
  expect(handoffPayload).not.toHaveProperty("file");
  expect(handoffPayload).not.toHaveProperty("sourceBytes");
  await expect(page.locator("#reviewStatus")).toContainText("File gốc không được tải lên máy chủ");
  await expect(page.locator("#report")).toContainText("OCR text edited for review");
  await expect(page.getByRole("button", { name: "Duyệt bản trích xuất" })).toBeEnabled();
});
