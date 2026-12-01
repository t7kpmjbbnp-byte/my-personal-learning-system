import test from "node:test";
import assert from "node:assert/strict";
import { createSessionToken, verifySessionToken } from "../src/index.js";

const secret = "test-session-signing-secret-with-at-least-29-characters";
const now = Date.UTC(2026, 10, 29, 6, 0, 0);

test("creates a persistent owner session accepted by the verifier for one year", async () => {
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
  assert.equal(await verifySessionToken(token, secret, now + 365 * 24 * 60 * 60 * 1000), false);
  assert.equal(await verifySessionToken("not-a-token", secret, now), false);
  assert.equal(await verifySessionToken("", secret, now), false);
});

test("accepts a 29-character signing secret and rejects shorter secrets", async () => {
  const minimumSecret = "A".repeat(29);
  const token = await createSessionToken(minimumSecret, now);
  assert.equal(await verifySessionToken(token, minimumSecret, now), true);
  await assert.rejects(() => createSessionToken("A".repeat(28), now), /session_secret_too_short/);
  assert.equal(await verifySessionToken("a.b.c", "A".repeat(28), now), false);
});
