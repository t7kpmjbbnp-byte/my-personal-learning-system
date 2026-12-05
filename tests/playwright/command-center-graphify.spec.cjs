const { test, expect } = require("@playwright/test");

const graph = {
  built_at_commit: "0123456789abcdef0123456789abcdef01234567",
  nodes: [
    { id: "worker_index", label: "handleQuestionBank()", source_file: "sync-worker/src/index.js", source_location: "L10", file_type: "code", community: 1, community_name: "Worker API" },
    { id: "worker_test", label: "questionBankApiTest()", source_file: "sync-worker/test/question-bank-api.test.js", source_location: "L4", file_type: "code", community: 1, community_name: "Worker API" },
    { id: "auth", label: "authenticate()", source_file: "sync-worker/src/auth.js", source_location: "L31", file_type: "code", community: 2, community_name: "Authentication" },
    { id: "routes", label: "questionBankRoute()", source_file: "sync-worker/src/routes.js", source_location: "L12", file_type: "code", community: 2, community_name: "Authentication" }
  ],
  links: [
    { source: "worker_index", target: "auth", relation: "imports", confidence: "EXTRACTED", confidence_score: 1 },
    { source: "worker_index", target: "routes", relation: "references", confidence: "INFERRED", confidence_score: 0.72 },
    { source: "routes", target: "worker_index", relation: "calls", confidence: "EXTRACTED", confidence_score: 1 },
    { source: "worker_index", target: "worker_test", relation: "tested_by", confidence: "EXTRACTED", confidence_score: 1 }
  ]
};

test("command center shows code evidence for a selected system component", async ({ page }) => {
  const pageErrors = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.addInitScript(data => { window.SACH_TROI_GRAPHIFY_DATA = data; }, graph);
  await page.goto("/03_KNOWLEDGE_GRAPH/command-center.html");
  await expect(page).toHaveTitle(/SÁCH TRỜI.*Architecture Intelligence/);

  await page.locator("#search").fill("Question Bank");
  await page.locator('[data-node="qbank"]').click();

  const inspector = page.locator("#inspector");
  await expect(inspector).toContainText("Code intelligence");
  await expect(inspector).toContainText("2/2 code files indexed");

  await inspector.locator("details summary").click();
  await expect(inspector).toContainText("sync-worker/src/auth.js");
  await expect(inspector).toContainText("sync-worker/src/routes.js");
  await expect(inspector).toContainText("INFERRED");

  const authLink = inspector.locator("a").filter({ hasText: "sync-worker/src/auth.js" });
  await expect(authLink).toHaveAttribute(
    "href",
    "https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/blob/0123456789abcdef0123456789abcdef01234567/sync-worker/src/auth.js#L31"
  );
  expect(pageErrors).toEqual([]);
});

test("command center keeps code evidence usable on a narrow viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(data => { window.SACH_TROI_GRAPHIFY_DATA = data; }, graph);
  await page.goto("/03_KNOWLEDGE_GRAPH/command-center.html");
  await page.locator("#search").fill("Question Bank");
  await page.locator('[data-node="qbank"]').click();
  await expect(page.locator("#inspector")).toContainText("Code intelligence");
  await expect(page.locator("#inspector")).toContainText("2/2 code files indexed");
});
