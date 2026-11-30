import test from "node:test";
import assert from "node:assert/strict";
import worker, { createSessionToken, SyncWriteCoordinator } from "../src/index.js";

const SECRET = "test-session-signing-secret-with-at-least-32-characters";
const ORIGIN = "https://t7kpmjbbnp-byte.github.io";

function makeEnv() {
  const env = {
    APP_ORIGIN: ORIGIN,
    NOTION_TOKEN: "not-a-real-token",
    OWNER_LOGIN_PASSWORD: "test-owner-password",
    SESSION_SIGNING_SECRET: SECRET,
    TOPIC_STATE_SOURCE_ID: "state-source",
    EVENT_LOG_SOURCE_ID: "event-source",
    QUESTION_BANK_SOURCE_ID: "question-source"
  };
  const coordinator = new SyncWriteCoordinator({}, env);
  const stub = { fetch: request => coordinator.fetch(request) };
  env.SYNC_WRITE_COORDINATOR = { idFromName: () => "global", get: () => stub };
  return env;
}

function notionResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json" }
  });
}

function questionPage(answer = "B", status = "Tam trich xuat") {
  return {
    id: "notion-page-1",
    properties: {
      "Ma cau": { title: [{ plain_text: "NOICOSO-2025-M01-Q01" }] },
      "Cau hoi OCR": { rich_text: [{ plain_text: "Câu hỏi kiểm tra API?" }] },
      "Lua chon OCR": { rich_text: [{ plain_text: "A. Phương án A; B. Phương án B; C. Phương án C; D. Phương án D" }] },
      "Dap an ma 01 OCR": { select: { name: answer } },
      "Chuyen khoa": { select: { name: "Ho hap" } },
      "Chu de": { rich_text: [{ plain_text: "Chủ đề kiểm thử" }] },
      "Trang de": { number: 1 },
      "Trang thai OCR": { select: { name: status } },
      "Nang luc": { multi_select: [{ name: "Nho kien thuc" }] }
    }
  };
}

test("question bank read hides answer keys and returns only OCR-approved questions", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  let queryBody;
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (request, init = {}) => {
    const url = new URL(request.url || request);
    queryBody = JSON.parse(init.body);
    return notionResponse({ results: [questionPage()], has_more: false, next_cursor: null });
  };
  t.after(() => { globalThis.fetch = originalFetch; });

  const response = await worker.fetch(new Request("https://worker.test/v1/question-bank", {
    headers: { origin: ORIGIN, authorization: "Bearer " + token }
  }), env);
  assert.equal(response.status, 200);
  assert.deepEqual(queryBody.filter, { property: "Trang thai OCR", select: { equals: "Tam trich xuat" } });
  const body = await response.json();
  assert.equal(body.questions.length, 1);
  assert.equal(body.questions[0].id, "NOICOSO-2025-M01-Q01");
  assert.deepEqual(body.questions[0].options.map(option => option.key), ["A", "B", "C", "D"]);
  assert.equal(body.questions[0].reviewRequired, false);
  assert.equal(body.answerKeysIncluded, false);
  assert.equal(JSON.stringify(body).includes('"correctOption"'), false);
  assert.equal(JSON.stringify(body).includes('"Dap an ma 01 OCR"'), false);
});

test("answer is revealed only after a valid submission and never changes progress", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => notionResponse({ results: [questionPage("B")] });
  t.after(() => { globalThis.fetch = originalFetch; });

  const response = await worker.fetch(new Request("https://worker.test/v1/question-bank/answer", {
    method: "POST",
    headers: { origin: ORIGIN, authorization: "Bearer " + token, "content-type": "application/json" },
    body: JSON.stringify({ questionId: "NOICOSO-2025-M01-Q01", selectedOption: "B" })
  }), env);
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), {
    questionId: "NOICOSO-2025-M01-Q01",
    selectedOption: "B",
    correctOption: "B",
    isCorrect: true,
    progressChanged: false
  });
});

test("answer evaluation is blocked for OCR-review questions", async t => {
  const env = makeEnv();
  const token = await createSessionToken(SECRET);
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => notionResponse({ results: [questionPage("B", "Can ra lai")] });
  t.after(() => { globalThis.fetch = originalFetch; });

  const response = await worker.fetch(new Request("https://worker.test/v1/question-bank/answer", {
    method: "POST",
    headers: { origin: ORIGIN, authorization: "Bearer " + token, "content-type": "application/json" },
    body: JSON.stringify({ questionId: "NOICOSO-2025-M01-Q01", selectedOption: "B" })
  }), env);
  assert.equal(response.status, 409);
  assert.equal((await response.json()).error, "answer_not_available_for_practice");
});

test("question bank endpoint requires an owner session", async t => {
  const env = makeEnv();
  let notionCalls = 0;
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => { notionCalls++; return notionResponse({ results: [] }); };
  t.after(() => { globalThis.fetch = originalFetch; });

  const response = await worker.fetch(new Request("https://worker.test/v1/question-bank"), env);
  assert.equal(response.status, 401);
  assert.equal(notionCalls, 0);
});
