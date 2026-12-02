import test from "node:test";
import assert from "node:assert/strict";
import worker, { createSessionToken } from "../src/index.js";
import { SourceIntakeCoordinator } from "../src/source-intake.js";

const ORIGIN = "https://t7kpmjbbnp-byte.github.io";
const SECRET = "test-session-signing-secret-with-at-least-32-characters";

class MemoryStorage {
  constructor() { this.values = new Map(); }
  async get(key) { return this.values.get(key); }
  async put(key, value) { this.values.set(key, structuredClone(value)); }
  async delete(key) { return this.values.delete(key); }
  async list({ prefix = "" } = {}) {
    return new Map([...this.values.entries()].filter(([key]) => key.startsWith(prefix)));
  }
}
class FakeBucket {
  constructor() { this.objects = new Map(); }
  async put(key, value, options = {}) {
    const bytes = typeof value === "string" ? new TextEncoder().encode(value) : new Uint8Array(value);
    this.objects.set(key, { bytes, options });
  }
  async get(key) {
    const item = this.objects.get(key);
    return item ? { body: new Response(item.bytes).body, httpMetadata: item.options.httpMetadata } : null;
  }
}
function makeCoordinator() {
  const bucket = new FakeBucket();
  const storage = new MemoryStorage();
  return { coordinator: new SourceIntakeCoordinator({ storage }, { SOURCE_INTAKE_BUCKET: bucket }), bucket, storage };
}
async function digest(bytes) {
  const value = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(value)].map(n => n.toString(16).padStart(2, "0")).join("");
}
function request(method, path, body, headers = {}) {
  return new Request("https://worker.test" + path, {
    method,
    headers: { "x-sach-troi-owner-session-verified": "1", ...(body instanceof Uint8Array ? {} : { "content-type": "application/json" }), ...headers },
    body: body instanceof Uint8Array ? body : body === undefined ? undefined : JSON.stringify(body)
  });
}
async function body(response) { return response.json(); }

test("private intake validates, uploads immutably, leases to laptop, and requires hash-bound review", async () => {
  const { coordinator, bucket } = makeCoordinator();
  const original = new TextEncoder().encode("%PDF-1.4 synthetic");
  const sourceHash = await digest(original);
  const metadata = {
    title: "Synthetic source",
    contentType: "application/pdf",
    sizeBytes: original.byteLength,
    pageCount: 1,
    sha256: sourceHash,
    idempotencyKey: "synthetic-upload-key-001"
  };

  const created = await coordinator.fetch(request("POST", "/v1/intake/uploads", metadata));
  assert.equal(created.status, 201);
  const createdBody = await body(created);
  const jobId = createdBody.job.id;
  assert.equal(createdBody.job.status, "LOCAL_DRAFT");
  assert.equal(createdBody.job.sha256, sourceHash);

  const duplicate = await coordinator.fetch(request("POST", "/v1/intake/uploads", metadata));
  assert.equal(duplicate.status, 200);
  assert.equal((await body(duplicate)).duplicate, true);

  const badBytes = new TextEncoder().encode("%PDF-1.4 tampered!");
  const mismatch = await coordinator.fetch(request("PUT", createdBody.uploadPath, badBytes, { "content-type": "application/pdf" }));
  assert.equal(mismatch.status, 422);
  assert.equal((await body(mismatch)).error, "sha256_mismatch");
  assert.equal(bucket.objects.size, 0);

  const uploaded = await coordinator.fetch(request("PUT", createdBody.uploadPath, original, { "content-type": "application/pdf" }));
  assert.equal(uploaded.status, 200);
  assert.equal((await body(uploaded)).job.status, "QUEUED_FOR_LAPTOP");
  assert.equal(bucket.objects.size, 1);

  const claimed = await coordinator.fetch(request("GET", "/v1/intake/jobs"));
  const lease = await body(claimed);
  assert.equal(lease.job.status, "PROCESSING");
  assert.ok(lease.leaseId);

  const noLease = await coordinator.fetch(request("GET", "/v1/intake/jobs/" + jobId + "/source"));
  assert.equal(noLease.status, 409);

  const downloaded = await coordinator.fetch(request("GET", "/v1/intake/jobs/" + jobId + "/source?leaseId=" + lease.leaseId));
  assert.equal(downloaded.status, 200);
  assert.equal(downloaded.headers.get("x-source-sha256"), sourceHash);
  assert.deepEqual(new Uint8Array(await downloaded.arrayBuffer()), original);

  const heartbeat = await coordinator.fetch(request("POST", "/v1/intake/jobs/" + jobId + "/heartbeat", { leaseId: lease.leaseId }));
  assert.equal(heartbeat.status, 200);

  const report = { sourceSha256: sourceHash, pages: [{ pageNumber: 1, text: "Synthetic OCR text" }] };
  const submitted = await coordinator.fetch(request("POST", "/v1/intake/jobs/" + jobId + "/result", { leaseId: lease.leaseId, report }));
  assert.equal(submitted.status, 200);
  const resultSha = (await body(submitted)).resultSha256;
  assert.equal(bucket.objects.size, 2);

  const reviewReport = await coordinator.fetch(request("GET", "/v1/intake/jobs/" + jobId + "/report"));
  assert.equal(reviewReport.status, 200);
  assert.deepEqual(await body(reviewReport), report);

  const wrongHash = await coordinator.fetch(request("POST", "/v1/intake/jobs/" + jobId + "/review", {
    decision: "APPROVED", sourceSha256: sourceHash, resultSha256: "0".repeat(64)
  }));
  assert.equal(wrongHash.status, 409);

  const reviewed = await coordinator.fetch(request("POST", "/v1/intake/jobs/" + jobId + "/review", {
    decision: "APPROVED", sourceSha256: sourceHash, resultSha256: resultSha, note: "Synthetic review only"
  }));
  assert.equal(reviewed.status, 200);
  const reviewedBody = await body(reviewed);
  assert.equal(reviewedBody.job.status, "APPROVED");
  assert.match(reviewedBody.warning, /not clinical validation/);

  const repeated = await coordinator.fetch(request("POST", "/v1/intake/jobs/" + jobId + "/review", {
    decision: "APPROVED", sourceSha256: sourceHash, resultSha256: resultSha
  }));
  assert.equal((await body(repeated)).duplicate, true);
});

test("private intake enforces an 8 GB reserved-storage ceiling before creating another job", async () => {
  const { coordinator, storage } = makeCoordinator();
  await storage.put("job:existing", {
    id: "existing", sizeBytes: 8_000_000_000 - (2 * 1024 * 1024),
    createdAt: new Date().toISOString(), status: "QUEUED_FOR_LAPTOP"
  });
  const bytes = new TextEncoder().encode("%PDF-1.4 synthetic");
  const response = await coordinator.fetch(request("POST", "/v1/intake/uploads", {
    title: "Over quota", contentType: "application/pdf", sizeBytes: bytes.length,
    pageCount: 1, sha256: await digest(bytes), idempotencyKey: "synthetic-quota-key-001"
  }));
  assert.equal(response.status, 507);
  assert.equal((await body(response)).error, "source_intake_storage_quota_reached");
  assert.equal((await storage.list({ prefix: "job:" })).size, 1);
});

test("private intake rejects unsupported files and idempotency-key reuse with different content", async () => {
  const { coordinator } = makeCoordinator();
  const bytes = new TextEncoder().encode("synthetic");
  const sha = await digest(bytes);
  const invalidType = await coordinator.fetch(request("POST", "/v1/intake/uploads", {
    title: "Bad type", contentType: "text/html", sizeBytes: bytes.length, pageCount: 1,
    sha256: sha, idempotencyKey: "synthetic-upload-key-002"
  }));
  assert.equal(invalidType.status, 415);

  const signatureBytes = new TextEncoder().encode("not actually a PDF");
  const signatureHash = await digest(signatureBytes);
  const signatureMetadata = {
    title: "Spoofed PDF", contentType: "application/pdf", sizeBytes: signatureBytes.length,
    pageCount: 1, sha256: signatureHash, idempotencyKey: "synthetic-upload-key-004"
  };
  const signatureCreated = await coordinator.fetch(request("POST", "/v1/intake/uploads", signatureMetadata));
  const signatureJob = await body(signatureCreated);
  const signatureRejected = await coordinator.fetch(request("PUT", signatureJob.uploadPath, signatureBytes, { "content-type": "application/pdf" }));
  assert.equal(signatureRejected.status, 415);
  assert.equal((await body(signatureRejected)).error, "file_signature_mismatch");

  const metadata = {
    title: "Synthetic", contentType: "image/png", sizeBytes: bytes.length, pageCount: 1,
    sha256: sha, idempotencyKey: "synthetic-upload-key-003"
  };
  assert.equal((await coordinator.fetch(request("POST", "/v1/intake/uploads", metadata))).status, 201);
  const conflict = await coordinator.fetch(request("POST", "/v1/intake/uploads", { ...metadata, sizeBytes: bytes.length + 1 }));
  assert.equal(conflict.status, 409);
});

test("Worker requires the existing owner session before forwarding intake requests", async () => {
  const { coordinator } = makeCoordinator();
  const env = {
    APP_ORIGIN: ORIGIN,
    NOTION_TOKEN: "synthetic-notion-token",
    SESSION_SIGNING_SECRET: SECRET,
    TOPIC_STATE_SOURCE_ID: "state-source",
    EVENT_LOG_SOURCE_ID: "event-source",
    SYNC_WRITE_COORDINATOR: { idFromName: () => "global", get: () => ({ fetch: async () => new Response("{}", { status: 200 }) }) },
    SOURCE_INTAKE_BUCKET: {},
    SOURCE_INTAKE_COORDINATOR: { idFromName: () => "private-source-intake", get: () => coordinator }
  };
  const denied = await worker.fetch(new Request("https://worker.test/v1/intake/jobs", {
    headers: { origin: ORIGIN }
  }), env);
  assert.equal(denied.status, 401);

  const token = await createSessionToken(SECRET);
  const allowed = await worker.fetch(new Request("https://worker.test/v1/intake/jobs", {
    headers: { origin: ORIGIN, authorization: "Bearer " + token }
  }), env);
  assert.equal(allowed.status, 200);
  assert.deepEqual(await allowed.json(), { job: null });
});


test("scoped laptop pairing token can only claim, download, heartbeat and submit OCR", async () => {
  const { coordinator } = makeCoordinator();
  const ownerHeaders = { "x-sach-troi-owner-session-verified": "1" };
  const paired = await coordinator.fetch(request("POST", "/v1/intake/agent/pair", undefined, ownerHeaders));
  assert.equal(paired.status, 201);
  const pairing = await body(paired);
  assert.match(pairing.token, /^[a-f0-9]{64}$/);
  assert.equal(pairing.scope.includes("submit_ocr_result"), true);

  const agentHeaders = { "x-sach-troi-owner-session-verified": "", authorization: "Bearer " + pairing.token };
  const claim = await coordinator.fetch(request("GET", "/v1/intake/jobs", undefined, agentHeaders));
  assert.equal(claim.status, 200);
  assert.deepEqual(await body(claim), { job: null });

  const forbiddenReport = await coordinator.fetch(request(
    "GET", "/v1/intake/jobs/00000000-0000-4000-8000-000000000000/report", undefined, agentHeaders
  ));
  assert.equal(forbiddenReport.status, 403);
  assert.equal((await body(forbiddenReport)).error, "agent_scope_forbidden");

  const forbiddenReview = await coordinator.fetch(request(
    "POST", "/v1/intake/jobs/00000000-0000-4000-8000-000000000000/review",
    { decision: "APPROVED" }, agentHeaders
  ));
  assert.equal(forbiddenReview.status, 403);

  const forbiddenPair = await coordinator.fetch(request("POST", "/v1/intake/agent/pair", undefined, agentHeaders));
  assert.equal(forbiddenPair.status, 403);

  const revoked = await coordinator.fetch(request("POST", "/v1/intake/agent/revoke", undefined, ownerHeaders));
  assert.equal((await body(revoked)).revoked, true);
  const deniedAfterRevoke = await coordinator.fetch(request("GET", "/v1/intake/jobs", undefined, agentHeaders));
  assert.equal(deniedAfterRevoke.status, 401);
});

test("Worker strips spoofed internal owner marker and accepts only a scoped agent token", async () => {
  const { coordinator } = makeCoordinator();
  const env = {
    APP_ORIGIN: ORIGIN,
    SESSION_SIGNING_SECRET: SECRET,
    SYNC_WRITE_COORDINATOR: { idFromName: () => "global", get: () => ({ fetch: async () => new Response("{}", { status: 200 }) }) },
    SOURCE_INTAKE_BUCKET: {},
    SOURCE_INTAKE_COORDINATOR: { idFromName: () => "private-source-intake", get: () => coordinator }
  };
  const ownerHeaders = { "x-sach-troi-owner-session-verified": "1" };
  const paired = await coordinator.fetch(request("POST", "/v1/intake/agent/pair", undefined, ownerHeaders));
  const { token } = await body(paired);

  const spoofed = await worker.fetch(new Request("https://worker.test/v1/intake/jobs", {
    headers: { origin: ORIGIN, "x-sach-troi-owner-session-verified": "1" }
  }), env);
  assert.equal(spoofed.status, 401);

  const agent = await worker.fetch(new Request("https://worker.test/v1/intake/jobs", {
    headers: { origin: ORIGIN, authorization: "Bearer " + token }
  }), env);
  assert.equal(agent.status, 200);
  assert.deepEqual(await agent.json(), { job: null });
});


test("private source upload CORS preflight permits PUT from the app origin", async () => {
  const response = await worker.fetch(new Request("https://worker.test/v1/intake/uploads/00000000-0000-4000-8000-000000000000/content", {
    method: "OPTIONS",
    headers: {
      origin: ORIGIN,
      "access-control-request-method": "PUT",
      "access-control-request-headers": "authorization,content-type"
    }
  }), { APP_ORIGIN: ORIGIN });
  assert.equal(response.status, 204);
  assert.match(response.headers.get("access-control-allow-methods") || "", /\bPUT\b/);
  assert.match(response.headers.get("access-control-expose-headers") || "", /x-result-sha256/i);
  assert.equal(response.headers.get("access-control-allow-origin"), ORIGIN);
});


test("local browser OCR creates a reviewable intake job without an R2 bucket or source upload", async () => {
  const storage = new MemoryStorage();
  const coordinator = new SourceIntakeCoordinator({ storage }, {});
  const source = new TextEncoder().encode("%PDF-1.4 local-only synthetic");
  const sourceSha256 = await digest(source);
  const longText = "a".repeat(16001) + "🙂";
  const pages = [
    { pageNumber: 1, text: longText, ocrConfidence: 92.5 },
    { pageNumber: 2, text: "Trang 2: Không tải file gốc lên máy chủ", ocrConfidence: 88 }
  ];
  const payload = {
    title: "Local OCR synthetic",
    sourceFileName: "sample.pdf",
    sourceSizeBytes: source.byteLength,
    sourceSha256,
    pages,
    idempotencyKey: "local-ocr-synthetic-key-001"
  };

  const created = await coordinator.fetch(request("POST", "/v1/intake/local-results", payload));
  assert.equal(created.status, 201);
  const createdBody = await body(created);
  const job = createdBody.job;
  assert.equal(job.status, "NEEDS_REVIEW");
  assert.equal(job.sourceStorage, "DEVICE_ONLY");
  assert.equal(job.reportStorage, "DURABLE_OBJECT");
  assert.equal(job.pageCount, 2);
  assert.equal(job.sourceFileName, "sample.pdf");
  assert.equal(job.sha256, sourceSha256);

  const reportResponse = await coordinator.fetch(request("GET", "/v1/intake/jobs/" + job.id + "/report"));
  assert.equal(reportResponse.status, 200);
  assert.deepEqual(await body(reportResponse), { sourceSha256, pages });
  assert.match(reportResponse.headers.get("x-result-sha256") || "", /^[a-f0-9]{64}$/);

  const reviewed = await coordinator.fetch(request("POST", "/v1/intake/jobs/" + job.id + "/review", {
    decision: "APPROVED", sourceSha256, resultSha256: job.resultSha256,
    note: "Synthetic local OCR review"
  }));
  assert.equal(reviewed.status, 200);
  assert.equal((await body(reviewed)).job.status, "APPROVED");

  const duplicate = await coordinator.fetch(request("POST", "/v1/intake/local-results", payload));
  assert.equal(duplicate.status, 200);
  assert.equal((await body(duplicate)).duplicate, true);
  assert.equal((await storage.list({ prefix: "job:" })).size, 1);
});

test("local OCR intake is owner-only and Worker forwarding does not require an R2 binding", async () => {
  const storage = new MemoryStorage();
  const coordinator = new SourceIntakeCoordinator({ storage }, {});
  const env = {
    APP_ORIGIN: ORIGIN,
    SESSION_SIGNING_SECRET: SECRET,
    SYNC_WRITE_COORDINATOR: { idFromName: () => "global", get: () => ({ fetch: async () => new Response("{}", { status: 200 }) }) },
    SOURCE_INTAKE_COORDINATOR: { idFromName: () => "private-source-intake", get: () => coordinator }
  };
  const denied = await coordinator.fetch(request("POST", "/v1/intake/local-results", {
    title: "Denied", sourceFileName: "x.pdf", sourceSizeBytes: 1,
    sourceSha256: "a".repeat(64), pages: [{ pageNumber: 1, text: "x" }],
    idempotencyKey: "local-ocr-denied-key-001"
  }, { "x-sach-troi-owner-session-verified": "" }));
  assert.equal(denied.status, 401);

  const token = await createSessionToken(SECRET);
  const source = new TextEncoder().encode("%PDF-1.4");
  const response = await worker.fetch(new Request("https://worker.test/v1/intake/local-results", {
    method: "POST",
    headers: { origin: ORIGIN, authorization: "Bearer " + token, "content-type": "application/json" },
    body: JSON.stringify({
      title: "Worker local OCR", sourceFileName: "worker.pdf",
      sourceSizeBytes: source.byteLength, sourceSha256: await digest(source),
      pages: [{ pageNumber: 1, text: "Synthetic" }],
      idempotencyKey: "local-ocr-worker-key-001"
    })
  }), env);
  assert.equal(response.status, 201);
  assert.equal((await response.json()).job.sourceStorage, "DEVICE_ONLY");
});


test("local OCR intake enforces its retained Durable Object storage cap", async () => {
  const storage = new MemoryStorage();
  await storage.put("job:filled", { id: "filled", localReportBytes: 64 * 1024 * 1024 });
  const coordinator = new SourceIntakeCoordinator({ storage }, {});
  const source = new TextEncoder().encode("%PDF-1.4");
  const response = await coordinator.fetch(request("POST", "/v1/intake/local-results", {
    title: "Over local quota", sourceFileName: "quota.pdf", sourceSizeBytes: source.byteLength,
    sourceSha256: await digest(source), pages: [{ pageNumber: 1, text: "tiny report" }],
    idempotencyKey: "local-ocr-quota-key-001"
  }));
  assert.equal(response.status, 507);
  assert.equal((await body(response)).error, "local_ocr_storage_quota_reached");
  assert.equal((await storage.list({ prefix: "job:" })).size, 1);
});
