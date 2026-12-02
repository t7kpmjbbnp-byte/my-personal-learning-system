const { defineConfig, devices } = require("@playwright/test");

module.exports = defineConfig({
  testDir: "./tests/playwright",
  testMatch: ["local-ocr-intake.spec.cjs", "wormhole-visual-lab.spec.cjs"],
  fullyParallel: false,
  retries: 1,
  workers: 1,
  reporter: "list",
  use: {
    ...devices["iPhone 13"],
    browserName: "webkit",
    baseURL: "http://127.0.0.1:4173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: "python3 -m http.server 4173 --bind 127.0.0.1",
    url: "http://127.0.0.1:4173/03_KNOWLEDGE_GRAPH/universe.html",
    reuseExistingServer: !process.env.CI,
    timeout: 15000,
  },
});
