const MAX_FILE_BYTES = 25 * 1024 * 1024;
const MAX_JSON_BYTES = 2 * 1024 * 1024;
// Reserve headroom below the 10 GB-month account free allowance; this is an app-level cap, not an account-wide billing ceiling.
const MAX_RESERVED_R2_BYTES = 8_000_000_000;
const MAX_LOCAL_REPORT_STORAGE_BYTES = 64 * 1024 * 1024;
const LEASE_MS = 5 * 60 * 1000;
const ALLOWED_TYPES = new Set(["application/pdf", "image/jpeg", "image/png", "image/heic"]);
const encoder = new TextEncoder();

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...headers }
  });
}
function error(message, status = 400) { return json({ error: message }, status); }
async function readBounded(request, limit) {
  const declared = Number(request.headers.get("content-length") || 0);
  if (declared > limit) throw Object.assign(new Error("request_too_large"), { status: 413 });
  if (!request.body) return new Uint8Array();
  const reader = request.body.getReader(), chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > limit) {
        await reader.cancel();
        throw Object.assign(new Error("request_too_large"), { status: 413 });
      }
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
  return bytes;
}
async function readJson(request, limit = 8192) {
  const bytes = await readBounded(request, limit);
  try {
    const value = JSON.parse(new TextDecoder().decode(bytes));
    if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error();
    return value;
  } catch { throw Object.assign(new Error("invalid_json"), { status: 400 }); }
}
async function sha256(bytes) {
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(digest)].map(value => value.toString(16).padStart(2, "0")).join("");
}
function validHash(value) { return typeof value === "string" && /^[a-f0-9]{64}$/.test(value); }
function sniffContentType(bytes) {
  if (bytes.length >= 5 && new TextDecoder().decode(bytes.slice(0, 5)) === "%PDF-") return "application/pdf";
  if (bytes.length >= 3 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return "image/jpeg";
  if (bytes.length >= 8 && [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a].every((v, i) => bytes[i] === v)) return "image/png";
  if (bytes.length >= 12 && new TextDecoder().decode(bytes.slice(4, 8)) === "ftyp") {
    const brand = new TextDecoder().decode(bytes.slice(8, 12));
    if (["heic", "heix", "hevc", "hevx", "heis", "hevm", "hevs", "mif1", "msf1"].includes(brand)) return "image/heic";
  }
  return null;
}
function publicJob(job) {
  const { objectKey, reportObjectKey, leaseId, ...safe } = job;
  return safe;
}
function validLease(job, leaseId) {
  return job && job.status === "PROCESSING" && typeof leaseId === "string" &&
    leaseId === job.leaseId && Number.isFinite(Date.parse(job.leaseExpiresAt)) &&
    Date.parse(job.leaseExpiresAt) > Date.now();
}

function constantTimeEqual(left, right) {
  const a = encoder.encode(String(left));
  const b = encoder.encode(String(right));
  if (a.length !== b.length) return false;
  let mismatch = 0;
  for (let i = 0; i < a.length; i++) mismatch |= a[i] ^ b[i];
  return mismatch === 0;
}
function randomTokenHex() {
  return [...crypto.getRandomValues(new Uint8Array(32))]
    .map(value => value.toString(16).padStart(2, "0")).join("");
}

/** Separate Durable Object for private source intake; original files are immutable R2 objects. */
export class SourceIntakeCoordinator {
  constructor(ctx, env) { this.storage = ctx.storage; this.env = env; this.tail = Promise.resolve(); }
  fetch(request) {
    const operation = this.tail.then(() => this.handle(request));
    this.tail = operation.then(() => undefined, () => undefined);
    return operation;
  }
  async handle(request) {
    const url = new URL(request.url), path = url.pathname;
    try {
      const ownerVerified = request.headers.get("x-sach-troi-owner-session-verified") === "1";
      const agentAuthorized = ownerVerified ? false : await this.authorizeAgent(request);
      if (!ownerVerified && !agentAuthorized) return error("unauthorized", 401);
      if (path === "/v1/intake/agent/pair" && request.method === "POST") {
        if (!ownerVerified) return error("owner_session_required", 403);
        return await this.createAgentPairing();
      }
      if (path === "/v1/intake/agent/revoke" && request.method === "POST") {
        if (!ownerVerified) return error("owner_session_required", 403);
        return await this.revokeAgentPairing();
      }
      if (agentAuthorized && !this.agentRouteAllowed(request.method, path)) {
        return error("agent_scope_forbidden", 403);
      }
      if (request.method === "POST" && path === "/v1/intake/local-results") {
        if (!ownerVerified) return error("owner_session_required", 403);
        return await this.createLocalResult(request);
      }
      if (request.method === "POST" && path === "/v1/intake/uploads") return await this.createUpload(request);
      const uploadMatch = path.match(/^\/v1\/intake\/uploads\/([0-9a-f-]{36})\/content$/i);
      if (request.method === "PUT" && uploadMatch) return await this.uploadContent(request, uploadMatch[1]);
      if (request.method === "GET" && path === "/v1/intake/jobs") return await this.claimNextJob();
      const jobMatch = path.match(/^\/v1\/intake\/jobs\/([0-9a-f-]{36})(?:\/(source|report|heartbeat|result|review))?$/i);
      if (jobMatch) {
        const [, jobId, action] = jobMatch;
        if (request.method === "GET" && !action) return await this.getJob(jobId);
        if (request.method === "GET" && action === "source") return await this.getSource(url, jobId);
        if (request.method === "GET" && action === "report") return await this.getReport(jobId);
        if (request.method === "POST" && action === "heartbeat") return await this.heartbeat(request, jobId);
        if (request.method === "POST" && action === "result") return await this.submitResult(request, jobId);
        if (request.method === "POST" && action === "review") return await this.review(request, jobId);
      }
      return error("not_found", 404);
    } catch (cause) { return error(cause?.message || "intake_error", cause?.status || 500); }
  }
  async authorizeAgent(request) {
    const authorization = request.headers.get("authorization") || "";
    const token = authorization.startsWith("Bearer ") ? authorization.slice(7) : "";
    if (!/^[a-f0-9]{64}$/.test(token)) return false;
    const active = await this.storage.get("agent-token:active");
    if (!active || !validHash(active.sha256) ||
        !Number.isFinite(Date.parse(active.expiresAt)) ||
        Date.parse(active.expiresAt) <= Date.now()) {
      if (active) await this.storage.delete("agent-token:active");
      return false;
    }
    const digest = await sha256(encoder.encode(token));
    return constantTimeEqual(digest, active.sha256);
  }
  agentRouteAllowed(method, path) {
    return (method === "GET" && path === "/v1/intake/jobs") ||
      (method === "GET" && /^\/v1\/intake\/jobs\/[0-9a-f-]{36}\/source$/i.test(path)) ||
      (method === "POST" && /^\/v1\/intake\/jobs\/[0-9a-f-]{36}\/heartbeat$/i.test(path)) ||
      (method === "POST" && /^\/v1\/intake\/jobs\/[0-9a-f-]{36}\/result$/i.test(path));
  }
  async createAgentPairing() {
    const token = randomTokenHex();
    const createdAt = new Date().toISOString();
    const expiresAt = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString();
    await this.storage.put("agent-token:active", {
      sha256: await sha256(encoder.encode(token)),
      createdAt,
      expiresAt,
      scope: "claim_download_heartbeat_submit"
    });
    return json({
      token,
      createdAt,
      expiresAt,
      scope: ["claim", "download_source", "heartbeat", "submit_ocr_result"],
      warning: "Token is shown once. It cannot upload sources, read reports, approve/reject, or access learning progress."
    }, 201);
  }
  async revokeAgentPairing() {
    const active = await this.storage.get("agent-token:active");
    if (active) await this.storage.delete("agent-token:active");
    return json({ ok: true, revoked: Boolean(active) });
  }
  async createLocalResult(request) {
    const input = await readJson(request, MAX_JSON_BYTES);
    const title = typeof input.title === "string" ? input.title.trim() : "";
    const sourceFileName = typeof input.sourceFileName === "string"
      ? input.sourceFileName.split(/[\\/]/).pop().trim().slice(0, 180) : "";
    const pageCount = Array.isArray(input.pages) ? input.pages.length : 0;
    const idempotencyKey = input.idempotencyKey;
    if (!title || title.length > 180) return error("invalid_title");
    if (!sourceFileName || /[\u0000-\u001f]/.test(sourceFileName)) return error("invalid_source_file_name");
    if (!validHash(input.sourceSha256)) return error("invalid_sha256");
    if (!Number.isInteger(input.sourceSizeBytes) || input.sourceSizeBytes < 1 || input.sourceSizeBytes > MAX_FILE_BYTES) return error("invalid_file_size");
    if (!Number.isInteger(pageCount) || pageCount < 1 || pageCount > 50) return error("invalid_page_count");
    if (typeof idempotencyKey !== "string" || !/^[A-Za-z0-9_-]{16,100}$/.test(idempotencyKey)) return error("invalid_idempotency_key");
    const report = { sourceSha256: input.sourceSha256, pages: input.pages };
    for (let i = 0; i < report.pages.length; i++) {
      const page = report.pages[i];
      if (!page || page.pageNumber !== i + 1 || typeof page.text !== "string" || page.text.length > 100000) {
        return error("invalid_page_content", 422);
      }
      if (page.ocrConfidence !== undefined &&
          (typeof page.ocrConfidence !== "number" || !Number.isFinite(page.ocrConfidence) ||
           page.ocrConfidence < 0 || page.ocrConfidence > 100)) return error("invalid_ocr_confidence", 422);
    }
    const serialized = JSON.stringify(report);
    if (encoder.encode(serialized).byteLength > MAX_JSON_BYTES) return error("report_too_large", 413);
    const resultSha256 = await sha256(encoder.encode(serialized));
    const idemKey = "local-idempotency:" + idempotencyKey;
    const existingId = await this.storage.get(idemKey);
    if (existingId) {
      const existing = await this.storage.get("job:" + existingId);
      if (!existing) return error("idempotency_record_inconsistent", 409);
      if (existing.sha256 !== input.sourceSha256 || existing.resultSha256 !== resultSha256 ||
          existing.title !== title || existing.sourceFileName !== sourceFileName) {
        return error("idempotency_key_conflict", 409);
      }
      return json({ job: publicJob(existing), duplicate: true });
    }
    const reportBytes = encoder.encode(serialized).byteLength;
    const existingJobs = await this.storage.list({ prefix: "job:" });
    const reservedLocalBytes = [...existingJobs.values()].reduce((sum, existingJob) => sum + Number(existingJob.localReportBytes || 0), 0);
    if (reservedLocalBytes + reportBytes > MAX_LOCAL_REPORT_STORAGE_BYTES) return error("local_ocr_storage_quota_reached", 507);
    const id = crypto.randomUUID(), now = new Date().toISOString();
    const job = {
      id, title, sourceFileName, sourceStorage: "DEVICE_ONLY", sourceHashOrigin: "CLIENT_DECLARED",
      contentType: "application/x-local-ocr", sizeBytes: input.sourceSizeBytes,
      pageCount, sha256: input.sourceSha256, status: "NEEDS_REVIEW",
      createdAt: now, updatedAt: now, resultReceivedAt: now,
      reportStorage: "DURABLE_OBJECT", localReportBytes: reportBytes, resultSha256, review: null
    };
    for (const page of report.pages) {
      const codePoints = Array.from(page.text);
      const chunkSize = 16000;
      const chunkCount = Math.ceil(codePoints.length / chunkSize);
      await this.storage.put("local-report:" + id + ":" + page.pageNumber, {
        chunkCount,
        ...(page.ocrConfidence === undefined ? {} : { ocrConfidence: page.ocrConfidence })
      });
      for (let chunkNumber = 0; chunkNumber < chunkCount; chunkNumber++) {
        const chunk = codePoints.slice(chunkNumber * chunkSize, (chunkNumber + 1) * chunkSize).join("");
        await this.storage.put("local-report-text:" + id + ":" + page.pageNumber + ":" + chunkNumber, chunk);
      }
    }
    await this.storage.put("job:" + id, job);
    await this.storage.put(idemKey, id);
    return json({ job: publicJob(job), duplicate: false }, 201);
  }
  async createUpload(request) {
    if (!this.env.SOURCE_INTAKE_BUCKET) return error("source_intake_storage_not_configured", 503);
    const input = await readJson(request);
    const title = typeof input.title === "string" ? input.title.trim() : "";
    const contentType = typeof input.contentType === "string" ? input.contentType.toLowerCase() : "";
    const sizeBytes = input.sizeBytes, pageCount = input.pageCount ?? 1, idempotencyKey = input.idempotencyKey;
    if (!title || title.length > 180) return error("invalid_title");
    if (!ALLOWED_TYPES.has(contentType)) return error("unsupported_content_type", 415);
    if (!Number.isInteger(sizeBytes) || sizeBytes < 1 || sizeBytes > MAX_FILE_BYTES) return error("invalid_file_size", sizeBytes > MAX_FILE_BYTES ? 413 : 400);
    if (!Number.isInteger(pageCount) || pageCount < 1 || pageCount > 50) return error("invalid_page_count");
    if (typeof idempotencyKey !== "string" || !/^[A-Za-z0-9_-]{16,100}$/.test(idempotencyKey)) return error("invalid_idempotency_key");
    if (!validHash(input.sha256)) return error("invalid_sha256");
    const idemKey = "idempotency:" + idempotencyKey;
    const existingId = await this.storage.get(idemKey);
    if (existingId) {
      const existing = await this.storage.get("job:" + existingId);
      if (!existing) return error("idempotency_record_inconsistent", 409);
      const same = existing.sha256 === input.sha256 && existing.sizeBytes === sizeBytes &&
        existing.contentType === contentType && existing.pageCount === pageCount;
      if (!same) return error("idempotency_key_conflict", 409);
      return json({ job: publicJob(existing), duplicate: true, uploadPath: "/v1/intake/uploads/" + existing.id + "/content" });
    }
    // Reserve both original and maximum report size for every job. Originals/reports are retained,
    // so the reservation is intentionally conservative and never depends on deletion.
    const rows = await this.storage.list({ prefix: "job:" });
    const reserved = [...rows.values()].reduce((sum, job) => sum + Number(job.sizeBytes || 0) + MAX_JSON_BYTES, 0);
    if (reserved + sizeBytes + MAX_JSON_BYTES > MAX_RESERVED_R2_BYTES) {
      return error("source_intake_storage_quota_reached", 507);
    }
    const id = crypto.randomUUID(), now = new Date().toISOString();
    const job = {
      id, title, contentType, sizeBytes, pageCount, sha256: input.sha256,
      status: "LOCAL_DRAFT", createdAt: now, updatedAt: now,
      objectKey: "originals/" + id + "/" + input.sha256,
      report: null, resultSha256: null, review: null
    };
    await this.storage.put("job:" + id, job);
    await this.storage.put(idemKey, id);
    return json({ job: publicJob(job), duplicate: false, uploadPath: "/v1/intake/uploads/" + id + "/content" }, 201);
  }
  async uploadContent(request, jobId) {
    if (!this.env.SOURCE_INTAKE_BUCKET) return error("source_intake_storage_not_configured", 503);
    const job = await this.storage.get("job:" + jobId);
    if (!job) return error("job_not_found", 404);
    const contentType = (request.headers.get("content-type") || "").split(";")[0].trim().toLowerCase();
    if (contentType && contentType !== job.contentType) return error("content_type_mismatch", 415);
    const bytes = await readBounded(request, MAX_FILE_BYTES);
    if (bytes.byteLength !== job.sizeBytes) return error("file_size_mismatch", 422);
    const detectedType = sniffContentType(bytes);
    if (detectedType !== job.contentType) return error("file_signature_mismatch", 415);
    const actualHash = await sha256(bytes);
    if (actualHash !== job.sha256) return error("sha256_mismatch", 422);
    if (job.status !== "LOCAL_DRAFT") {
      if (job.status === "QUEUED_FOR_LAPTOP") return json({ ok: true, duplicate: true, job: publicJob(job) });
      return error("invalid_job_state", 409);
    }
    await this.env.SOURCE_INTAKE_BUCKET.put(job.objectKey, bytes, {
      httpMetadata: { contentType: job.contentType },
      customMetadata: { jobId: job.id, sha256: job.sha256 }
    });
    job.status = "QUEUED_FOR_LAPTOP";
    job.uploadedAt = new Date().toISOString();
    job.updatedAt = job.uploadedAt;
    await this.storage.put("job:" + jobId, job);
    return json({ ok: true, duplicate: false, job: publicJob(job) });
  }
  async claimNextJob() {
    const rows = await this.storage.list({ prefix: "job:" });
    const jobs = [...rows.values()].sort((a, b) => a.createdAt.localeCompare(b.createdAt));
    const now = Date.now();
    for (const job of jobs) {
      const queued = job.status === "QUEUED_FOR_LAPTOP";
      const leaseExpiry = Date.parse(job.leaseExpiresAt || "");
      const expired = job.status === "PROCESSING" && (!Number.isFinite(leaseExpiry) || leaseExpiry <= now);
      if (!queued && !expired) continue;
      job.status = "PROCESSING";
      job.leaseId = crypto.randomUUID();
      job.leaseExpiresAt = new Date(now + LEASE_MS).toISOString();
      job.updatedAt = new Date(now).toISOString();
      await this.storage.put("job:" + job.id, job);
      return json({ job: publicJob(job), leaseId: job.leaseId, leaseExpiresAt: job.leaseExpiresAt });
    }
    return json({ job: null });
  }
  async getJob(jobId) {
    const job = await this.storage.get("job:" + jobId);
    return job ? json({ job: publicJob(job) }) : error("job_not_found", 404);
  }
  async getSource(url, jobId) {
    if (!this.env.SOURCE_INTAKE_BUCKET) return error("source_intake_storage_not_configured", 503);
    const job = await this.storage.get("job:" + jobId);
    if (!job) return error("job_not_found", 404);
    if (!validLease(job, url.searchParams.get("leaseId"))) return error("invalid_or_expired_lease", 409);
    const object = await this.env.SOURCE_INTAKE_BUCKET.get(job.objectKey);
    if (!object) return error("source_object_not_found", 404);
    return new Response(object.body, { status: 200, headers: {
      "content-type": job.contentType, "content-length": String(job.sizeBytes),
      "cache-control": "no-store", "x-source-sha256": job.sha256,
      "content-disposition": "attachment"
    }});
  }
  async getReport(jobId) {
    const job = await this.storage.get("job:" + jobId);
    if (!job) return error("report_not_found", 404);
    if (job.reportStorage === "DURABLE_OBJECT") {
      const pages = [];
      for (let pageNumber = 1; pageNumber <= job.pageCount; pageNumber++) {
        const stored = await this.storage.get("local-report:" + jobId + ":" + pageNumber);
        if (!stored) return error("report_incomplete", 500);
        const chunks = [];
        for (let chunkNumber = 0; chunkNumber < stored.chunkCount; chunkNumber++) {
          const chunk = await this.storage.get("local-report-text:" + jobId + ":" + pageNumber + ":" + chunkNumber);
          if (typeof chunk !== "string") return error("report_incomplete", 500);
          chunks.push(chunk);
        }
        pages.push({
          pageNumber,
          text: chunks.join(""),
          ...(stored.ocrConfidence === undefined ? {} : { ocrConfidence: stored.ocrConfidence })
        });
      }
      return json({ sourceSha256: job.sha256, pages }, 200, { "x-result-sha256": job.resultSha256 });
    }
    if (!job.reportObjectKey || !this.env.SOURCE_INTAKE_BUCKET) return error("report_not_found", 404);
    const object = await this.env.SOURCE_INTAKE_BUCKET.get(job.reportObjectKey);
    if (!object) return error("report_not_found", 404);
    return new Response(object.body, { status: 200, headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "x-result-sha256": job.resultSha256
    }});
  }
  async heartbeat(request, jobId) {
    const input = await readJson(request), job = await this.storage.get("job:" + jobId);
    if (!job) return error("job_not_found", 404);
    if (!validLease(job, input.leaseId)) return error("invalid_or_expired_lease", 409);
    job.leaseExpiresAt = new Date(Date.now() + LEASE_MS).toISOString();
    job.updatedAt = new Date().toISOString();
    await this.storage.put("job:" + jobId, job);
    return json({ ok: true, leaseExpiresAt: job.leaseExpiresAt });
  }
  async submitResult(request, jobId) {
    if (!this.env.SOURCE_INTAKE_BUCKET) return error("source_intake_storage_not_configured", 503);
    const input = await readJson(request, MAX_JSON_BYTES), job = await this.storage.get("job:" + jobId);
    if (!job) return error("job_not_found", 404);
    if (!validLease(job, input.leaseId)) return error("invalid_or_expired_lease", 409);
    const report = input.report;
    if (!report || typeof report !== "object" || Array.isArray(report) ||
        report.sourceSha256 !== job.sha256 || !Array.isArray(report.pages) ||
        report.pages.length !== job.pageCount) return error("invalid_report_manifest", 422);
    const pageNumbers = report.pages.map(page => page?.pageNumber);
    if (pageNumbers.some((n, i) => !Number.isInteger(n) || n !== i + 1)) return error("invalid_page_order", 422);
    for (const page of report.pages) {
      if (typeof page.text !== "string" || page.text.length > 100000) return error("invalid_page_text", 422);
    }
    const serialized = JSON.stringify(report);
    if (encoder.encode(serialized).byteLength > MAX_JSON_BYTES) return error("report_too_large", 413);
    job.resultSha256 = await sha256(encoder.encode(serialized));
    job.reportObjectKey = "reports/" + job.id + "/" + job.resultSha256 + ".json";
    await this.env.SOURCE_INTAKE_BUCKET.put(job.reportObjectKey, serialized, {
      httpMetadata: { contentType: "application/json; charset=utf-8" },
      customMetadata: { jobId: job.id, resultSha256: job.resultSha256 }
    });
    job.status = "NEEDS_REVIEW";
    job.resultReceivedAt = new Date().toISOString();
    job.updatedAt = job.resultReceivedAt;
    delete job.leaseId;
    delete job.leaseExpiresAt;
    await this.storage.put("job:" + jobId, job);
    return json({ ok: true, status: job.status, resultSha256: job.resultSha256 });
  }
  async review(request, jobId) {
    const input = await readJson(request), job = await this.storage.get("job:" + jobId);
    if (!job) return error("job_not_found", 404);
    if (!["APPROVED", "REJECTED"].includes(input.decision)) return error("invalid_review_decision");
    if (job.status !== "NEEDS_REVIEW") {
      if (job.review?.decision === input.decision && input.sourceSha256 === job.sha256 &&
          input.resultSha256 === job.resultSha256) return json({ ok: true, duplicate: true, job: publicJob(job) });
      return error("job_not_awaiting_review", 409);
    }
    if (input.sourceSha256 !== job.sha256 || input.resultSha256 !== job.resultSha256) return error("review_hash_mismatch", 409);
    job.status = input.decision;
    job.review = {
      decision: input.decision, reviewer: "sach-troi-owner",
      reviewedAt: new Date().toISOString(), sourceSha256: job.sha256,
      resultSha256: job.resultSha256,
      note: typeof input.note === "string" ? input.note.slice(0, 1000) : ""
    };
    job.updatedAt = job.review.reviewedAt;
    await this.storage.put("job:" + jobId, job);
    return json({ ok: true, job: publicJob(job), warning: "Source review approval is not clinical validation and does not publish learning content." });
  }
}
