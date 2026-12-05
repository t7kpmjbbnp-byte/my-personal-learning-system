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
        CREATE TABLE IF NOT EXISTS consumed_verification_nonces(
          issuer TEXT NOT NULL, audience TEXT NOT NULL, nonce TEXT NOT NULL,
          project_id TEXT NOT NULL REFERENCES projects, task_id TEXT NOT NULL REFERENCES tasks,
          attempt_id TEXT NOT NULL REFERENCES task_attempts, decision_digest TEXT NOT NULL,
          consumed_at REAL NOT NULL,
          PRIMARY KEY(issuer, audience, nonce));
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
        if execution_policy == "QUORUM" and (not isinstance(quorum_required, int) or isinstance(quorum_required, bool) or quorum_required < 1):
            raise OrchestrationError("QUORUM requires quorum_required >= 1")
        if execution_policy != "QUORUM" and quorum_required is not None:
            raise OrchestrationError("quorum_required is only valid for QUORUM")
        if (not isinstance(criteria, list) or not criteria
                or any(not isinstance(c, dict) or not isinstance(c.get("criterion_id"), str)
                       or not c["criterion_id"].strip() for c in criteria)):
            raise OrchestrationError("acceptance criteria must be a non-empty list with criterion_id")
        criterion_ids = [c["criterion_id"] for c in criteria]
        if len(criterion_ids) != len(set(criterion_ids)):
            raise OrchestrationError("acceptance criterion IDs must be unique")
        if not isinstance(max_attempts, int) or isinstance(max_attempts, bool) or max_attempts < 1:
            raise OrchestrationError("max_attempts must be an integer >= 1")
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
        last_number = self.db.execute(
            "SELECT COALESCE(MAX(attempt_number),0) FROM task_attempts WHERE task_id=?",
            (task["task_id"],)).fetchone()[0]
        next_number = last_number + 1
        if next_number > task["max_attempts"]:
            raise OrchestrationError("retry limit reached")
        attempt_id = "att_" + uuid.uuid4().hex
        now = time.time()
        self.db.execute("INSERT INTO task_attempts VALUES(?,?,?,?,?,?)",
                        (attempt_id, task["task_id"], next_number, "DISPATCHING", now, now))
        self.db.execute("UPDATE tasks SET active_attempt_id=?,status='DISPATCHING',updated_at=? WHERE task_id=?",
                        (attempt_id, now, task["task_id"]))
        self._event(project_id, "attempt", attempt_id, "ATTEMPT_CREATED", {"attempt_number": next_number})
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
        if not isinstance(envelope.get("evidence_id"), str) or not envelope["evidence_id"].strip():
            raise OrchestrationError("evidence_id must be a non-empty string")
        provenance = envelope.get("provenance")
        signature = envelope.get("signature")
        capability_digest = provenance.get("capability_context_digest") if isinstance(provenance, dict) else None
        if (not isinstance(provenance, dict) or not isinstance(provenance.get("runtime_id"), str)
                or not provenance["runtime_id"].strip()
                or not isinstance(capability_digest, str) or len(capability_digest) != 71
                or not capability_digest.startswith("sha256:")
                or any(ch not in "0123456789abcdef" for ch in capability_digest[7:])
                or not isinstance(envelope.get("resource_versions"), list)):
            raise OrchestrationError("evidence provenance or resource versions are incomplete")
        resource_ids = []
        for resource in envelope["resource_versions"]:
            if (not isinstance(resource, dict)
                    or not isinstance(resource.get("resource_id"), str) or not resource["resource_id"].strip()
                    or not isinstance(resource.get("version"), str) or not resource["version"].strip()):
                raise OrchestrationError("each resource version must bind a resource_id and version")
            resource_ids.append(resource["resource_id"])
        if len(resource_ids) != len(set(resource_ids)):
            raise OrchestrationError("resource_versions contains duplicate resource_id values")
        if (not isinstance(signature, dict)
                or not all(isinstance(signature.get(k), str) and signature[k].strip()
                           for k in ("algorithm", "key_id", "value"))):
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
        """Run untrusted callbacks outside write transactions, then compare-and-swap."""
        if (not callable(signature_verifier) or not callable(acceptance_evaluator)
                or not isinstance(verifier_identity, str) or not verifier_identity.strip()):
            raise OrchestrationError("independent signature verifier and acceptance evaluator are required")
        with self.tx():
            task_row = self._task(project_id, task_id)
            attempt_id = task_row["active_attempt_id"]
            if task_row["status"] != "COLLECTING" or not attempt_id:
                raise OrchestrationError("task is not ready for verification")
            task = dict(task_row)
            workers = [dict(r) for r in self.db.execute(
                "SELECT * FROM workers WHERE project_id=? AND attempt_id=? ORDER BY worker_id",
                (project_id, attempt_id))]
            if not workers:
                raise OrchestrationError("attempt has no workers")
            if not all(w["status"] in WORKER_TERMINAL for w in workers):
                raise OrchestrationError("verification waits until every dispatched worker is terminal")
            evidence_rows = [dict(r) for r in self.db.execute(
                "SELECT * FROM evidence_artifacts WHERE project_id=? AND attempt_id=? ORDER BY evidence_id",
                (project_id, attempt_id))]
            snapshot_digest = digest_json({"task": task, "workers": workers, "evidence": evidence_rows})

        evidence, evidence_statuses = [], {}
        for row in evidence_rows:
            envelope = json.loads(row["envelope_json"])
            try:
                valid = signature_verifier(json.loads(canonical_json(envelope))) is True
            except Exception as exc:
                raise OrchestrationError("signature verifier raised; verification failed closed") from exc
            evidence_statuses[row["evidence_id"]] = "SIGNATURE_VALID" if valid else "REJECTED_SIGNATURE"
            if valid:
                evidence.append({"evidence_id": row["evidence_id"], "envelope": envelope})
        criteria = json.loads(task["acceptance_criteria_json"])
        try:
            evaluation = acceptance_evaluator(json.loads(canonical_json(task)),
                                              json.loads(canonical_json(workers)),
                                              json.loads(canonical_json(evidence)))
        except Exception as exc:
            raise OrchestrationError("acceptance evaluator raised; verification failed closed") from exc
        if not isinstance(evaluation, dict):
            raise OrchestrationError("acceptance evaluator returned malformed result")
        valid_ids = {e["evidence_id"] for e in evidence}
        evidence_by_worker = {}
        for item in evidence:
            evidence_by_worker.setdefault(item["envelope"]["worker_id"], set()).add(item["evidence_id"])

        def validate_results(results, allowed_ids, allow_empty=False):
            expected = [c["criterion_id"] for c in criteria]
            if not isinstance(results, list) or len(results) != len(expected):
                return None
            if any(not isinstance(r, dict) for r in results):
                return None
            ids = [r.get("criterion_id") for r in results]
            if (any(not isinstance(value, str) or not value for value in ids)
                    or len(ids) != len(set(ids)) or set(ids) != set(expected)):
                return None
            normalized = []
            for result in results:
                if not isinstance(result, dict) or result.get("outcome") not in {"PASS", "FAIL", "INCOMPLETE"}:
                    return None
                refs = result.get("evidence_ids")
                if (not isinstance(refs, list)
                        or any(not isinstance(ref, str) or not ref for ref in refs)
                        or len(refs) != len(set(refs))):
                    return None
                if result["outcome"] == "PASS" and not refs:
                    return None
                if not refs and not allow_empty:
                    return None
                if not set(refs).issubset(allowed_ids):
                    return None
                normalized.append({"criterion_id": result["criterion_id"],
                                   "outcome": result["outcome"], "evidence_ids": refs})
            return normalized

        result_rows, policy = [], task["execution_policy"]
        if policy == "ALL_REQUIRED":
            if any(w["status"] != "SUBMITTED" for w in workers):
                decision, reasons = "REJECTED", ["ALL_REQUIRED_WORKER_NOT_SUBMITTED"]
            elif any(not evidence_by_worker.get(w["worker_id"]) for w in workers):
                decision, reasons = "INCOMPLETE", ["ALL_REQUIRED_EVIDENCE_NOT_VERIFIED"]
            else:
                normalized = validate_results(evaluation.get("criteria_results"), valid_ids)
                if normalized is None:
                    decision, reasons = "INCOMPLETE", ["CRITERIA_RESULT_SET_INCOMPLETE_OR_UNBOUND"]
                elif any(r["outcome"] == "FAIL" for r in normalized):
                    decision, reasons = "REJECTED", ["ACCEPTANCE_CRITERION_FAILED"]
                elif any(r["outcome"] == "INCOMPLETE" for r in normalized):
                    decision, reasons = "INCOMPLETE", ["ACCEPTANCE_EVIDENCE_INCOMPLETE"]
                else:
                    decision, reasons = "ACCEPTED", []
                result_rows.extend((None, r) for r in (normalized or []))
        else:
            worker_results = evaluation.get("worker_results")
            expected_workers = {w["worker_id"] for w in workers}
            supplied = [r.get("worker_id") for r in worker_results if isinstance(r, dict)] if isinstance(worker_results, list) else []
            if (not isinstance(worker_results, list) or any(not isinstance(r, dict) for r in worker_results)
                    or any(not isinstance(wid, str) or not wid for wid in supplied)
                    or len(supplied) != len(set(supplied)) or set(supplied) != expected_workers):
                decision, reasons = "INCOMPLETE", ["WORKER_RESULT_SET_INCOMPLETE_OR_UNBOUND"]
            else:
                accepted_workers = 0
                for wr in worker_results:
                    wid = wr["worker_id"]
                    normalized = validate_results(wr.get("criteria_results"),
                                                   evidence_by_worker.get(wid, set()), allow_empty=True)
                    if normalized is None:
                        decision, reasons = "INCOMPLETE", ["WORKER_CRITERIA_RESULT_INVALID"]
                        result_rows = []
                        break
                    if all(r["outcome"] == "PASS" for r in normalized):
                        accepted_workers += 1
                    result_rows.extend((wid, r) for r in normalized)
                else:
                    required = 1 if policy == "ANY_ACCEPTED" else task["quorum_required"]
                    decision = "ACCEPTED" if accepted_workers >= required else "REJECTED"
                    reasons = [] if decision == "ACCEPTED" else (
                        ["NO_WORKER_MET_ALL_CRITERIA"] if policy == "ANY_ACCEPTED" else ["QUORUM_NOT_REACHED"])

        with self.tx():
            current_task = dict(self._task(project_id, task_id))
            if current_task["status"] != "COLLECTING" or current_task["active_attempt_id"] != attempt_id:
                raise OrchestrationError("task changed during verification; retry with a fresh snapshot")
            current_workers = [dict(r) for r in self.db.execute(
                "SELECT * FROM workers WHERE project_id=? AND attempt_id=? ORDER BY worker_id",
                (project_id, attempt_id))]
            current_evidence = [dict(r) for r in self.db.execute(
                "SELECT * FROM evidence_artifacts WHERE project_id=? AND attempt_id=? ORDER BY evidence_id",
                (project_id, attempt_id))]
            if digest_json({"task": current_task, "workers": current_workers,
                            "evidence": current_evidence}) != snapshot_digest:
                raise OrchestrationError("verification snapshot changed; decision not committed")
            for evidence_id, status in evidence_statuses.items():
                self.db.execute("UPDATE evidence_artifacts SET verification_status=? WHERE evidence_id=?",
                                (status, evidence_id))
            verification_id = "ver_" + uuid.uuid4().hex
            now = time.time()
            self.db.execute("INSERT INTO verification_runs VALUES(?,?,?,?,?,?,?)",
                            (verification_id, task_id, attempt_id, decision, verifier_identity.strip(),
                             canonical_json(reasons), now))
            for _worker_id, result in result_rows:
                self.db.execute("INSERT INTO verification_results VALUES(?,?,?,?,?)",
                                ("vr_" + uuid.uuid4().hex, verification_id, result["criterion_id"],
                                 result["outcome"], canonical_json(result["evidence_ids"])))
            final_status = "COMPLETED" if decision == "ACCEPTED" else (
                "FAILED" if decision == "REJECTED" else "INCOMPLETE")
            self.db.execute("UPDATE tasks SET status=?,updated_at=? WHERE task_id=?",
                            (final_status, now, task_id))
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
            last_number = self.db.execute(
                "SELECT COALESCE(MAX(attempt_number),0) FROM task_attempts WHERE task_id=?",
                (task_id,)).fetchone()[0]
            if last_number >= task["max_attempts"]:
                raise OrchestrationError("retry limit reached")
            self.db.execute("UPDATE tasks SET status='PENDING',active_attempt_id=NULL,updated_at=? WHERE task_id=?",
                            (time.time(), task_id))
            self._event(project_id, "task", task_id, "TASK_RETRY_QUEUED", {"previous_attempt_count": last_number})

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
