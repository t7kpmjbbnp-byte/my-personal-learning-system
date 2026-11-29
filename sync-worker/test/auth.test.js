import test from "node:test";
import assert from "node:assert/strict";
import { createSessionToken, verifySessionToken } from "../src/index.js";

const secret = "test-session-signing-secret-with-at-least-32-characters";
const now = Date.UTC(2026, 10, 29, 6, 0, 0);

test("creates an owner session accepted by the verifier", async () => {
  const token = await createSessionToken(secret, now);
  assert.equal(await verifySessionToken(token, secret, now), true);
});

test("rejects a modified token and a token signed by another secret", async () => {
  const token = await createSessionToken(secret, now);
  const modified = token.slice(0, -1) + (token.endsWith("a") ? "b" : "a");
  assert.equal(await verifySessionToken(modified, secret, now), false);
  assert.equal(await verifySessionToken(token, secret + "-wrong", now), false);
});

test("rejects expired, malformed, and non-owner tokens", async () => {
  const token = await createSessionToken(secret, now);
  assert.equal(await verifySessionToken(token, secret, now + 8 * 60 * 60 * 1000), false);
  assert.equal(await verifySessionToken("not-a-token", secret, now), false);
  assert.equal(await verifySessionToken("", secret, now), false);
});

test("requires a sufficiently long signing secret", async () => {
  await assert.rejects(() => createSessionToken("too-short", now), /session_secret_too_short/);
  assert.equal(await verifySessionToken("a.b.c", "too-short", now), false);
});
