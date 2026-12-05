import { validateNormalizedEvidence } from "./event-evidence-validation.mjs";
import { appendIntegrityLedger, verifyIntegrityLedger } from "./event-integrity-ledger.mjs";

/**
 * SQLite-backed Cloudflare Durable Object storage adapter.
 *
 * This module deliberately depends only on the DurableObjectStorage surface:
 *   storage.sql.exec(query, ...bindings)
 *   storage.transactionSync(callback)
 *
 * It contains no Worker entrypoint, binding name, secret, network receiver,
 * or deployment configuration. Local tests use a compatibility harness backed
 * by node:sqlite; that validates adapter logic, not Cloudflare's hosted runtime.
 */
export class DurableObjectEventStore {
  constructor(storage, { tokenFactory = () => globalThis.crypto.randomUUID(), initialize = true } = {}) {
    if (!storage?.sql || typeof storage.transactionSync !== "function") {
      throw new TypeError("SQLite-backed DurableObjectStorage is required");
    }
    this.storage = storage;
    this.sql = storage.sql;
    this.tokenFactory = tokenFactory;
    if (initialize) {
      this.storage.transactionSync(() => {
        const hadInboxTable = this.rows("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'inbox_events'").length > 0;
        const legacyEventCount = hadInboxTable ? this.rows("SELECT COUNT(*) AS count FROM inbox_events")[0].count : 0;
        this.sql.exec(`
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
        this.sql.exec(
          "INSERT OR IGNORE INTO event_integrity_meta(id, baseline_state, created_at) VALUES (1, ?, ?)",
          legacyEventCount > 0 ? "unanchored" : "fresh", new Date().toISOString()
        );
        if (legacyEventCount > 0 && this.rows("SELECT COUNT(*) AS count FROM event_integrity_ledger")[0].count === 0) {
          this.sql.exec("UPDATE event_integrity_meta SET baseline_state = 'unanchored' WHERE id = 1");
        }
        const columns = this.rows("PRAGMA table_info(coordinator_tasks)");
        if (!columns.some((column) => column.name === "lease_token")) {
          this.sql.exec("ALTER TABLE coordinator_tasks ADD COLUMN lease_token TEXT");
        }
      });
    }
  }

  rows(query, ...bindings) {
    return this.sql.exec(query, ...bindings).toArray();
  }

  appendIntegrity(kind, occurredAt, table, row) {
    const meta = this.rows("SELECT baseline_state FROM event_integrity_meta WHERE id = 1")[0];
    if (meta?.baseline_state === "unanchored") throw new Error("legacy evidence baseline is unanchored; checkpointed migration is required");
    return appendIntegrityLedger({
      getRecords: () => this.rows("SELECT sequence, kind, occurred_at, payload_json, previous_hash, record_hash FROM event_integrity_ledger ORDER BY sequence").map((row) => ({
        sequence: row.sequence, kind: row.kind, occurredAt: row.occurred_at,
        payload: JSON.parse(row.payload_json), previousHash: row.previous_hash, recordHash: row.record_hash
      })),
      insert: (record) => this.sql.exec(
        "INSERT INTO event_integrity_ledger(sequence, kind, occurred_at, payload_json, previous_hash, record_hash) VALUES (?, ?, ?, ?, ?, ?)",
        record.sequence, record.kind, record.occurredAt, JSON.stringify(record.payload), record.previousHash, record.recordHash
      )
    }, kind, occurredAt, table, row);
  }

  acceptVerifiedEvent(event, rawBodySha256, receivedAt = new Date().toISOString()) {
    if (!validateNormalizedEvidence(event, rawBodySha256, receivedAt)) {
      return { status: "rejected", reason: "event_or_digest_invalid" };
    }
    const digest = rawBodySha256.toLowerCase();
    return this.storage.transactionSync(() => {
      const existing = this.rows(
        "SELECT delivery_id, run_key FROM inbox_events WHERE delivery_id = ? OR run_key = ?",
        event.deliveryId, event.runKey
      )[0];
      if (existing) {
        return {
          status: "duplicate",
          reason: existing.delivery_id === event.deliveryId ? "delivery_replayed" : "workflow_attempt_already_seen"
        };
      }
      this.sql.exec(
        `INSERT INTO inbox_events(delivery_id, run_key, repository, head_sha, raw_body_sha256, event_json, received_at)
         VALUES (?, ?, ?, ?, ?, ?, ?)`,
        event.deliveryId, event.runKey, event.repository, event.headSha, digest, JSON.stringify(event), receivedAt
      );
      const inserted = this.rows("SELECT id FROM inbox_events WHERE delivery_id = ?", event.deliveryId)[0];
      if (!inserted) throw new Error("event receipt insert was not observable inside transaction");
      const eventRow = this.rows("SELECT * FROM inbox_events WHERE id = ?", inserted.id)[0];
      this.appendIntegrity("event.received", receivedAt, "inbox_events", eventRow);
      this.sql.exec(
        "INSERT INTO event_transitions(event_id, state, detail_json, occurred_at) VALUES (?, 'received', '{}', ?)",
        inserted.id, receivedAt
      );
      const transitionRow = this.rows("SELECT * FROM event_transitions WHERE event_id = ? ORDER BY id DESC LIMIT 1", inserted.id)[0];
      this.appendIntegrity("event.transition", receivedAt, "event_transitions", transitionRow);
      return { status: "accepted", eventId: inserted.id, rawBodySha256: digest };
    });
  }

  enqueuePending(now = new Date().toISOString()) {
    return this.storage.transactionSync(() => {
      const pending = this.rows(`
        SELECT e.id, e.run_key, e.event_json
        FROM inbox_events e LEFT JOIN coordinator_tasks t ON t.event_id = e.id
        WHERE t.event_id IS NULL ORDER BY e.id
      `);
      for (const row of pending) {
        const event = JSON.parse(row.event_json);
        const taskId = `ci-review:${row.run_key}`;
        const recommendation = event.outcome === "ci_success"
          ? "verify_required_checks_and_review_diff"
          : "inspect_failed_job_logs_and_classify_failure";
        this.sql.exec(
          "INSERT INTO coordinator_tasks(task_id, event_id, recommendation, status, created_at, updated_at) VALUES (?, ?, ?, 'queued', ?, ?)",
          taskId, row.id, recommendation, now, now
        );
        this.sql.exec(
          "INSERT INTO task_transitions(task_id, from_status, to_status, actor, detail_json, occurred_at) VALUES (?, NULL, 'queued', 'coordinator', '{}', ?)",
          taskId, now
        );
        const transitionRow = this.rows("SELECT * FROM task_transitions WHERE task_id = ? ORDER BY id DESC LIMIT 1", taskId)[0];
        this.appendIntegrity("task.transition", now, "task_transitions", transitionRow);
      }
      return { enqueued: pending.length };
    });
  }

  claimNext(workerId, { now = new Date().toISOString(), leaseMs = 30_000 } = {}) {
    if (typeof workerId !== "string" || !workerId.trim() || !Number.isSafeInteger(leaseMs) || leaseMs < 1) {
      throw new Error("workerId and positive leaseMs are required");
    }
    const nowMs = Date.parse(now);
    if (!Number.isFinite(nowMs)) throw new Error("now must be a valid ISO timestamp");
    const nowIso = new Date(nowMs).toISOString();
    const leaseUntil = new Date(nowMs + leaseMs).toISOString();
    return this.storage.transactionSync(() => {
      const task = this.rows(`
        SELECT * FROM coordinator_tasks
        WHERE status = 'queued' OR (status = 'claimed' AND lease_until <= ?)
        ORDER BY created_at, task_id LIMIT 1
      `, nowIso)[0];
      if (!task) return null;
      const leaseToken = this.tokenFactory();
      const nextAttempt = task.attempts + 1;
      this.sql.exec(`
        UPDATE coordinator_tasks
        SET status = 'claimed', lease_owner = ?, lease_token = ?, lease_until = ?, attempts = ?, updated_at = ?
        WHERE task_id = ?
      `, workerId, leaseToken, leaseUntil, nextAttempt, nowIso, task.task_id);
      this.sql.exec(
        "INSERT INTO task_transitions(task_id, from_status, to_status, actor, detail_json, occurred_at) VALUES (?, ?, 'claimed', ?, ?, ?)",
        task.task_id, task.status, workerId, JSON.stringify({ leaseUntil, attempt: nextAttempt }), nowIso
      );
      const transitionRow = this.rows("SELECT * FROM task_transitions WHERE task_id = ? ORDER BY id DESC LIMIT 1", task.task_id)[0];
      this.appendIntegrity("task.transition", nowIso, "task_transitions", transitionRow);
      return {
        ...task, status: "claimed", lease_owner: workerId,
        lease_token: leaseToken, lease_until: leaseUntil, attempts: nextAttempt
      };
    });
  }

  markReviewRequired(taskId, workerId, leaseToken, now = new Date().toISOString()) {
    const nowMs = Date.parse(now);
    if (!Number.isFinite(nowMs)) throw new Error("now must be a valid ISO timestamp");
    const nowIso = new Date(nowMs).toISOString();
    return this.storage.transactionSync(() => {
      const task = this.rows("SELECT * FROM coordinator_tasks WHERE task_id = ?", taskId)[0];
      if (!task || task.status !== "claimed" || task.lease_owner !== workerId ||
          task.lease_token !== leaseToken || !task.lease_until || Date.parse(task.lease_until) <= nowMs) {
        return { status: "blocked", reason: "claim_not_owned" };
      }
      this.sql.exec(
        "UPDATE coordinator_tasks SET status = 'review_required', lease_owner = NULL, lease_token = NULL, lease_until = NULL, updated_at = ? WHERE task_id = ?",
        nowIso, taskId
      );
      this.sql.exec(
        "INSERT INTO task_transitions(task_id, from_status, to_status, actor, detail_json, occurred_at) VALUES (?, 'claimed', 'review_required', ?, '{}', ?)",
        taskId, workerId, nowIso
      );
      const transitionRow = this.rows("SELECT * FROM task_transitions WHERE task_id = ? ORDER BY id DESC LIMIT 1", taskId)[0];
      this.appendIntegrity("task.transition", nowIso, "task_transitions", transitionRow);
      return { status: "review_required", taskId };
    });
  }

  snapshot() {
    return {
      events: this.rows("SELECT * FROM inbox_events ORDER BY id"),
      eventTransitions: this.rows("SELECT * FROM event_transitions ORDER BY id"),
      tasks: this.rows("SELECT * FROM coordinator_tasks ORDER BY created_at, task_id"),
      taskTransitions: this.rows("SELECT * FROM task_transitions ORDER BY id"),
      integrityLedger: this.rows("SELECT * FROM event_integrity_ledger ORDER BY sequence"),
      integrityMeta: this.rows("SELECT baseline_state FROM event_integrity_meta WHERE id = 1")[0]
    };
  }

  verifyIntegrity() { return verifyIntegrityLedger(this.snapshot()); }
}
