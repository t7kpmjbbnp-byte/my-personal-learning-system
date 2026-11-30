import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const workflow = await readFile(
  new URL("../../.github/workflows/deploy-sach-troi-worker.yml", import.meta.url),
  "utf8"
);

test("Worker deployment is manual-only and requires explicit confirmation", () => {
  assert.ok(workflow.includes("workflow_dispatch:"));
  assert.ok(workflow.includes("type: boolean"));
  assert.ok(workflow.includes("default: false"));
  assert.ok(workflow.includes("if: ${{ inputs.confirm }}"));
  assert.ok(workflow.includes("ref: main"));
  assert.ok(!/^  push:/m.test(workflow));
  assert.ok(!/^  pull_request:/m.test(workflow));
});

test("Worker deployment uploads runtime secrets after deploy and checks health without learning-data writes", () => {
  assert.ok(workflow.includes("secrets.CLOUDFLARE_API_TOKEN"));
  assert.ok(workflow.includes("secrets.CLOUDFLARE_ACCOUNT_ID"));
  assert.ok(workflow.includes("cloudflare/wrangler-action@v4"));
  assert.ok(workflow.indexOf("name: Deploy Worker with Wrangler") < workflow.indexOf("name: Upload Worker runtime secrets"));
  assert.ok(workflow.includes("/health"));
  assert.ok(workflow.includes("/auth/login"));
  assert.ok(workflow.includes("/v1/states"));
  assert.ok(workflow.includes("/v1/question-bank"));
  assert.ok(workflow.includes("Authenticated question-bank read passed"));
  assert.ok(workflow.includes(".answerKeysIncluded == false"));
  assert.ok(workflow.includes("${#SESSION_SIGNING_SECRET} -lt 29"));
  assert.ok(workflow.includes("must contain at least 29 characters"));
  assert.ok(!workflow.includes("${#SESSION_SIGNING_SECRET} -lt 32"));
  assert.ok(workflow.includes("No learning data was written"));
});
