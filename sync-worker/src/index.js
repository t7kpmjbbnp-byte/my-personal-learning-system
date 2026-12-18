import { SourceIntakeCoordinator } from "./source-intake.js";
export { SourceIntakeCoordinator };
const NOTION_VERSION = "2025-09-03";
const JSON_HEADERS = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };
const EVENT_TYPES = ["Học", "Đánh giá đạt", "Ôn nhớ tốt", "Quên", "Học lại", "Điều chỉnh cấp"];
// Persistent device sessions survive browser restarts; sign-out removes the stored token.
// One year is a maximum safety ceiling for the current signed-token implementation.
const SESSION_TTL_SECONDS = 365 * 24 * 60 * 60;
const RICH_TEXT_CHUNK_SIZE = 1800;
const MAX_RICH_TEXT_ITEMS = 90;
const MAX_RICH_TEXT_CHARS = RICH_TEXT_CHUNK_SIZE * MAX_RICH_TEXT_ITEMS;
const encoder = new TextEncoder();
function base64urlEncode(bytes) {
  let binary = "";
  for (const byte of new Uint8Array(bytes)) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}
function base64urlDecode(value) {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const binary = atob(normalized + "=".repeat((4 - normalized.length % 4) % 4));
  return Uint8Array.from(binary, char => char.charCodeAt(0));
}
function constantTimeEqual(left, right) {
  const a = encoder.encode(String(left));
  const b = encoder.encode(String(right));
  if (a.length !== b.length) return false;
  let mismatch = 0;
  for (let i = 0; i < a.length; i++) mismatch |= a[i] ^ b[i];
  return mismatch === 0;
}
async function sessionKey(secret) {
  return crypto.subtle.importKey("raw", encoder.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}
export async function createSessionToken(secret, now = Date.now(), device = null) {
  if (typeof secret !== "string" || secret.length < 29) throw new Error("session_secret_too_short");
  const issuedAt = Math.floor(now / 1000);
  const claims = { sub: "sach-troi-owner", iat: issuedAt, exp: issuedAt + SESSION_TTL_SECONDS };
  if (device && typeof device === "object") {
    claims.sid = crypto.randomUUID();
    claims.deviceId = typeof device.deviceId === "string" && /^[a-zA-Z0-9_-]{12,100}$/.test(device.deviceId)
      ? device.deviceId : crypto.randomUUID();
    claims.deviceName = typeof device.deviceName === "string"
      ? device.deviceName.replace(/[<>\r\n]/g, "").trim().slice(0, 80) || "Thiết bị không tên"
      : "Thiết bị không tên";
  }
  const header = base64urlEncode(encoder.encode(JSON.stringify({ alg: "HS256", typ: "JWT" })));
  const payload = base64urlEncode(encoder.encode(JSON.stringify(claims)));
  const input = header + "." + payload;
  const signature = await crypto.subtle.sign("HMAC", await sessionKey(secret), encoder.encode(input));
  return input + "." + base64urlEncode(signature);
}
export function readSessionClaims(token) {
  try {
    const part = String(token || "").split(".")[1];
    if (!part) return null;
    const value = JSON.parse(new TextDecoder().decode(base64urlDecode(part)));
    return value && value.sub === "sach-troi-owner" ? value : null;
  } catch { return null; }
}
export async function verifySessionToken(token, secret, now = Date.now()) {
  if (typeof token !== "string" || token.length > 2048 || typeof secret !== "string" || secret.length < 29) return false;
  const parts = token.split(".");
  if (parts.length !== 3) return false;
  try {
    const input = parts[0] + "." + parts[1];
    const valid = await crypto.subtle.verify("HMAC", await sessionKey(secret), base64urlDecode(parts[2]), encoder.encode(input));
    if (!valid) return false;
    const header = JSON.parse(new TextDecoder().decode(base64urlDecode(parts[0])));
    const payload = JSON.parse(new TextDecoder().decode(base64urlDecode(parts[1])));
    const nowSeconds = Math.floor(now / 1000);
    return header.alg === "HS256" && payload.sub === "sach-troi-owner" &&
      Number.isInteger(payload.exp) && payload.exp > nowSeconds &&
      Number.isInteger(payload.iat) && payload.iat <= nowSeconds + 60;
  } catch { return false; }
}


function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), { status, headers: { ...JSON_HEADERS, ...headers } });
}
function corsHeaders(origin, env) {
  const allowed = (env.APP_ORIGIN || "").split(",").map(x => x.trim()).filter(Boolean);
  return {
    "access-control-allow-origin": allowed.includes(origin) ? origin : "null",
    "access-control-allow-methods": "GET,POST,PUT,OPTIONS",
    "access-control-allow-headers": "authorization,content-type",
    "access-control-expose-headers": "x-result-sha256",
    "access-control-max-age": "86400",
    "vary": "Origin"
  };
}
export function richText(value) {
  const characters = Array.from(String(value ?? ""));
  if (!characters.length) return [{ type: "text", text: { content: "" } }];
  const chunks = [];
  for (let i = 0; i < characters.length; i += RICH_TEXT_CHUNK_SIZE) {
    chunks.push({
      type: "text",
      text: { content: characters.slice(i, i + RICH_TEXT_CHUNK_SIZE).join("") }
    });
  }
  return chunks;
}
export function joinRichText(items) {
  return (Array.isArray(items) ? items : [])
    .map(item => String(item?.plain_text ?? item?.text?.content ?? ""))
    .join("");
}
function oversizedRichText(properties) {
  return Object.entries(properties).flatMap(([name, value]) => {
    const items = value?.rich_text || value?.title || [];
    const total = items.reduce((sum, item) => sum + String(item?.text?.content ?? "").length, 0);
    return items.length > MAX_RICH_TEXT_ITEMS ||
      total > MAX_RICH_TEXT_CHARS ||
      items.some(item => String(item?.text?.content ?? "").length > 2000)
      ? [name] : [];
  });
}
function stableJson(value) {
  if (Array.isArray(value)) return value.map(stableJson);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, stableJson(value[key])]));
  }
  return value;
}
function sameJson(a, b) {
  return JSON.stringify(stableJson(a)) === JSON.stringify(stableJson(b));
}
export function eventSnapshotMatches(current, saved) {
  const state = saved?.state;
  if (!current || !state || typeof state !== "object") return false;
  return current.lightLevel === state.lightLevel &&
    current.forgetCount === state.forgetCount &&
    current.learned === Boolean(state.learned) &&
    current.title === (state.title || current.title || saved.topicId) &&
    current.map === (state.map || current.map || "") &&
    current.status === (state.status || "Đang học") &&
    current.device === (saved.device || "unknown") &&
    current.updatedAt === saved.occurredAt &&
    sameJson(current.payload || {}, state.payload || {});
}
export function stateSnapshotMatches(current, state, topicId, occurredAt, device) {
  if (!current || current.payloadValid === false || !current.payload || !state || typeof state !== "object") return false;
  return current.lightLevel === state.lightLevel &&
    current.forgetCount === state.forgetCount &&
    current.learned === Boolean(state.learned) &&
    current.title === (state.title || current.title || topicId) &&
    current.map === (state.map || current.map || "") &&
    current.status === (state.status || "Đang học") &&
    current.device === (device || "unknown") &&
    current.updatedAt === occurredAt &&
    sameJson(current.payload || {}, state.payload || {});
}
async function notion(env, path, method = "GET", body) {
  const response = await fetch("https://api.notion.com/v1" + path, {
    method,
    headers: {
      authorization: "Bearer " + env.NOTION_TOKEN,
      "notion-version": NOTION_VERSION,
      "content-type": "application/json"
    },
    body: body ? JSON.stringify(body) : undefined
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error("Notion API request failed");
    error.status = response.status;
    error.code = data.code || "notion_error";
    throw error;
  }
  return data;
}
function titleText(page, property) {
  return page?.properties?.[property]?.title?.[0]?.plain_text || "";
}
function richTextValue(page, property) {
  return joinRichText(page?.properties?.[property]?.rich_text);
}
function selectValue(page, property) {
  return page?.properties?.[property]?.select?.name || "";
}
function multiSelectValues(page, property) {
  return (page?.properties?.[property]?.multi_select || []).map(item => item.name).filter(Boolean);
}
function questionPayload(page) {
  const properties = page?.properties || {};
  const rawOptions = richTextValue(page, "Lua chon OCR");
  const options = rawOptions.split(/[;\r\n]+/).map(part => {
    const match = part.trim().match(/^([ABCD])[.)]\s*(.+)$/);
    return match ? { key: match[1], text: match[2].trim() } : null;
  }).filter(Boolean);
  return {
    id: titleText(page, "Ma cau"),
    question: richTextValue(page, "Cau hoi OCR"),
    options,
    optionsText: rawOptions,
    subject: selectValue(page, "Chuyen khoa"),
    topic: richTextValue(page, "Chu de"),
    page: properties["Trang de"]?.number ?? null,
    ocrStatus: selectValue(page, "Trang thai OCR"),
    skills: multiSelectValues(page, "Nang luc"),
    reviewRequired: selectValue(page, "Trang thai OCR") !== "Tam trich xuat"
  };
}
async function queryQuestionById(env, questionId) {
  const result = await notion(env, `/data_sources/${env.QUESTION_BANK_SOURCE_ID}/query`, "POST", {
    filter: { property: "Ma cau", title: { equals: questionId } },
    page_size: 2
  });
  return result.results || [];
}
function numberValue(page, property) {
  return page?.properties?.[property]?.number ?? 0;
}
function pageSelectName(page, property) {
  return page?.properties?.[property]?.select?.name || "";
}
async function queryFirst(env, sourceId, property, kind, value) {
  const filter = kind === "title"
    ? { property, title: { equals: value } }
    : { property, rich_text: { equals: value } };
  const result = await notion(env, `/data_sources/${sourceId}/query`, "POST", { filter, page_size: 100 });
  return result.results || [];
}
async function queryAll(env, sourceId, property, value, cursor) {
  const body = { filter: { property, rich_text: { equals: value } }, page_size: 100 };
  if (cursor) body.start_cursor = cursor;
  return notion(env, `/data_sources/${sourceId}/query`, "POST", body);
}
async function querySnapshots(env, cursor) {
  const body = { page_size: 100 };
  if (cursor) body.start_cursor = cursor;
  return notion(env, `/data_sources/${env.TOPIC_STATE_SOURCE_ID}/query`, "POST", body);
}
export function parseStoredJson(value) {
  const raw = String(value ?? "").trim();
  if (!raw) return { value: {}, valid: true };
  try {
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return { value: null, valid: false };
    }
    return { value: parsed, valid: true };
  } catch {
    return { value: null, valid: false };
  }
}

export function validateEventInput(input) {
  if (!input || typeof input !== "object" || Array.isArray(input)) return "invalid_input";
  const state = input.state;
  if (!state || typeof state !== "object" || Array.isArray(state)) return "invalid_state";
  if (!Number.isInteger(state.lightLevel) || state.lightLevel < 0 || state.lightLevel > 5 ||
      !Number.isInteger(state.forgetCount) || state.forgetCount < 0) return "invalid_state";
  for (const key of ["title", "map"]) {
    if (state[key] !== undefined && (typeof state[key] !== "string" || state[key].length > 1900)) {
      return "invalid_state";
    }
  }
  if (state.status !== undefined && (typeof state.status !== "string" || state.status.length > 100)) {
    return "invalid_state";
  }
  if (state.learned !== undefined && typeof state.learned !== "boolean") return "invalid_state";
  if (state.payload !== undefined &&
      (!state.payload || typeof state.payload !== "object" || Array.isArray(state.payload))) {
    return "invalid_state";
  }
  if (input.payload !== undefined &&
      (!input.payload || typeof input.payload !== "object" || Array.isArray(input.payload))) {
    return "invalid_payload";
  }
  let serializedSize;
  try {
    serializedSize = JSON.stringify({ state, payload: input.payload || {} }).length;
  } catch {
    return "invalid_payload";
  }
  if (serializedSize > MAX_RICH_TEXT_CHARS) return "payload_too_large";
  for (const key of ["device", "evidence", "appVersion"]) {
    if (input[key] !== undefined && (typeof input[key] !== "string" || input[key].length > 1900)) {
      return "invalid_" + key;
    }
  }
  if (typeof input.occurredAt !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/.test(input.occurredAt) ||
      !Number.isFinite(Date.parse(input.occurredAt))) return "invalid_occurred_at";
  for (const key of ["beforeLevel", "afterLevel"]) {
    if (input[key] !== undefined &&
        (!Number.isInteger(input[key]) || input[key] < 0 || input[key] > 5)) return "invalid_" + key;
  }
  return null;
}

function statePayload(page) {
  const p = page.properties || {};
  const storedPayload = parseStoredJson(richTextValue(page, "Payload JSON"));
  return {
    pageId: page.id,
    topicId: titleText(page, "Topic ID"),
    title: richTextValue(page, "Tên chủ đề"),
    map: richTextValue(page, "Bản đồ"),
    lightLevel: numberValue(page, "Cấp ánh sáng"),
    forgetCount: numberValue(page, "Số lần quên"),
    learned: p["Đã học"]?.checkbox || false,
    status: p["Trạng thái"]?.select?.name || "Chưa khai mở",
    updatedAt: p["Cập nhật lúc"]?.date?.start || null,
    device: richTextValue(page, "Thiết bị cập nhật"),
    revision: numberValue(page, "Revision"),
    schemaVersion: numberValue(page, "Schema version"),
    payload: storedPayload.value,
    payloadValid: storedPayload.valid
  };
}
// Legacy routes must preserve server-owned FSRS; never silently merge a stale client.
function checkProtectedFsrs(current, requestedState) {
  if (current && current.payloadValid === false) return "invalid_current_payload";
  // Preserve legacy top-level FSRS if it exists; do not silently migrate it.
  const oldPayload = current?.payload || {};
  const newPayload = requestedState?.payload || {};
  if (Object.hasOwn(oldPayload, "fsrs") !== Object.hasOwn(newPayload, "fsrs") ||
      (Object.hasOwn(oldPayload, "fsrs") && !sameJson(oldPayload.fsrs, newPayload.fsrs))) return "protected_fsrs_conflict";
  const before = current?.payload?.appRecord;
  const next = requestedState?.payload?.appRecord;
  const hasBefore = !!before && Object.hasOwn(before, "fsrs");
  const hasNext = !!next && Object.hasOwn(next, "fsrs");
  if (hasBefore !== hasNext || (hasBefore && !sameJson(before.fsrs, next.fsrs))) return "protected_fsrs_conflict";
  return null;
}
function makeSnapshot(input, current, revision) {
  const next = input.state;
  return {
    "Topic ID": { title: richText(input.topicId) },
    "Tên chủ đề": { rich_text: richText(next.title || current?.title || input.topicId) },
    "Bản đồ": { rich_text: richText(next.map || current?.map || "") },
    "Cấp ánh sáng": { number: next.lightLevel },
    "Số lần quên": { number: next.forgetCount },
    "Đã học": { checkbox: Boolean(next.learned) },
    "Trạng thái": { select: { name: next.status || "Đang học" } },
    "Cập nhật lúc": { date: { start: input.occurredAt } },
    "Thiết bị cập nhật": { rich_text: richText(input.device || "unknown") },
    "Revision": { number: revision },
    "Payload JSON": { rich_text: richText(JSON.stringify(next.payload || {})) },
    "Schema version": { number: 1 }
  };
}
async function writeSnapshot(env, existing, properties) {
  if (existing) {
    await notion(env, `/pages/${existing.id}`, "PATCH", { properties });
  } else {
    await notion(env, "/pages", "POST", {
      parent: { type: "data_source_id", data_source_id: env.TOPIC_STATE_SOURCE_ID },
      properties
    });
  }
}
async function findEvent(env, eventId) {
  // Any second matching row means the event ID is already ambiguous. A full
  // page is also treated as ambiguous rather than silently trusting row zero.
  const rows = await queryFirst(env, env.EVENT_LOG_SOURCE_ID, "Event ID", "title", eventId);
  return { event: rows.length === 1 ? rows[0] : null, ambiguous: rows.length > 1 || rows.length === 100 };
}
async function findUniqueTopicState(env, topicId) {
  const rows = await queryFirst(env, env.TOPIC_STATE_SOURCE_ID, "Topic ID", "title", topicId);
  return { page: rows.length === 1 ? rows[0] : null, ambiguous: rows.length > 1 || rows.length === 100 };
}
async function handle(request, env) {
  const url = new URL(request.url);
  if (request.method === "GET" && url.pathname === "/health") {
    return json({ ok: true, service: "sach-troi-sync", schemaVersion: 1 });
  }
  if (request.method === "POST" && url.pathname === "/auth/login") {
    if (!env.OWNER_LOGIN_PASSWORD || !env.SESSION_SIGNING_SECRET || env.SESSION_SIGNING_SECRET.length < 29) {
      return json({ error: "auth_not_configured" }, 503);
    }
    const declaredLength = Number(request.headers.get("content-length") || 0);
    if (declaredLength > 4096) return json({ error: "request_too_large" }, 413);
    let credentials;
    try { credentials = await request.json(); } catch { return json({ error: "invalid_json" }, 400); }
    if (!credentials || typeof credentials.password !== "string" || credentials.password.length > 1024) {
      return json({ error: "invalid_credentials" }, 400);
    }
    if (!constantTimeEqual(credentials.password, env.OWNER_LOGIN_PASSWORD)) return json({ error: "unauthorized" }, 401);
    const token = await createSessionToken(env.SESSION_SIGNING_SECRET, Date.now(), { deviceId: credentials.deviceId, deviceName: credentials.deviceName });
    return json({ token, expiresIn: SESSION_TTL_SECONDS, tokenType: "Bearer" }, 200, { "cache-control": "no-store" });
  }

  if (url.pathname.startsWith("/v1/intake/")) {
    if (!env.SOURCE_INTAKE_COORDINATOR) {
      return json({ error: "source_intake_not_configured" }, 503);
    }
    const auth = request.headers.get("authorization") || "";
    const sessionToken = auth.startsWith("Bearer ") ? auth.slice(7) : "";
    const ownerVerified = await verifySessionToken(sessionToken, env.SESSION_SIGNING_SECRET);
    const headers = new Headers(request.headers);
    // Never trust a client-supplied internal marker; only this Worker may set it.
    headers.delete("x-sach-troi-owner-session-verified");
    if (ownerVerified) headers.set("x-sach-troi-owner-session-verified", "1");
    const intakeId = env.SOURCE_INTAKE_COORDINATOR.idFromName("private-source-intake");
    const intake = env.SOURCE_INTAKE_COORDINATOR.get(intakeId);
    return intake.fetch(new Request(request, { headers }));
  }

  if (!env.NOTION_TOKEN || !env.SESSION_SIGNING_SECRET || !env.TOPIC_STATE_SOURCE_ID || !env.EVENT_LOG_SOURCE_ID) {
    return json({ error: "server_not_configured" }, 503);
  }
  const auth = request.headers.get("authorization") || "";
  const sessionToken = auth.startsWith("Bearer ") ? auth.slice(7) : "";
  if (!(await verifySessionToken(sessionToken, env.SESSION_SIGNING_SECRET))) return json({ error: "unauthorized" }, 401);

  if (url.pathname.startsWith("/v1/question-bank")) {
    if (!env.QUESTION_BANK_SOURCE_ID) return json({ error: "question_bank_not_configured" }, 503);
    if (request.method === "GET" && url.pathname === "/v1/question-bank") {
      const includeReview = url.searchParams.get("includeReview") === "true";
      const cursor = url.searchParams.get("cursor") || undefined;
      const filter = includeReview ? undefined : {
        property: "Trang thai OCR",
        select: { equals: "Tam trich xuat" }
      };
      const body = { page_size: 100 };
      if (filter) body.filter = filter;
      if (cursor) body.start_cursor = cursor;
      const result = await notion(env, `/data_sources/${env.QUESTION_BANK_SOURCE_ID}/query`, "POST", body);
      return json({
        questions: (result.results || []).map(questionPayload),
        hasMore: Boolean(result.has_more),
        nextCursor: result.next_cursor || null,
        answerKeysIncluded: false
      });
    }
    if (request.method === "POST" && url.pathname === "/v1/question-bank/answer") {
      const declaredLength = Number(request.headers.get("content-length") || 0);
      if (declaredLength > 2048) return json({ error: "request_too_large" }, 413);
      let input;
      try { input = await request.json(); } catch { return json({ error: "invalid_json" }, 400); }
      if (!input || typeof input.questionId !== "string" || input.questionId.length > 200 ||
          !["A", "B", "C", "D"].includes(input.selectedOption)) {
        return json({ error: "invalid_answer_submission" }, 400);
      }
      const rows = await queryQuestionById(env, input.questionId);
      if (rows.length !== 1) return json({ error: rows.length ? "question_id_ambiguous" : "question_not_found" }, rows.length ? 409 : 404);
      const question = rows[0];
      const status = selectValue(question, "Trang thai OCR");
      const correctAnswer = selectValue(question, "Dap an ma 01 OCR");
      if (status !== "Tam trich xuat" || !["A", "B", "C", "D"].includes(correctAnswer)) {
        return json({ error: "answer_not_available_for_practice", ocrStatus: status || "unknown" }, 409);
      }
      return json({
        questionId: input.questionId,
        selectedOption: input.selectedOption,
        correctOption: correctAnswer,
        isCorrect: input.selectedOption === correctAnswer,
        progressChanged: false
      });
    }
    return json({ error: "method_not_allowed" }, 405, { allow: "GET, POST" });
  }
  if (request.method === "GET" && url.pathname === "/v1/states") {
    const cursor = url.searchParams.get("cursor") || undefined;
    const result = await querySnapshots(env, cursor);
    return json({
      states: (result.results || []).map(statePayload),
      hasMore: Boolean(result.has_more),
      nextCursor: result.next_cursor || null
    });
  }
  if (request.method === "GET" && url.pathname === "/v1/state") {
    const topicId = url.searchParams.get("topicId");
    if (!topicId) return json({ error: "topicId_required" }, 400);
    const lookup = await findUniqueTopicState(env, topicId);
    if (lookup.ambiguous) return json({ error: "topic_id_not_unique" }, 409);
    return json({ state: lookup.page ? statePayload(lookup.page) : null });
  }
  if (request.method === "POST" && url.pathname === "/v1/state") {
    const declaredLength = Number(request.headers.get("content-length") || 0);
    if (declaredLength > MAX_RICH_TEXT_CHARS + 8192) return json({ error: "request_too_large" }, 413);
    let input;
    try { input = await request.json(); } catch { return json({ error: "invalid_json" }, 400); }
    const required = ["requestId", "topicId", "occurredAt", "state", "baseRevision"];
    if (!input || required.some(k => input[k] === undefined || input[k] === null || input[k] === "")) {
      return json({ error: "missing_required_fields", required }, 400);
    }
    const validationError = validateEventInput({ state: input.state, occurredAt: input.occurredAt, device: input.device });
    if (validationError) return json({ error: validationError }, validationError === "payload_too_large" ? 413 : 400);
    if (typeof input.requestId !== "string" || input.requestId.length > 200 ||
        typeof input.topicId !== "string" || input.topicId.length > 200 ||
        !Number.isInteger(input.baseRevision) || input.baseRevision < 0) {
      return json({ error: "invalid_identifier" }, 400);
    }

    const stateLookup = await findUniqueTopicState(env, input.topicId);
    if (stateLookup.ambiguous) return json({ error: "topic_id_not_unique" }, 409);
    const existingStatePage = stateLookup.page;
    const current = existingStatePage ? statePayload(existingStatePage) : null;
    const currentRevision = current?.revision || 0;

    // A retry is idempotent only when both its operation ID and full snapshot match.
    if (current?.payload?.syncRequestId === input.requestId && currentRevision === input.baseRevision + 1) {
      const expectedState = {
        ...input.state,
        payload: { ...(input.state.payload || {}), syncRequestId: input.requestId }
      };
      if (!stateSnapshotMatches(current, expectedState, input.topicId, input.occurredAt, input.device)) {
        return json({ error: "request_id_conflict", currentRevision }, 409);
      }
      return json({ ok: true, duplicate: true, requestId: input.requestId, revision: currentRevision });
    }
    if (input.baseRevision !== currentRevision) {
      return json({ error: "revision_conflict", currentRevision, currentState: current }, 409);
    }

    const protectedError = checkProtectedFsrs(current, input.state);
    if (protectedError) return json({ error: protectedError }, 409);
    const revision = currentRevision + 1;
    const next = {
      ...input.state,
      payload: { ...(input.state.payload || {}), syncRequestId: input.requestId }
    };
    const snapshotProperties = makeSnapshot({ ...input, state: next }, current, revision);
    const oversized = oversizedRichText(snapshotProperties);
    if (oversized.length) {
      return json({ error: "text_field_too_large", properties: oversized, maxCharacters: MAX_RICH_TEXT_CHARS }, 413);
    }
    await writeSnapshot(env, existingStatePage, snapshotProperties);
    return json({ ok: true, requestId: input.requestId, revision });
  }
  if (request.method === "GET" && url.pathname === "/v1/events") {
    const topicId = url.searchParams.get("topicId");
    if (!topicId) return json({ error: "topicId_required" }, 400);
    const cursor = url.searchParams.get("cursor") || undefined;
    const result = await queryAll(env, env.EVENT_LOG_SOURCE_ID, "Topic ID", topicId, cursor);
    return json({
      events: (result.results || []).map(page => ({
        pageId: page.id,
        eventId: titleText(page, "Event ID"),
        topicId: richTextValue(page, "Topic ID"),
        type: page.properties["Loại sự kiện"]?.select?.name || "",
        occurredAt: page.properties["Thời điểm"]?.date?.start || null,
        beforeLevel: page.properties["Cấp trước"]?.number ?? null,
        afterLevel: page.properties["Cấp sau"]?.number ?? null,
        forgetCount: page.properties["Số lần quên"]?.number ?? 0,
        device: richTextValue(page, "Thiết bị"),
        evidence: richTextValue(page, "Bằng chứng"),
        payload: parseStoredJson(richTextValue(page, "Payload JSON")).value,
        payloadValid: parseStoredJson(richTextValue(page, "Payload JSON")).valid
      })),
      hasMore: Boolean(result.has_more),
      nextCursor: result.next_cursor || null
    });
  }
  if (request.method === "POST" && url.pathname === "/v1/events") {
    const declaredLength = Number(request.headers.get("content-length") || 0);
    if (declaredLength > MAX_RICH_TEXT_CHARS + 8192) return json({ error: "request_too_large" }, 413);
    let input;
    try { input = await request.json(); } catch { return json({ error: "invalid_json" }, 400); }
    const required = ["eventId", "topicId", "type", "occurredAt", "state", "baseRevision"];
    if (!input || required.some(k => input[k] === undefined || input[k] === null || input[k] === "")) {
      return json({ error: "missing_required_fields", required }, 400);
    }
    if (!EVENT_TYPES.includes(input.type)) return json({ error: "invalid_event_type" }, 400);
    const validationError = validateEventInput(input);
    if (validationError) return json({ error: validationError }, validationError === "payload_too_large" ? 413 : 400);
    const next = input.state;
    if (typeof input.eventId !== "string" || input.eventId.length > 200 ||
        typeof input.topicId !== "string" || input.topicId.length > 200 ||
        !Number.isInteger(input.baseRevision) || input.baseRevision < 0) {
      return json({ error: "invalid_identifier" }, 400);
    }

    const eventLookup = await findEvent(env, input.eventId);
    if (eventLookup.ambiguous) return json({ error: "event_id_not_unique" }, 409);
    const existingEvent = eventLookup.event;
    const stateLookup = await findUniqueTopicState(env, input.topicId);
    if (stateLookup.ambiguous) return json({ error: "topic_id_not_unique" }, 409);
    const existingStatePage = stateLookup.page;
    const current = existingStatePage ? statePayload(existingStatePage) : null;
    const baseRevision = input.baseRevision;
    const currentRevision = current?.revision || 0;

    // If a previous request wrote the event but failed before updating the snapshot,
    // retrying the same event ID can safely complete that snapshot write.
    if (existingEvent) {
      let saved = {};
      try { saved = JSON.parse(richTextValue(existingEvent, "Payload JSON") || "{}"); } catch {}
      const duplicateMatches =
        saved.state &&
        saved.topicId === input.topicId &&
        saved.baseRevision === baseRevision &&
        saved.occurredAt === input.occurredAt &&
        saved.device === (input.device || "unknown") &&
        saved.beforeLevel === (input.beforeLevel ?? saved.beforeLevel) &&
        saved.afterLevel === (input.afterLevel ?? next.lightLevel) &&
        saved.evidence === (input.evidence || "") &&
        saved.appVersion === (input.appVersion || "") &&
        sameJson(saved.state, next) &&
        sameJson(saved.userPayload || {}, input.payload || {}) &&
        pageSelectName(existingEvent, "Loại sự kiện") === input.type &&
        (existingEvent.properties["Thời điểm"]?.date?.start || null) === input.occurredAt &&
        (existingEvent.properties["Cấp trước"]?.number ?? null) === saved.beforeLevel &&
        (existingEvent.properties["Cấp sau"]?.number ?? null) === (input.afterLevel ?? next.lightLevel) &&
        richTextValue(existingEvent, "Bằng chứng") === (input.evidence || "") &&
        richTextValue(existingEvent, "App version") === (input.appVersion || "");
      if (!duplicateMatches) {
        return json({ error: "event_id_conflict" }, 409);
      }
      const targetRevision = Number(saved.baseRevision || 0) + 1;
      if (currentRevision === Number(saved.baseRevision || 0)) {
        const protectedError = checkProtectedFsrs(current, saved.state);
        if (protectedError) return json({ error: protectedError }, 409);
        const reconciledProperties = makeSnapshot(saved, current, targetRevision);
        if (oversizedRichText(reconciledProperties).length) {
          return json({ error: "stored_payload_too_large" }, 409);
        }
        await writeSnapshot(env, existingStatePage, reconciledProperties);
        return json({ ok: true, duplicate: true, reconciled: true, eventId: input.eventId, revision: targetRevision });
      }
      if (currentRevision === targetRevision && eventSnapshotMatches(current, saved)) {
        return json({ ok: true, duplicate: true, reconciled: false, eventId: input.eventId, revision: currentRevision });
      }
      // A later revision alone does not prove this event was applied to the snapshot.
      // Refuse to report success when another write may have overtaken reconciliation.
      return json({ error: "event_reconciliation_conflict", currentRevision, expectedRevision: targetRevision }, 409);
    }
    if (baseRevision !== currentRevision) {
      return json({ error: "revision_conflict", currentRevision, currentState: current }, 409);
    }

    const protectedError = checkProtectedFsrs(current, next);
    if (protectedError) return json({ error: protectedError }, 409);
    const revision = currentRevision + 1;
    const eventPayload = {
      userPayload: input.payload || {},
      state: next,
      topicId: input.topicId,
      baseRevision,
      occurredAt: input.occurredAt,
      device: input.device || "unknown",
      type: input.type,
      beforeLevel: input.beforeLevel ?? current?.lightLevel ?? 0,
      afterLevel: input.afterLevel ?? next.lightLevel,
      evidence: input.evidence || "",
      appVersion: input.appVersion || ""
    };
    const eventProperties = {
      "Event ID": { title: richText(input.eventId) },
      "Topic ID": { rich_text: richText(input.topicId) },
      "Tên chủ đề": { rich_text: richText(next.title || current?.title || input.topicId) },
      "Loại sự kiện": { select: { name: input.type } },
      "Thời điểm": { date: { start: input.occurredAt } },
      "Cấp trước": { number: input.beforeLevel ?? current?.lightLevel ?? 0 },
      "Cấp sau": { number: input.afterLevel ?? next.lightLevel },
      "Số lần quên": { number: next.forgetCount },
      "Thiết bị": { rich_text: richText(input.device || "unknown") },
      "Bằng chứng": { rich_text: richText(input.evidence || "") },
      "Payload JSON": { rich_text: richText(JSON.stringify(eventPayload)) },
      "App version": { rich_text: richText(input.appVersion || "") }
    };
    const snapshotProperties = makeSnapshot(input, current, revision);
    const oversized = [
      ...oversizedRichText(eventProperties).map(property => "event:" + property),
      ...oversizedRichText(snapshotProperties).map(property => "snapshot:" + property)
    ];
    if (oversized.length) {
      return json({ error: "text_field_too_large", properties: oversized, maxCharacters: MAX_RICH_TEXT_CHARS }, 413);
    }
    await notion(env, "/pages", "POST", {
      parent: { type: "data_source_id", data_source_id: env.EVENT_LOG_SOURCE_ID },
      properties: eventProperties
    });
    await writeSnapshot(env, existingStatePage, snapshotProperties);
    return json({ ok: true, eventId: input.eventId, revision });
  }
  return json({ error: "not_found" }, 404);
}

export class SyncWriteCoordinator {
  constructor(ctx, env) {
    this.env = env;
    const memory = new Map();
    this.storage = ctx.storage || {
      get: key => memory.get(key),
      put: (key, value) => memory.set(key, value),
      delete: key => memory.delete(key),
      list: ({ prefix = "" } = {}) => new Map([...memory.entries()].filter(([key]) => key.startsWith(prefix)))
    };
    this.tail = Promise.resolve();
  }
  async handleRequest(request) {
    const url = new URL(request.url);
    const isEventWrite = request.method === "POST" && url.pathname === "/v1/events";
    const isSnapshotWrite = request.method === "POST" && url.pathname === "/v1/state";
    if (isEventWrite || isSnapshotWrite) {
      const input = await request.clone().json().catch(() => null);
      const topicId = typeof input?.topicId === "string" ? input.topicId : "";
      if (topicId) {
        const pendingKey = "pending-event:" + topicId;
        const pending = await this.storage.get(pendingKey);
        const eventId = typeof input?.eventId === "string" ? input.eventId : "";
        if (pending && (!isEventWrite || pending.eventId !== eventId)) {
          return json({
            error: "pending_event_recovery_required",
            topicId,
            pendingEventId: pending.eventId
          }, 409);
        }
        let createdPending = false;
        if (isEventWrite && !pending && eventId) {
          await this.storage.put(pendingKey, {
            eventId,
            topicId,
            baseRevision: input.baseRevision,
            createdAt: new Date().toISOString()
          });
          createdPending = true;
        }
        const response = await handle(request, this.env);
        if (isEventWrite) {
          if (response.ok) {
            await this.storage.delete(pendingKey);
          } else if (createdPending && response.status < 500) {
            // Clear only explicit application-level rejections. Upstream Notion
            // failures can use 4xx statuses too, but may occur after the event
            // append; those must retain the recovery marker.
            const result = await response.clone().json().catch(() => ({}));
            if (result.error && result.error !== "internal_error") {
              await this.storage.delete(pendingKey);
            }
          }
          // On 5xx or thrown upstream errors, retain the marker. The same event
          // ID must be retried/reconciled before another write can pass this topic.
        }
        return response;
      }
    }
    if (request.method === "POST" && url.pathname === "/_internal/session/register") {
      const body = await request.json().catch(() => ({}));
      if (!body.sid || !body.deviceId || !body.expiresAt) return json({ error: "invalid_session_record" }, 400);
      await this.storage.put("session:" + body.sid, {
        sid: body.sid, deviceId: body.deviceId, deviceName: body.deviceName || "Thiết bị không tên",
        createdAt: body.createdAt || new Date().toISOString(), lastSeenAt: body.createdAt || new Date().toISOString(),
        expiresAt: body.expiresAt, revoked: false
      });
      return json({ ok: true });
    }
    if (request.method === "POST" && url.pathname === "/_internal/session/check") {
      const body = await request.json().catch(() => ({}));
      const record = body.sid ? await this.storage.get("session:" + body.sid) : null;
      if (!record || record.revoked || Date.parse(record.expiresAt) <= Date.now()) return json({ active: false });
      if (!record.lastSeenAt || Date.now() - Date.parse(record.lastSeenAt) > 5 * 60 * 1000) {
        record.lastSeenAt = new Date().toISOString();
        await this.storage.put("session:" + body.sid, record);
      }
      return json({ active: true });
    }
    if (request.method === "POST" && url.pathname === "/_internal/session/revoke") {
      const body = await request.json().catch(() => ({}));
      const record = body.sid ? await this.storage.get("session:" + body.sid) : null;
      if (record) { record.revoked = true; record.revokedAt = new Date().toISOString(); await this.storage.put("session:" + body.sid, record); }
      return json({ ok: true });
    }
    if (request.method === "POST" && url.pathname === "/_internal/session/list") {
      const body = await request.json().catch(() => ({}));
      const records = await this.storage.list({ prefix: "session:" });
      const sessions = [];
      for (const [key, value] of records) {
        if (value && !value.revoked && Date.parse(value.expiresAt) > Date.now()) sessions.push(value);
      }
      return json({ sessions, currentSid: body.currentSid || null });
    }
    if (request.method === "POST" && url.pathname === "/_internal/login/check") {
      const key = await this.loginRateLimitKey(request.headers.get("x-login-ip") || "unknown");
      const current = await this.storage.get(key) || { attempts: [], blockedUntil: 0 };
      if (current.blockedUntil > Date.now()) {
        const retryAfter = Math.max(1, Math.ceil((current.blockedUntil - Date.now()) / 1000));
        return json({ error: "rate_limited" }, 429, { "retry-after": String(retryAfter) });
      }
      return json({ ok: true });
    }
    if (request.method === "POST" && url.pathname === "/_internal/login/result") {
      const ip = request.headers.get("x-login-ip") || "unknown";
      const key = await this.loginRateLimitKey(ip);
      const body = await request.json().catch(() => ({}));
      if (body.success === true) {
        await this.storage.delete(key);
      } else {
        const now = Date.now();
        const current = await this.storage.get(key) || { attempts: [], blockedUntil: 0 };
        const attempts = current.attempts.filter(timestamp => Number.isFinite(timestamp) && now - timestamp < 15 * 60 * 1000);
        attempts.push(now);
        const blockedUntil = attempts.length >= 5 ? now + 15 * 60 * 1000 : 0;
        await this.storage.put(key, { attempts: blockedUntil ? [] : attempts, blockedUntil });
      }
      return json({ ok: true });
    }
    return handle(request, this.env);
  }
  async loginRateLimitKey(ip) {
    const digest = await crypto.subtle.digest("SHA-256", encoder.encode(ip));
    return "login:" + base64urlEncode(digest);
  }
  fetch(request) {
    const operation = this.tail.then(() => this.handleRequest(request));
    this.tail = operation.then(() => undefined, () => undefined);
    return operation;
  }
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("origin") || "";
    const allowed = (env.APP_ORIGIN || "").split(",").map(x => x.trim()).filter(Boolean);
    if (origin && !allowed.includes(origin)) return json({ error: "origin_not_allowed" }, 403);
    const cors = corsHeaders(origin, env);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    try {
      const url = new URL(request.url);
      let response;
      const authHeader = request.headers.get("authorization") || "";
      const bearer = authHeader.startsWith("Bearer ") ? authHeader.slice(7) : "";
      const claims = readSessionClaims(bearer);
      const coordinatorId = env.SYNC_WRITE_COORDINATOR.idFromName("global");
      const coordinator = env.SYNC_WRITE_COORDINATOR.get(coordinatorId);
      const internalSession = async (action, payload) => coordinator.fetch(new Request("https://internal/_internal/session/" + action, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload)
      }));
      if (url.pathname === "/auth/logout" && request.method === "POST") {
        if (claims?.sid && await verifySessionToken(bearer, env.SESSION_SIGNING_SECRET)) await internalSession("revoke", { sid: claims.sid });
        response = json({ ok: true });
      } else if (url.pathname === "/auth/devices" && request.method === "GET") {
        if (!claims || !(await verifySessionToken(bearer, env.SESSION_SIGNING_SECRET))) response = json({ error: "unauthorized" }, 401);
        else {
          const active = claims.sid ? await internalSession("check", { sid: claims.sid }) : null;
          if (active && !(await active.json()).active) response = json({ error: "session_revoked" }, 401);
          else {
          const result = await internalSession("list", { currentSid: claims.sid || null });
          const data = await result.json();
          response = json({ devices: data.sessions || [], currentSid: claims.sid || null });
          }
        }
      } else if (url.pathname === "/auth/devices/revoke" && request.method === "POST") {
        if (!claims || !(await verifySessionToken(bearer, env.SESSION_SIGNING_SECRET))) response = json({ error: "unauthorized" }, 401);
        else {
          const active = claims.sid ? await internalSession("check", { sid: claims.sid }) : null;
          if (active && !(await active.json()).active) response = json({ error: "session_revoked" }, 401);
          else {
            const body = await request.json().catch(() => ({}));
            if (!body.sid || body.sid === claims.sid) response = json({ error: "invalid_device_session" }, 400);
            else { await internalSession("revoke", { sid: body.sid }); response = json({ ok: true }); }
          }
        }
      } else if (url.pathname.startsWith("/v1/") && claims?.sid) {
        const check = await internalSession("check", { sid: claims.sid });
        const state = await check.json();
        if (!state.active) response = json({ error: "session_revoked" }, 401);
      }
      if (response === undefined && ((request.method === "POST" && url.pathname === "/v1/events") ||
          (request.method === "POST" && url.pathname === "/v1/state") ||
          (request.method === "POST" && url.pathname === "/auth/login"))) {
        const id = env.SYNC_WRITE_COORDINATOR.idFromName("global");
        const coordinator = env.SYNC_WRITE_COORDINATOR.get(id);
        if (url.pathname === "/auth/login") {
          const ip = request.headers.get("cf-connecting-ip") || "unknown";
          const headers = { "x-login-ip": ip };
          const check = await coordinator.fetch(new Request("https://internal/_internal/login/check", { method: "POST", headers }));
          if (check.status === 429) {
            response = check;
          } else {
            response = await handle(request, env);
            if (response.status === 200) {
              const loginData = await response.clone().json().catch(() => ({}));
              const session = readSessionClaims(loginData.token);
              if (session?.sid) {
                const registered = await coordinator.fetch(new Request("https://internal/_internal/session/register", {
                  method: "POST", headers: { "content-type": "application/json" },
                  body: JSON.stringify({ sid: session.sid, deviceId: session.deviceId, deviceName: session.deviceName,
                    createdAt: new Date(session.iat * 1000).toISOString(), expiresAt: new Date(session.exp * 1000).toISOString() })
                }));
                if (!registered.ok) response = json({ error: "session_registration_failed" }, 503);
              }
            }
            await coordinator.fetch(new Request("https://internal/_internal/login/result", {
              method: "POST",
              headers: { ...headers, "content-type": "application/json" },
              body: JSON.stringify({ success: response.status === 200 })
            }));
          }
        } else {
          response = await coordinator.fetch(request);
        }
      } else if (response === undefined) {
        response = await handle(request, env);
      }
      const headers = new Headers(response.headers);
      Object.entries(cors).forEach(([k, v]) => headers.set(k, v));
      return new Response(response.body, { status: response.status, headers });
    } catch (error) {
      // Keep internal API details and secrets out of client responses.
      return json({ error: "internal_error", code: error.code || "upstream_error" }, error.status || 500, cors);
    }
  }
};
