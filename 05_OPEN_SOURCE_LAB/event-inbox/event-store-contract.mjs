/**
 * Provider-neutral Event Store conformance suite.
 *
 * Any adapter can run this suite by supplying:
 *   registerEventStoreContractTests({ test, assert, createStore, createDatabasePath })
 * The adapter must implement acceptVerifiedEvent, enqueuePending, claimNext,
 * markReviewRequired, snapshot and close with the semantics documented in
 * event-store-contract.md. Tests use only the public contract.
 */
export function registerEventStoreContractTests({ test, assert, createStore, createDatabasePath }) {
  const event = {
    schemaVersion: 1,
    deliveryId: "12345678-1234-4234-8234-123456789abc",
    runKey: "owner/repo:987654:1",
    repository: "owner/repo",
    workflowName: "Synthetic workflow",
    runId: 987654,
    runAttempt: 1,
    conclusion: "success",
    headSha: "b".repeat(40),
    runUrl: "https://github.com/owner/repo/actions/runs/987654",
    outcome: "ci_success"
  };
  const digest = "c".repeat(64);

  test("contract: accepts verified evidence and deduplicates delivery and run identity", (t) => {
    const store = createStore(createDatabasePath(t));
    t.after(() => store.close());
    assert.equal(store.acceptVerifiedEvent(event, digest, "2026-12-05T05:00:00.000Z").status, "accepted");
    assert.equal(store.acceptVerifiedEvent(event, digest, "2026-12-05T05:00:01.000Z").reason, "delivery_replayed");
    const secondDelivery = { ...event, deliveryId: "22345678-1234-4234-8234-123456789abc" };
    assert.equal(store.acceptVerifiedEvent(secondDelivery, digest, "2026-12-05T05:00:02.000Z").reason, "workflow_attempt_already_seen");
    const snapshot = store.snapshot();
    assert.equal(snapshot.events.length, 1);
    assert.equal(snapshot.events[0].raw_body_sha256, digest);
    assert.deepEqual(store.verifyIntegrity().valid, true);
  });

  test("contract: rejects malformed evidence digests and event identities", (t) => {
    const store = createStore(createDatabasePath(t));
    t.after(() => store.close());
    assert.deepEqual(store.acceptVerifiedEvent(event, "not-a-digest"), {
      status: "rejected", reason: "event_or_digest_invalid"
    });
    assert.deepEqual(store.acceptVerifiedEvent({ ...event, headSha: "bad" }, digest), {
      status: "rejected", reason: "event_or_digest_invalid"
    });
  });

  test("contract: restores accepted events and enqueues work idempotently after restart", (t) => {
    const filename = createDatabasePath(t);
    const first = createStore(filename);
    assert.equal(first.acceptVerifiedEvent(event, digest, "2026-12-05T05:00:00.000Z").status, "accepted");
    first.close();

    const restarted = createStore(filename);
    t.after(() => restarted.close());
    assert.deepEqual(restarted.enqueuePending("2026-12-05T05:00:01.000Z"), { enqueued: 1 });
    assert.deepEqual(restarted.enqueuePending("2026-12-05T05:00:02.000Z"), { enqueued: 0 });
    assert.equal(restarted.snapshot().tasks.length, 1);
    assert.equal(restarted.snapshot().tasks[0].status, "queued");
    assert.equal(restarted.verifyIntegrity().valid, true);
  });

  test("contract: only the current unexpired lease token can complete review handoff", (t) => {
    const store = createStore(createDatabasePath(t));
    t.after(() => store.close());
    assert.equal(store.acceptVerifiedEvent(event, digest, "2026-12-05T05:00:00.000Z").status, "accepted");
    store.enqueuePending("2026-12-05T05:00:00.000Z");
    const first = store.claimNext("worker-A", { now: "2026-12-05T05:00:01.000Z", leaseMs: 100 });
    assert.ok(first?.lease_token);
    assert.deepEqual(
      store.markReviewRequired(first.task_id, "worker-A", first.lease_token, "2026-12-05T05:00:01.101Z"),
      { status: "blocked", reason: "claim_not_owned" }
    );
    const second = store.claimNext("worker-B", { now: "2026-12-05T05:00:02.000Z", leaseMs: 100 });
    assert.ok(second?.lease_token);
    assert.notEqual(second.lease_token, first.lease_token);
    assert.deepEqual(
      store.markReviewRequired(second.task_id, "worker-A", second.lease_token, "2026-12-05T05:00:02.010Z"),
      { status: "blocked", reason: "claim_not_owned" }
    );
    assert.deepEqual(
      store.markReviewRequired(second.task_id, "worker-B", second.lease_token, "2026-12-05T05:00:02.020Z"),
      { status: "review_required", taskId: second.task_id }
    );
    assert.equal(store.verifyIntegrity().valid, true);
  });
}
