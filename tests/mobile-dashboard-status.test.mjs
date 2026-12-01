import test from "node:test";
import assert from "node:assert/strict";
import { describeWorkerFailure } from "../03_KNOWLEDGE_GRAPH/mobile-dashboard-status.js";

test("classifies browser fetch/CORS failures as unverified, not Worker outage", () => {
  const result = describeWorkerFailure(new TypeError("Failed to fetch"));
  assert.equal(result.value, "Chưa xác minh");
  assert.equal(result.label, "Không xác minh được");
  assert.equal(result.kind, "warn");
  assert.match(result.detail, /CORS/);
  assert.match(result.detail, /chưa kết luận Worker ngừng hoạt động/i);
});

test("classifies request timeout as unverified", () => {
  const error = new Error("The operation was aborted");
  error.name = "AbortError";
  const result = describeWorkerFailure(error);
  assert.equal(result.value, "Hết thời gian");
  assert.equal(result.kind, "warn");
});

test("explains HTTP 403 as a responding endpoint that rejected the request", () => {
  const result = describeWorkerFailure(new Error("HTTP 403"));
  assert.equal(result.value, "HTTP 403");
  assert.equal(result.label, "Endpoint trả lỗi");
  assert.match(result.detail, /CORS\/APP_ORIGIN/);
  assert.match(result.detail, /đã phản hồi/);
});

test("reports other HTTP errors without calling them network failures", () => {
  const result = describeWorkerFailure(new Error("HTTP 503"));
  assert.equal(result.value, "HTTP 503");
  assert.equal(result.kind, "bad");
  assert.match(result.detail, /HTTP 503/);
});

test("keeps unknown errors explicitly unverified", () => {
  const result = describeWorkerFailure(new Error("Unexpected browser error"));
  assert.equal(result.value, "Chưa xác minh");
  assert.equal(result.kind, "warn");
  assert.match(result.detail, /chưa đủ căn cứ/i);
});
