"""SÁCH TRỜI Orchestrator v2 reference implementation.

A local-only SQLite prototype. JCode integration and production cryptographic
verification are deliberately injected boundaries, not simulated as trusted.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from typing import Callable, Any

TASK_TERMINAL = {"COMPLETED", "FAILED", "CANCELLED", "BLOCKED"}
WORKER_TERMINAL = {"SUBMITTED", "FAILED", "STOPPED", "TIMED_OUT"}
EXECUTION_POLICIES = {"ALL_REQUIRED", "ANY_ACCEPTED", "QUORUM"}
DECISIONS = {"ACCEPTED", "REJECTED", "INCOMPLETE"}


class OrchestrationError(RuntimeError):
    pass


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest_json(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


class OrchestratorV2:
    """Task -> Attempt -> Workers -> Evidence -> independent Verification."""

    def __init__(self, path: str):
        self.db = sqlite3.connect(str(path), isolation_level=None, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS projects(
          project_id TEXT PRIMARY KEY, created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS tasks(
          task_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
          name TEXT NOT NULL, status TEXT NOT NULL, priority TEXT NOT NULL,
          max_attempts INTEGER NOT NULL, active_attempt_id TEXT,
          execution_policy TEXT NOT NULL, quorum_required INTEGER,
          acceptance_criteria_json TEXT NOT NULL,
          created_at REAL NOT NULL, updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS task_attempts(
          attempt_id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks,
          attempt_number INTEGER NOT NULL, status TEXT NOT NULL,
          created_at REAL NOT NULL, updated_at REAL NOT NULL,
          UNIQUE(task_id, attempt_number));
        CREATE TABLE IF NOT EXISTS workers(
          worker_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
          task_id TEXT NOT NULL REFERENCES tasks, attempt_id TEXT NOT NULL REFERENCES task_attempts,
          session_id TEXT NOT NULL UNIQUE, coordinator_session_id TEXT NOT NULL,
          status TEXT NOT NULL, request_digest TEXT NOT NULL,
          created_at REAL NOT NULL, updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS evidence_artifacts(
          evidence_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
          task_id TEXT NOT NULL REFERENCES tasks, attempt_id TEXT NOT NULL REFERENCES task_attempts,
          worker_id TEXT NOT NULL REFERENCES workers, artifact_digest TEXT NOT NULL,
          envelope_json TEXT NOT NULL, verification_status TEXT NOT NULL,
          created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS verification_runs(
          verification_id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks,
          attempt_id TEXT NOT NULL REFERENCES task_attempts, decision TEXT NOT NULL,
          verifier_identity TEXT NOT NULL, reason_codes_json TEXT NOT NULL,
          created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS verification_results(
          result_id TEXT PRIMARY KEY, verification_id TEXT NOT NULL REFERENCES verification_runs,
          criterion_id TEXT NOT NULL, outcome TEXT NOT NULL, evidence_ids_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS task_dependencies(
          task_id TEXT NOT NULL REFERENCES tasks, depends_on TEXT NOT NULL REFERENCES tasks,
          PRIMARY KEY(task_id, depends_on), CHECK(task_id <> depends_on));
        CREATE TABLE IF NOT EXISTS wait_barriers(
          dependency_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
          attempt_id TEXT NOT NULL REFERENCES task_attempts, coordinator_session_id TEXT NOT NULL,
          worker_ids_json TEXT NOT NULL, mode TEXT NOT NULL, deadline REAL NOT NULL,
          status TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS idempotency_keys(
          project_id TEXT NOT NULL REFERENCES projects, idempotency_key TEXT NOT NULL,
          request_digest TEXT NOT NULL, worker_id TEXT NOT NULL REFERENCES workers,
          PRIMARY KEY(project_id, idempotency_key));
        CREATE TABLE IF NOT EXISTS events(
          event_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL REFERENCES projects,
          entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, event_type TEXT NOT NULL,
          payload_json TEXT NOT NULL, created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS legacy_records(
          source_table TEXT NOT NULL, record_key TEXT NOT NULL, payload_json TEXT NOT NULL,
          PRIMARY KEY(source_table, record_key));
        CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
          BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
        CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
          BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
        """)

    def close(self):
        self.db.close()

    @contextmanager
    def tx(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def _event(self, project, kind, entity, event, payload=None):
        self.db.execute(
            "INSERT INTO events(project_id,entity_type,entity_id,event_type,payload_json,created_at) VALUES(?,?,?,?,?,?)",
            (project, kind, entity, event, canonical_json(payload or {}), time.time()))

    def create_project(self, project_id):
        with self.tx():
            self.db.execute("INSERT INTO projects VALUES(?,?)", (project_id, time.time()))
            self._event(project_id, "project", project_id, "PROJECT_CREATED")

    def create_task(self, project_id, task_id, name, criteria,
                    execution_policy="ALL_REQUIRED", quorum_required=None, max_attempts=3):
        if execution_policy not in EXECUTION_POLICIES:
            raise OrchestrationError("unsupported execution policy")
        if execution_policy == "QUORUM" and (not isinstance(quorum_required, int) or quorum_required < 1):
            raise OrchestrationError("QUORUM requires quorum_required >= 1")
        if execution_policy != "QUORUM" and quorum_required is not None:
            raise OrchestrationError("quorum_required is only valid for QUORUM")
        if not isinstance(criteria, list) or not criteria or any(not isinstance(c, dict) or not c.get("criterion_id") for c in criteria):
            raise OrchestrationError("acceptance criteria must be a non-empty list with criterion_id")
        if max_attempts < 1:
            raise OrchestrationError("max_attempts must be >= 1")
        with self.tx():
            now = time.time()
            self.db.execute(
                "INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (task_id, project_id, name, "PENDING", "normal", max_attempts, None,
                 execution_policy, quorum_required, canonical_json(criteria), now, now))
            self._event(project_id, "task", task_id, "TASK_CREATED")

    def _task(self, project_id, task_id):
        row = self.db.execute("SELECT * FROM tasks WHERE task_id=? AND project_id=?", (task_id, project_id)).fetchone()
        if row is None:
            raise OrchestrationError("unknown task in project")
        return row

    def _worker(self, project_id, worker_id):
        row = self.db.execute("SELECT * FROM workers WHERE worker_id=? AND project_id=?", (worker_id, project_id)).fetchone()
        if row is None:
            raise OrchestrationError("unknown worker in project")
        return row

    def _new_attempt(self, project_id, task):
        count = self.db.execute("SELECT COUNT(*) FROM task_attempts WHERE task_id=?", (task["task_id"],)).fetchone()[0]
        if count >= task["max_attempts"]:
            raise OrchestrationError("retry limit reached")
        attempt_id = "att_" + uuid.uuid4().hex
        now = time.time()
        self.db.execute("INSERT INTO task_attempts VALUES(?,?,?,?,?,?)",
                        (attempt_id, task["task_id"], count + 1, "DISPATCHING", now, now))
        self.db.execute("UPDATE tasks SET active_attempt_id=?,status='DISPATCHING',updated_at=? WHERE task_id=?",
                        (attempt_id, now, task["task_id"]))
        self._event(project_id, "attempt", attempt_id, "ATTEMPT_CREATED", {"attempt_number": count + 1})
        return attempt_id

    def add_dependency(self, project_id, task_id, parent_task_id):
        with self.tx():
            self._task(project_id, task_id)
            self._task(project_id, parent_task_id)
            if task_id == parent_task_id:
                raise OrchestrationError("task cannot depend on itself")
            rows = self.db.execute("""
                WITH RECURSIVE reach(id) AS (
                  SELECT depends_on FROM task_dependencies WHERE task_id=?
                  UNION SELECT d.depends_on FROM task_dependencies d JOIN reach r ON d.task_id=r.id
                ) SELECT id FROM reach
            """, (parent_task_id,)).fetchall()
            if any(row["id"] == task_id for row in rows):
                raise OrchestrationError("dependency cycle rejected")
            self.db.execute("INSERT INTO task_dependencies VALUES(?,?)", (task_id, parent_task_id))
            self._event(project_id, "task", task_id, "DEPENDENCY_ADDED", {"depends_on": parent_task_id})

    def dependencies_ready(self, project_id, task_id):
        self._task(project_id, task_id)
        deps = self.db.execute("""
            SELECT parent.status FROM task_dependencies d
            JOIN tasks parent ON parent.task_id=d.depends_on
            WHERE d.task_id=? AND parent.project_id=?
        """, (task_id, project_id)).fetchall()
        return all(row["status"] == "COMPLETED" for row in deps)

    def spawn(self, project_id, task_id, worker_id, session_id, coordinator_session_id,
              idempotency_key, request):
        if not all(isinstance(x, str) and x.strip() for x in
                   (worker_id, session_id, coordinator_session_id, idempotency_key)):
            raise OrchestrationError("worker, session, coordinator and idempotency IDs are required")
        request_digest = digest_json({"task_id": task_id, "session_id": session_id,
                                      "coordinator_session_id": coordinator_session_id, "request": request})
        with self.tx():
            old = self.db.execute(
                "SELECT request_digest,worker_id FROM idempotency_keys WHERE project_id=? AND idempotency_key=?",
                (project_id, idempotency_key)).fetchone()
            if old:
                if old["request_digest"] != request_digest:
                    raise OrchestrationError("idempotency key reused with different request")
                return old["worker_id"]
            task = self._task(project_id, task_id)
            if task["status"] in TASK_TERMINAL:
                raise OrchestrationError("task is terminal; create a new task instead")
            attempt_id = task["active_attempt_id"]
            if attempt_id is None:
                if task["status"] != "PENDING":
                    raise OrchestrationError("task has no active attempt")
                if not self.dependencies_ready(project_id, task_id):
                    raise OrchestrationError("task dependencies are not complete")
                attempt_id = self._new_attempt(project_id, task)
            elif task["status"] not in {"DISPATCHING", "RUNNING"}:
                raise OrchestrationError("task cannot accept another worker in its current state")
            now = time.time()
            self.db.execute(
                "INSERT INTO workers VALUES(?,?,?,?,?,?,?,?,?,?)",
                (worker_id, project_id, task_id, attempt_id, session_id, coordinator_session_id,
                 "QUEUED", request_digest, now, now))
            self.db.execute("INSERT INTO idempotency_keys VALUES(?,?,?,?)",
                            (project_id, idempotency_key, request_digest, worker_id))
            self._event(project_id, "worker", worker_id, "WORKER_QUEUED",
                        {"task_id": task_id, "attempt_id": attempt_id, "session_id": session_id})
            return worker_id

    def start(self, project_id, worker_id):
        with self.tx():
            worker = self._worker(project_id, worker_id)
            if worker["status"] != "QUEUED":
                raise OrchestrationError("worker is not QUEUED")
            now = time.time()
            self.db.execute("UPDATE workers SET status='RUNNING',updated_at=? WHERE worker_id=?", (now, worker_id))
            task = self._task(project_id, worker["task_id"])
            if task["status"] in {"DISPATCHING", "RUNNING"}:
                new_status = "RUNNING"
                self.db.execute("UPDATE tasks SET status=?,updated_at=? WHERE task_id=?", (new_status, now, task["task_id"]))
                self.db.execute("UPDATE task_attempts SET status='RUNNING',updated_at=? WHERE attempt_id=?", (now, worker["attempt_id"]))
            else:
                raise OrchestrationError("task cannot start a worker in its current state")
            self._event(project_id, "worker", worker_id, "WORKER_STARTED")

    def submit_evidence(self, project_id, worker_id, envelope, artifact_payload):
        required = {"schema_version", "evidence_id", "project_id", "task_id", "attempt_id",
                    "worker_id", "worker_session_id", "artifact", "provenance", "resource_versions", "signature"}
        if not isinstance(envelope, dict) or not required.issubset(envelope):
            raise OrchestrationError("evidence envelope is incomplete")
        if envelope.get("schema_version") != "1.0":
            raise OrchestrationError("unsupported evidence envelope version")
        provenance = envelope.get("provenance")
        signature = envelope.get("signature")
        if (not isinstance(provenance, dict) or not provenance.get("runtime_id")
                or not provenance.get("capability_context_digest")
                or not isinstance(envelope.get("resource_versions"), list)):
            raise OrchestrationError("evidence provenance or resource versions are incomplete")
        if (not isinstance(signature, dict)
                or not all(signature.get(k) for k in ("algorithm", "key_id", "value"))):
            raise OrchestrationError("evidence signature metadata is incomplete")
        artifact = envelope["artifact"]
        if not isinstance(artifact, dict) or artifact.get("content_digest") != digest_json(artifact_payload):
            raise OrchestrationError("artifact digest mismatch")
        with self.tx():
            worker = self._worker(project_id, worker_id)
            expected = {"project_id": project_id, "task_id": worker["task_id"],
                        "attempt_id": worker["attempt_id"], "worker_id": worker_id,
                        "worker_session_id": worker["session_id"]}
            if any(envelope.get(k) != v for k, v in expected.items()):
                raise OrchestrationError("evidence binding mismatch")
            if worker["status"] not in {"RUNNING", "SUBMITTED"}:
                raise OrchestrationError("worker is not active for evidence submission")
            if self.db.execute("SELECT 1 FROM evidence_artifacts WHERE evidence_id=?", (envelope["evidence_id"],)).fetchone():
                raise OrchestrationError("duplicate evidence_id")
            now = time.time()
            self.db.execute(
                "INSERT INTO evidence_artifacts VALUES(?,?,?,?,?,?,?,?,?)",
                (envelope["evidence_id"], project_id, worker["task_id"], worker["attempt_id"],
                 worker_id, artifact["content_digest"], canonical_json(envelope), "PENDING_SIGNATURE", now))
            self.db.execute("UPDATE workers SET status='SUBMITTED',updated_at=? WHERE worker_id=?", (now, worker_id))
            self.db.execute("UPDATE tasks SET status='COLLECTING',updated_at=? WHERE task_id=?", (now, worker["task_id"]))
            self.db.execute("UPDATE task_attempts SET status='COLLECTING',updated_at=? WHERE attempt_id=?", (now, worker["attempt_id"]))
            self._event(project_id, "evidence", envelope["evidence_id"], "EVIDENCE_SUBMITTED",
                        {"worker_id": worker_id, "attempt_id": worker["attempt_id"]})

    def timeout_worker(self, project_id, worker_id, reason_code="WORKER_TIMEOUT"):
        with self.tx():
            worker = self._worker(project_id, worker_id)
            if worker["status"] not in {"QUEUED", "RUNNING"}:
                raise OrchestrationError("worker is not active")
            now = time.time()
            self.db.execute("UPDATE workers SET status='TIMED_OUT',updated_at=? WHERE worker_id=?", (now, worker_id))
            self._event(project_id, "worker", worker_id, "WORKER_TIMED_OUT", {"reason_code": reason_code})
            remaining = self.db.execute(
                "SELECT COUNT(*) FROM workers WHERE attempt_id=? AND status NOT IN ('SUBMITTED','FAILED','STOPPED','TIMED_OUT')",
                (worker["attempt_id"],)).fetchone()[0]
            if remaining == 0:
                self.db.execute("UPDATE tasks SET status='COLLECTING',updated_at=? WHERE task_id=?",
                                (now, worker["task_id"]))
                self.db.execute("UPDATE task_attempts SET status='COLLECTING',updated_at=? WHERE attempt_id=?",
                                (now, worker["attempt_id"]))

    def fail_worker(self, project_id, worker_id, reason_code):
        with self.tx():
            worker = self._worker(project_id, worker_id)
            if worker["status"] not in {"QUEUED", "RUNNING"}:
                raise OrchestrationError("worker is not active")
            now = time.time()
            self.db.execute("UPDATE workers SET status='FAILED',updated_at=? WHERE worker_id=?", (now, worker_id))
            self._event(project_id, "worker", worker_id, "WORKER_FAILED", {"reason_code": reason_code})
            remaining = self.db.execute(
                "SELECT COUNT(*) FROM workers WHERE attempt_id=? AND status NOT IN ('SUBMITTED','FAILED','STOPPED','TIMED_OUT')",
                (worker["attempt_id"],)).fetchone()[0]
            if remaining == 0:
                self.db.execute("UPDATE tasks SET status='COLLECTING',updated_at=? WHERE task_id=?",
                                (now, worker["task_id"]))
                self.db.execute("UPDATE task_attempts SET status='COLLECTING',updated_at=? WHERE attempt_id=?",
                                (now, worker["attempt_id"]))

    def register_wait(self, project_id, attempt_id, coordinator_session_id, worker_ids,
                      dependency_id, timeout=3600, mode="all"):
        if not worker_ids or len(worker_ids) != len(set(worker_ids)) or mode not in {"all", "any"} or timeout <= 0:
            raise OrchestrationError("invalid wait request")
        with self.tx():
            rows = [self._worker(project_id, wid) for wid in worker_ids]
            if any(w["attempt_id"] != attempt_id or w["coordinator_session_id"] != coordinator_session_id for w in rows):
                raise OrchestrationError("wait contains foreign attempt or coordinator worker")
            now = time.time()
            self.db.execute("INSERT INTO wait_barriers VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (dependency_id, project_id, attempt_id, coordinator_session_id,
                             canonical_json(worker_ids), mode, now + timeout, "PENDING", now, now))
            self._event(project_id, "wait", dependency_id, "WAIT_REGISTERED", {"worker_ids": worker_ids, "mode": mode})

    def poll_wait(self, project_id, dependency_id, now=None):
        with self.tx():
            row = self.db.execute("SELECT * FROM wait_barriers WHERE dependency_id=? AND project_id=?",
                                  (dependency_id, project_id)).fetchone()
            if row is None:
                raise OrchestrationError("unknown wait dependency")
            if row["status"] != "PENDING":
                return row["status"]
            statuses = [self._worker(project_id, wid)["status"] for wid in json.loads(row["worker_ids_json"])]
            terminal = {"SUBMITTED", "FAILED", "STOPPED", "TIMED_OUT"}
            done = all(s in terminal for s in statuses) if row["mode"] == "all" else any(s in terminal for s in statuses)
            now = time.time() if now is None else now
            status = "WAIT_COMPLETED" if done else ("WAIT_TIMED_OUT" if now >= row["deadline"] else "PENDING")
            if status != "PENDING":
                self.db.execute("UPDATE wait_barriers SET status=?,updated_at=? WHERE dependency_id=?",
                                (status, now, dependency_id))
                self._event(project_id, "wait", dependency_id, status)
            return status

    def verify_attempt(self, project_id, task_id, signature_verifier: Callable[[dict], bool],
                       acceptance_evaluator: Callable[[dict, list, list], dict], verifier_identity: str):
        if not callable(signature_verifier) or not callable(acceptance_evaluator) or not verifier_identity:
            raise OrchestrationError("independent signature verifier and acceptance evaluator are required")
        with self.tx():
            task = self._task(project_id, task_id)
            attempt_id = task["active_attempt_id"]
            if task["status"] != "COLLECTING" or not attempt_id:
                raise OrchestrationError("task is not ready for verification")
            workers = [dict(r) for r in self.db.execute("SELECT * FROM workers WHERE attempt_id=?", (attempt_id,))]
            if not workers:
                raise OrchestrationError("attempt has no workers")
            policy = task["execution_policy"]
            submitted = sum(w["status"] == "SUBMITTED" for w in workers)
            terminal = all(w["status"] in WORKER_TERMINAL for w in workers)
            if not terminal:
                raise OrchestrationError("verification waits until every dispatched worker is terminal")
            evidence_rows = self.db.execute("SELECT * FROM evidence_artifacts WHERE attempt_id=?", (attempt_id,)).fetchall()
            evidence = []
            for row in evidence_rows:
                envelope = json.loads(row["envelope_json"])
                if not signature_verifier(envelope):
                    self.db.execute("UPDATE evidence_artifacts SET verification_status='REJECTED_SIGNATURE' WHERE evidence_id=?",
                                    (row["evidence_id"],))
                    continue
                self.db.execute("UPDATE evidence_artifacts SET verification_status='SIGNATURE_VALID' WHERE evidence_id=?",
                                (row["evidence_id"],))
                evidence.append({"evidence_id": row["evidence_id"], "envelope": envelope})
            criteria = json.loads(task["acceptance_criteria_json"])
            evaluation = acceptance_evaluator(dict(task), workers, evidence)
            if not isinstance(evaluation, dict) or not isinstance(evaluation.get("criteria_results"), list):
                raise OrchestrationError("acceptance evaluator returned malformed result")
            results = evaluation["criteria_results"]
            expected_ids = [c["criterion_id"] for c in criteria]
            result_ids = [r.get("criterion_id") for r in results if isinstance(r, dict)]
            verified_evidence_ids = {item["evidence_id"] for item in evidence}
            malformed = (
                len(results) != len(criteria)
                or len(result_ids) != len(set(result_ids))
                or set(result_ids) != set(expected_ids)
                or any(not isinstance(r, dict) or r.get("outcome") not in {"PASS", "FAIL", "INCOMPLETE"}
                       or not isinstance(r.get("evidence_ids", []), list)
                       or not r.get("evidence_ids")
                       or not set(r.get("evidence_ids", [])).issubset(verified_evidence_ids)
                       for r in results)
            )
            outcomes = {r.get("outcome") for r in results if isinstance(r, dict)}
            valid_worker_ids = {item["envelope"]["worker_id"] for item in evidence}
            if malformed:
                decision = "INCOMPLETE"
                reasons = ["CRITERIA_RESULT_SET_INCOMPLETE_OR_UNBOUND"]
            elif policy == "ANY_ACCEPTED" and not valid_worker_ids:
                decision, reasons = "INCOMPLETE", ["NO_VALID_WORKER_EVIDENCE"]
            elif policy == "QUORUM" and len(valid_worker_ids) < task["quorum_required"]:
                decision, reasons = "INCOMPLETE", ["QUORUM_NOT_REACHED"]
            elif "FAIL" in outcomes:
                decision, reasons = "REJECTED", ["ACCEPTANCE_CRITERION_FAILED"]
            elif "INCOMPLETE" in outcomes:
                decision, reasons = "INCOMPLETE", ["ACCEPTANCE_EVIDENCE_INCOMPLETE"]
            else:
                decision, reasons = "ACCEPTED", []
            if policy == "ALL_REQUIRED" and any(w["status"] != "SUBMITTED" for w in workers):
                decision, reasons = "REJECTED", ["ALL_REQUIRED_WORKER_NOT_SUBMITTED"]
            if policy == "QUORUM" and submitted < task["quorum_required"]:
                decision, reasons = "INCOMPLETE", ["QUORUM_NOT_REACHED"]
            verification_id = "ver_" + uuid.uuid4().hex
            now = time.time()
            self.db.execute("INSERT INTO verification_runs VALUES(?,?,?,?,?,?,?)",
                            (verification_id, task_id, attempt_id, decision, verifier_identity,
                             canonical_json(reasons), now))
            for result in results:
                if isinstance(result, dict) and result.get("criterion_id") and result.get("outcome"):
                    self.db.execute("INSERT INTO verification_results VALUES(?,?,?,?,?)",
                                    ("vr_" + uuid.uuid4().hex, verification_id, result["criterion_id"],
                                     result["outcome"], canonical_json(result.get("evidence_ids", []))))
            final_status = "COMPLETED" if decision == "ACCEPTED" else ("FAILED" if decision == "REJECTED" else "INCOMPLETE")
            self.db.execute("UPDATE tasks SET status=?,updated_at=? WHERE task_id=?", (final_status, now, task_id))
            self.db.execute("UPDATE task_attempts SET status=?,updated_at=? WHERE attempt_id=?",
                            (final_status, now, attempt_id))
            self._event(project_id, "verification", verification_id, "VERIFICATION_" + decision,
                        {"task_id": task_id, "attempt_id": attempt_id, "reason_codes": reasons})
            return {"verification_id": verification_id, "decision": decision, "reason_codes": reasons}

    def retry(self, project_id, task_id):
        with self.tx():
            task = self._task(project_id, task_id)
            if task["status"] not in {"FAILED", "INCOMPLETE"}:
                raise OrchestrationError("only FAILED or INCOMPLETE tasks can retry")
            count = self.db.execute("SELECT COUNT(*) FROM task_attempts WHERE task_id=?", (task_id,)).fetchone()[0]
            if count >= task["max_attempts"]:
                raise OrchestrationError("retry limit reached")
            self.db.execute("UPDATE tasks SET status='PENDING',active_attempt_id=NULL,updated_at=? WHERE task_id=?",
                            (time.time(), task_id))
            self._event(project_id, "task", task_id, "TASK_RETRY_QUEUED", {"previous_attempt_count": count})

    def stop_worker(self, project_id, worker_id):
        with self.tx():
            worker = self._worker(project_id, worker_id)
            if worker["status"] in WORKER_TERMINAL:
                return
            now = time.time()
            self.db.execute("UPDATE workers SET status='STOPPED',updated_at=? WHERE worker_id=?", (now, worker_id))
            self._event(project_id, "worker", worker_id, "WORKER_STOPPED")
            # Stopping one worker never marks the Task successful. When the
            # whole dispatched set is terminal, move to collection/verification.
            remaining = self.db.execute(
                "SELECT COUNT(*) FROM workers WHERE attempt_id=? AND status NOT IN ('SUBMITTED','FAILED','STOPPED','TIMED_OUT')",
                (worker["attempt_id"],)).fetchone()[0]
            if remaining == 0:
                self.db.execute("UPDATE tasks SET status='COLLECTING',updated_at=? WHERE task_id=?",
                                (now, worker["task_id"]))
                self.db.execute("UPDATE task_attempts SET status='COLLECTING',updated_at=? WHERE attempt_id=?",
                                (now, worker["attempt_id"]))

    def task(self, project_id, task_id):
        return dict(self._task(project_id, task_id))

    def workers_for_attempt(self, project_id, task_id):
        task = self._task(project_id, task_id)
        if not task["active_attempt_id"]:
            return []
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM workers WHERE project_id=? AND attempt_id=? ORDER BY created_at,worker_id",
            (project_id, task["active_attempt_id"]))]

    def event_count(self, project_id):
        return self.db.execute("SELECT COUNT(*) FROM events WHERE project_id=?", (project_id,)).fetchone()[0]
