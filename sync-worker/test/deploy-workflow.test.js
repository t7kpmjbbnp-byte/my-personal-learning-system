import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const workflow = await readFile(
  new URL("../../.github/workflows/deploy-sach-troi-worker.yml", import.meta.url),
  "utf8"
);

test("Worker deployment runs on the approved branch and supports confirmed manual runs", () => {
  assert.match(workflow, /^  push:\\n    branches:\\n      - feat\\/sach-troi-cloud-sync/m);
  assert.match(workflow, /workflow_dispatch:/);
  assert.match(workflow, /type: boolean/);
  assert.match(workflow, /github\\.event_name == 'push' \\|\\| inputs\\.confirm/);
  assert.doesNotMatch(workflow, /^  pull_request:/m);
});

test("Worker deployment uploads runtime secrets after deploy and checks health without learning-data writes", () => {
  assert.match(workflow, /secrets\\.CLOUDFLARE_API_TOKEN/);
  assert.match(workflow, /secrets\\.CLOUDFLARE_ACCOUNT_ID/);
  assert.match(workflow, /cloudflare\\/wrangler-action@v4/);
  assert.ok(workflow.indexOf("name: Deploy Worker with Wrangler") < workflow.indexOf("name: Upload Worker runtime secrets"));
  assert.match(workflow, /\/health/);
  assert.match(workflow, /\/auth\/login/);
  assert.match(workflow, /\/v1\/states/);
  assert.match(workflow, /No learning data was written/);
});
