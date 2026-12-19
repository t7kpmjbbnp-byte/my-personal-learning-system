import { createHash, randomUUID } from "node:crypto";
import { DatabaseSync } from "node:sqlite";
import { validateNormalizedEvidence } from "./event-evidence-validation.mjs";
import { appendIntegrityLedger, verifyIntegrityLedger } from "./event-integrity-ledger.mjs";

const TASK_REVIEW = "review_required";

export class SqliteEventStore {
  constructor(filename, { initialize = true } = {}) {
    this.db = new DatabaseSync(filename);
    this.db.exec("PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;");
    if (initialize) {
      const hadInboxTable = Boolean(this.db.prepare("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'inbox_events'").get());
      const legacyEventCount = hadInboxTable ? this.db.prepare("SELECT COUNT(*) AS count FROM inbox_events").get().count : 0;
      this.db.exec(`
      CREATE TABLE IF NOT EXISTS inbox_events (
        id INTEGER PRIMARY KEY,
        delivery_id TEXT NOT NULL UNIQUE,
        run_key TEXT NOT NULL UNIQUE,
        repository TEXT NOT NULL,
        head_sha TEXT NOT NULL,
        raw_body_sha256 TEXT NOT NULL,
        event_json TEXT NOT NULL,
        received_at TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS event_integrity_meta (
        id INTEGER PRIMARY KEY CHECK(id = 1),
        baseline_state TEXT NOT NULL CHECK(baseline_state IN ('fresh','unanchored','anchored')),
        created_at TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS event_integrity_ledger (
        sequence INTEGER PRIMARY KEY,
        kind TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        previous_hash TEXT NOT NULL,
        record_hash TEXT NOT NULL UNIQUE
      );
      CREATE TRIGGER IF NOT EXISTS event_integrity_ledger_no_update
        BEFORE UPDATE ON event_integrity_ledger BEGIN SELECT RAISE(ABORT, 'event_integrity_ledger is append-only'); END;
      CREATE TRIGGER IF NOT EXISTS event_integrity_ledger_no_delete
        BEFORE DELETE ON event_integrity_ledger BEGIN SELECT RAISE(ABORT, 'event_integrity_ledger is append-only'); END;
      CREATE TABLE IF NOT EXISTS event_transitions (
        id INTEGER PRIMARY KEY,
        event_id INTEGER NOT NULL REFERENCES inbox_events(id),
        state TEXT NOT NULL,
        detail_json TEXT NOT NULL,
        occurred_at TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS coordinator_tasks (
        task_id TEXT PRIMARY KEY,
        event_id INTEGER NOT NULL UNIQUE REFERENCES inbox_events(id),
        recommendation TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('queued','claimed','review_required','completed','blocked')),
        lease_owner TEXT,
        lease_token TEXT,
        lease_until TEXT,
        attempts INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS task_transitions (
        id INTEGER PRIMARY KEY,
        task_id TEXT NOT NULL REFERENCES coordinator_tasks(task_id),
        from_status TEXT,
        to_status TEXT NOT NULL,
        actor TEXT,
        detail_json TEXT NOT NULL,
        occurred_at TEXT NOT NULL
      );
      CREATE INDEX IF NOT EXISTS idx_tasks_recovery ON coordinator_tasks(status, lease_until, created_at);
      CREATE TRIGGER IF NOT EXISTS inbox_events_no_update
        BEFORE UPDATE ON inbox_events BEGIN SELECT RAISE(ABORT, 'inbox_events is append-only'); END;
      CREATE TRIGGER IF NOT EXISTS inbox_events_no_delete
        BEFORE DELETE ON inbox_events BEGIN SELECT RAISE(ABORT, 'inbox_events is append-only'); END;
      CREATE TRIGGER IF NOT EXISTS event_transitions_no_update
        BEFORE UPDATE ON event_transitions BEGIN SELECT RAISE(ABORT, 'event_transitions is append-only'); END;
      CREATE TRIGGER IF NOT EXISTS event_transitions_no_delete
        BEFORE DELETE ON event_transitions BEGIN SELECT RAISE(ABORT, 'event_transitions is append-only'); END;
      CREATE TRIGGER IF NOT EXISTS task_transitions_no_update
        BEFORE UPDATE ON task_transitions BEGIN SELECT RAISE(ABORT, 'task_transitions is append-only'); END;
      CREATE TRIGGER IF NOT EXISTS task_transitions_no_delete
        BEFORE DELETE ON task_transitions BEGIN SELECT RAISE(ABORT, 'task_transitions is append-only'); END;
    `);
      this.db.prepare("INSERT OR IGNORE INTO event_integrity_meta(id, baseline_state, created_at) VALUES (1, ?, ?)")
        .run(legacyEventCount > 0 ? "unanchored" : "fresh", new Date().toISOString());
      if (legacyEventCount > 0 && this.db.prepare("SELECT COUNT(*) AS count FROM event_integrity_ledger").get().count === 0) {
        this.db.prepare("UPDATE event_integrity_meta SET baseline_state = 'unanchored' WHERE id = 1").run();
      }
      const taskColumns = this.db.prepare("PRAGMA table_info(coordinator_tasks)").all();
      if (!taskColumns.some((column) => column.name === "lease_token")) {
        this.db.exec("ALTER TABLE coordinator_tasks ADD COLUMN lease_token TEXT");
      }
    }
  }

  appendIntegrity(kind, occurredAt, table, row) {
    const meta = this.db.prepare("SELECT baseline_state FROM event_integrity_meta WHERE id = 1").get();
    if (meta?.baseline_state === "unanchored") throw new Error("legacy evidence baseline is unanchored; checkpointed migration is required");
    return appendIntegrityLedger({
      getRecords: () => this.db.prepare("SELECT sequence, kind, occurred_at, payload_json, previous_hash, record_hash FROM event_integrity_ledger ORDER BY sequence").all().map((row) => ({
        sequence: row.sequence, kind: row.kind, occurredAt: row.occurred_at,
        payload: JSON.parse(row.payload_json), previousHash: row.previous_hash, recordHash: row.record_hash
      })),
      insert: (record) => this.db.prepare(
        "INSERT INTO event_integrity_ledger(sequence, kind, occurred_at, payload_json, previous_hash, record_hash) VALUES (?, ?, ?, ?, ?, ?)"
      ).run(record.sequence, record.kind, record.occurredAt, JSON.stringify(record.payload), record.previousHash, record.recordHash)
    }, kind, occurredAt, table, row);
  }

  // Convenience helper for local tests. Live receivers should pass the digest
  // of the exact raw request bytes through acceptVerifiedEvent().
  accept(event, rawBody, receivedAt = new Date().toISOString()) {
    if (typeof rawBody !== "string" || rawBody.length === 0) {
      return { status: "rejected", reason: "event_or_raw_body_invalid" };
    }
    const digest = createHash("sha256").update(rawBody).digest("hex");
    return this.acceptVerifiedEvent(event, digest, receivedAt);
  }

  // Provider-neutral contract: the receiver verifies the signature and supplies
  // only normalized evidence plus the SHA-256 digest; no raw body or secret.
  acceptVerifiedEvent(event, rawBodySha256, receivedAt = new Date().toISOString()) {
    if (!validateNormalizedEvidence(event, rawBodySha256, receivedAt)) {
      return { status: "rejected", reason: "event_or_digest_invalid" };
    }
    const digest = rawBodySha256.toLowerCase();
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const existing = this.db.prepare(
        "SELECT delivery_id, run_key FROM inbox_events WHERE delivery_id = ? OR run_key = ?"
      ).get(event.deliveryId, event.runKey);
      if (existing) {
        this.db.exec("COMMIT");
        return { status: "duplicate", reason: existing.delivery_id === event.deliveryId ? "delivery_replayed" : "workflow_attempt_already_seen" };
      }
      const result = this.db.prepare(`
        INSERT INTO inbox_events(delivery_id, run_key, repository, head_sha, raw_body_sha256, event_json, received_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
      `).run(event.deliveryId, event.runKey, event.repository, event.headSha, digest, JSON.stringify(event), receivedAt);
      const eventRow = this.db.prepare("SELECT * FROM inbox_events WHERE id = ?").get(Number(result.lastInsertRowid));
      this.appendIntegrity("event.received", receivedAt, "inbox_events", eventRow);
      const transitionResult = this.db.prepare(`
        INSERT INTO event_transitions(event_id, state, detail_json, occurred_at)
        VALUES (?, 'received', '{}', ?)
      `).run(Number(result.lastInsertRowid), receivedAt);
      const transitionRow = this.db.prepare("SELECT * FROM event_transitions WHERE id = ?").get(Number(transitionResult.lastInsertRowid));
      this.appendIntegrity("event.transition", receivedAt, "event_transitions", transitionRow);
      this.db.exec("COMMIT");
      return { status: "accepted", eventId: Number(result.lastInsertRowid), rawBodySha256: digest };
    } catch (error) {
      this.db.exec("ROLLBACK");
      if (String(error?.message || "").includes("UNIQUE constraint failed")) {
        return { status: "duplicate", reason: "concurrent_duplicate" };
      }
      throw error;
    }
  }

  enqueuePending(now = new Date().toISOString()) {
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const pending = this.db.prepare(`
        SELECT e.id, e.run_key, e.event_json
        FROM inbox_events e LEFT JOIN coordinator_tasks t ON t.event_id = e.id
        WHERE t.event_id IS NULL ORDER BY e.id
      `).all();
      const insertTask = this.db.prepare(`
        INSERT INTO coordinator_tasks(task_id, event_id, recommendation, status, created_at, updated_at)
        VALUES (?, ?, ?, 'queued', ?, ?)
      `);
      const transition = this.db.prepare(`
        INSERT INTO task_transitions(task_id, from_status, to_status, actor, detail_json, occurred_at)
        VALUES (?, NULL, 'queued', 'coordinator', '{}', ?)
      `);
      for (const row of pending) {
        const event = JSON.parse(row.event_json);
        const taskId = `ci-review:${row.run_key}`;
        const recommendation = event.outcome === "ci_success"
          ? "verify_required_checks_and_review_diff"
          : "inspect_failed_job_logs_and_classify_failure";
        insertTask.run(taskId, row.id, recommendation, now, now);
        const transitionResult = transition.run(taskId, now);
        const transitionRow = this.db.prepare("SELECT * FROM task_transitions WHERE id = ?").get(Number(transitionResult.lastInsertRowid));
        this.appendIntegrity("task.transition", now, "task_transitions", transitionRow);
      }
      this.db.exec("COMMIT");
      return { enqueued: pending.length };
    } catch (error) {
      this.db.exec("ROLLBACK");
      throw error;
    }
  }

  claimNext(workerId, { now = new Date().toISOString(), leaseMs = 30_000 } = {}) {
    if (typeof workerId !== "string" || !workerId.trim() || !Number.isSafeInteger(leaseMs) || leaseMs < 1) {
      throw new Error("workerId and positive leaseMs are required");
    }
    const nowMs = Date.parse(now);
    if (!Number.isFinite(nowMs)) throw new Error("now must be a valid ISO timestamp");
    const nowIso = new Date(nowMs).toISOString();
    const leaseUntil = new Date(nowMs + leaseMs).toISOString();
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const task = this.db.prepare(`
        SELECT * FROM coordinator_tasks
        WHERE status = 'queued' OR (status = 'claimed' AND lease_until <= ?)
        ORDER BY created_at, task_id LIMIT 1
      `).get(nowIso);
      if (!task) {
        this.db.exec("COMMIT");
        return null;
      }
      const fromStatus = task.status;
      const leaseToken = randomUUID();
      this.db.prepare(`
        UPDATE coordinator_tasks
        SET status = 'claimed', lease_owner = ?, lease_token = ?, lease_until = ?, attempts = attempts + 1, updated_at = ?
        WHERE task_id = ?
      `).run(workerId, leaseToken, leaseUntil, nowIso, task.task_id);
      const transitionResult = this.db.prepare(`
        INSERT INTO task_transitions(task_id, from_status, to_status, actor, detail_json, occurred_at)
        VALUES (?, ?, 'claimed', ?, ?, ?)
      `).run(task.task_id, fromStatus, workerId, JSON.stringify({ leaseUntil, attempt: task.attempts + 1 }), nowIso);
      const transitionRow = this.db.prepare("SELECT * FROM task_transitions WHERE id = ?").get(Number(transitionResult.lastInsertRowid));
      this.appendIntegrity("task.transition", nowIso, "task_transitions", transitionRow);
      this.db.exec("COMMIT");
      return { ...task, status: "claimed", lease_owner: workerId, lease_token: leaseToken, lease_until: leaseUntil, attempts: task.attempts + 1 };
    } catch (error) {
      this.db.exec("ROLLBACK");
      throw error;
    }
  }

  markReviewRequired(taskId, workerId, leaseToken, now = new Date().toISOString()) {
    const nowMs = Date.parse(now);
    if (!Number.isFinite(nowMs)) throw new Error("now must be a valid ISO timestamp");
    const nowIso = new Date(nowMs).toISOString();
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const task = this.db.prepare("SELECT * FROM coordinator_tasks WHERE task_id = ?").get(taskId);
      if (!task || task.status !== "claimed" || task.lease_owner !== workerId || task.lease_token !== leaseToken || !task.lease_until || Date.parse(task.lease_until) <= nowMs) {
        this.db.exec("ROLLBACK");
        return { status: "blocked", reason: "claim_not_owned" };
      }
      this.db.prepare(`
        UPDATE coordinator_tasks SET status = ?, lease_owner = NULL, lease_token = NULL, lease_until = NULL, updated_at = ?
        WHERE task_id = ?
      `).run(TASK_REVIEW, nowIso, taskId);
      const transitionResult = this.db.prepare(`
        INSERT INTO task_transitions(task_id, from_status, to_status, actor, detail_json, occurred_at)
        VALUES (?, 'claimed', ?, ?, '{}', ?)
      `).run(taskId, TASK_REVIEW, workerId, nowIso);
      const transitionRow = this.db.prepare("SELECT * FROM task_transitions WHERE id = ?").get(Number(transitionResult.lastInsertRowid));
      this.appendIntegrity("task.transition", nowIso, "task_transitions", transitionRow);
      this.db.exec("COMMIT");
      return { status: TASK_REVIEW, taskId };
    } catch (error) {
      this.db.exec("ROLLBACK");
      throw error;
    }
  }

  snapshot() {
    return {
      events: this.db.prepare("SELECT * FROM inbox_events ORDER BY id").all(),
      eventTransitions: this.db.prepare("SELECT * FROM event_transitions ORDER BY id").all(),
      tasks: this.db.prepare("SELECT * FROM coordinator_tasks ORDER BY created_at, task_id").all(),
      taskTransitions: this.db.prepare("SELECT * FROM task_transitions ORDER BY id").all(),
      integrityLedger: this.db.prepare("SELECT * FROM event_integrity_ledger ORDER BY sequence").all(),
      integrityMeta: this.db.prepare("SELECT baseline_state FROM event_integrity_meta WHERE id = 1").get()
    };
  }

  verifyIntegrity() { return verifyIntegrityLedger(this.snapshot()); }

  close() { this.db.close(); }
}
