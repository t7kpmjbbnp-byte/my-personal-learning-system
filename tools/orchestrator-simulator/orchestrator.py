"""Model-independent SQLite simulator for the SÁCH TRỜI Orchestrator.

Standard-library only. It does not connect to JCode or start real workers.
"""
import json
import sqlite3
import time
from contextlib import contextmanager

ALLOWED = {
    "PENDING": {"READY", "BLOCKED", "CANCELLED"},
    "READY": {"RUNNING", "BLOCKED", "CANCELLED"},
    "RUNNING": {"WAITING", "VERIFYING", "FAILED", "CANCELLED", "BLOCKED"},
    "WAITING": {"RUNNING", "VERIFYING", "FAILED", "CANCELLED", "BLOCKED"},
    "VERIFYING": {"COMPLETED", "FAILED", "BLOCKED"},
    "COMPLETED": set(), "FAILED": {"PENDING", "CANCELLED"},
    "CANCELLED": set(), "BLOCKED": {"PENDING", "CANCELLED"},
}
WORKER_TERMINAL = {"COMPLETED", "FAILED", "STOPPED", "TIMED_OUT"}


class OrchestrationError(RuntimeError):
    pass


class Orchestrator:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS projects(
          project_id TEXT PRIMARY KEY, created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS tasks(
          task_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
          name TEXT NOT NULL, status TEXT NOT NULL, priority TEXT NOT NULL,
          attempt INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
          worker_id TEXT, result_json TEXT, evidence_json TEXT,
          created_at REAL NOT NULL, updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS workers(
          worker_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
          session_id TEXT NOT NULL UNIQUE, task_id TEXT NOT NULL REFERENCES tasks,
          status TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS task_dependencies(
          task_id TEXT NOT NULL REFERENCES tasks, depends_on TEXT NOT NULL REFERENCES tasks,
          PRIMARY KEY(task_id,depends_on), CHECK(task_id<>depends_on));
        CREATE TABLE IF NOT EXISTS waits(
          dependency_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
          coordinator_session_id TEXT NOT NULL, worker_ids_json TEXT NOT NULL,
          mode TEXT NOT NULL, deadline REAL NOT NULL, status TEXT NOT NULL,
          created_at REAL NOT NULL, updated_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS events(
          event_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL REFERENCES projects,
          entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, event_type TEXT NOT NULL,
          payload_json TEXT NOT NULL, created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS idempotency(
          project_id TEXT NOT NULL REFERENCES projects, idempotency_key TEXT NOT NULL,
          worker_id TEXT NOT NULL REFERENCES workers, PRIMARY KEY(project_id,idempotency_key));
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

    def event(self, project, kind, entity, name, payload=None):
        self.db.execute(
            "INSERT INTO events(project_id,entity_type,entity_id,event_type,payload_json,created_at) VALUES(?,?,?,?,?,?)",
            (project, kind, entity, name, json.dumps(payload or {}, sort_keys=True), time.time()))

    def create_project(self, project):
        with self.tx():
            self.db.execute("INSERT INTO projects VALUES(?,?)", (project, time.time()))
            self.event(project, "project", project, "PROJECT_CREATED")

    def create_task(self, project, task, name, priority="normal", max_attempts=3):
        if max_attempts < 1:
            raise OrchestrationError("max_attempts must be >= 1")
        with self.tx():
            if not self.db.execute("SELECT 1 FROM projects WHERE project_id=?", (project,)).fetchone():
                raise OrchestrationError("unknown project")
            now = time.time()
            self.db.execute(
                "INSERT INTO tasks(task_id,project_id,name,status,priority,attempt,max_attempts,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (task, project, name, "PENDING", priority, 0, max_attempts, now, now))
            self.event(project, "task", task, "TASK_CREATED", {"name": name})
        return self.task(project, task)

    def task_row(self, project, task):
        row = self.db.execute("SELECT * FROM tasks WHERE task_id=? AND project_id=?", (task, project)).fetchone()
        if not row:
            raise OrchestrationError("unknown task in project")
        return row

    def worker_row(self, project, worker):
        row = self.db.execute("SELECT * FROM workers WHERE worker_id=? AND project_id=?", (worker, project)).fetchone()
        if not row:
            raise OrchestrationError("unknown worker in project")
        return row

    def transition(self, project, task, new, event, payload=None):
        old = self.task_row(project, task)
        if new not in ALLOWED[old["status"]]:
            raise OrchestrationError(f"invalid transition {old['status']} -> {new}")
        self.db.execute("UPDATE tasks SET status=?,updated_at=? WHERE task_id=?", (new, time.time(), task))
        self.event(project, "task", task, event, payload)

    def add_dependency(self, project, task, parent):
        with self.tx():
            self.task_row(project, task)
            self.task_row(project, parent)
            rows = self.db.execute("""
              WITH RECURSIVE reach(id) AS (
                SELECT depends_on FROM task_dependencies WHERE task_id=?
                UNION SELECT d.depends_on FROM task_dependencies d JOIN reach r ON d.task_id=r.id
              ) SELECT id FROM reach
            """, (parent,)).fetchall()
            if any(r["id"] == task for r in rows):
                raise OrchestrationError("dependency cycle rejected")
            self.db.execute("INSERT INTO task_dependencies VALUES(?,?)", (task, parent))
            self.event(project, "task", task, "DEPENDENCY_ADDED", {"depends_on": parent})

    def refresh_ready(self, project, task):
        with self.tx():
            row = self.task_row(project, task)
            deps = self.db.execute("""
              SELECT t.status FROM task_dependencies d JOIN tasks t ON t.task_id=d.depends_on
              WHERE d.task_id=?
            """, (task,)).fetchall()
            if row["status"] == "PENDING" and all(d["status"] == "COMPLETED" for d in deps):
                self.transition(project, task, "READY", "TASK_READY")
                return "READY"
            if any(d["status"] in {"FAILED","CANCELLED","BLOCKED"} for d in deps):
                if row["status"] in {"PENDING","READY"}:
                    self.transition(project, task, "BLOCKED", "TASK_BLOCKED")
                    return "BLOCKED"
            return row["status"]

    def spawn(self, project, task, worker, session, key):
        with self.tx():
            old = self.db.execute(
                "SELECT worker_id FROM idempotency WHERE project_id=? AND idempotency_key=?",
                (project, key)).fetchone()
            if old:
                prior = self.worker_row(project, old["worker_id"])
                if prior["task_id"] != task or prior["session_id"] != session:
                    raise OrchestrationError("idempotency key reused with different request")
                return old["worker_id"]
            row = self.task_row(project, task)
            if row["status"] == "PENDING":
                deps = self.db.execute("""
                  SELECT t.status FROM task_dependencies d JOIN tasks t ON t.task_id=d.depends_on
                  WHERE d.task_id=?
                """, (task,)).fetchall()
                if any(d["status"] != "COMPLETED" for d in deps):
                    raise OrchestrationError("task dependencies are not complete")
                self.transition(project, task, "READY", "TASK_READY")
            if self.task_row(project, task)["status"] != "READY":
                raise OrchestrationError("task is not READY")
            now = time.time()
            self.db.execute(
                "INSERT INTO workers VALUES(?,?,?,?,?,?,?)",
                (worker, project, session, task, "QUEUED", now, now))
            self.db.execute("INSERT INTO idempotency VALUES(?,?,?)", (project, key, worker))
            self.db.execute("UPDATE tasks SET worker_id=?,attempt=attempt+1,updated_at=? WHERE task_id=?",
                            (worker, now, task))
            self.event(project, "worker", worker, "WORKER_SPAWNED", {"task_id": task, "session_id": session})
            return worker

    def start(self, project, worker):
        with self.tx():
            w = self.worker_row(project, worker)
            if w["status"] != "QUEUED":
                raise OrchestrationError("worker is not QUEUED")
            self.db.execute("UPDATE workers SET status='RUNNING',updated_at=? WHERE worker_id=?", (time.time(), worker))
            self.transition(project, w["task_id"], "RUNNING", "TASK_RUNNING", {"worker_id": worker})
            self.event(project, "worker", worker, "WORKER_RUNNING")

    def register_wait(self, project, coordinator, workers, dependency, timeout=3600, mode="all"):
        if not workers or mode not in {"all","any"}:
            raise OrchestrationError("wait requires workers and mode all|any")
        with self.tx():
            for worker in workers:
                self.worker_row(project, worker)
            now = time.time()
            self.db.execute("INSERT INTO waits VALUES(?,?,?,?,?,?,?,?,?)",
                (dependency, project, coordinator, json.dumps(list(workers)), mode,
                 now+timeout, "PENDING", now, now))
            self.event(project, "wait", dependency, "WAIT_REGISTERED", {"worker_ids": list(workers), "mode": mode})

    def complete_worker(self, project, worker, result, evidence):
        if not evidence:
            raise OrchestrationError("completion requires evidence")
        with self.tx():
            w = self.worker_row(project, worker)
            if w["status"] not in {"RUNNING","QUEUED"}:
                raise OrchestrationError("worker is not active")
            now = time.time()
            self.db.execute("UPDATE workers SET status='COMPLETED',updated_at=? WHERE worker_id=?", (now, worker))
            self.transition(project, w["task_id"], "VERIFYING", "TASK_VERIFYING")
            self.db.execute("UPDATE tasks SET result_json=?,evidence_json=?,updated_at=? WHERE task_id=?",
                (json.dumps(result,sort_keys=True), json.dumps(evidence,sort_keys=True), now, w["task_id"]))
            self.event(project, "worker", worker, "WORKER_COMPLETED", {"task_id": w["task_id"]})
            self.event(project, "task", w["task_id"], "RESULT_SUBMITTED")

    def verify(self, project, task, accepted):
        with self.tx():
            row = self.task_row(project, task)
            if row["status"] != "VERIFYING" or not row["evidence_json"]:
                raise OrchestrationError("task is not verifiable")
            self.transition(project, task, "COMPLETED" if accepted else "FAILED",
                            "TASK_COMPLETED" if accepted else "TASK_REJECTED")

    def fail(self, project, worker, reason):
        with self.tx():
            w = self.worker_row(project, worker)
            if w["status"] not in {"QUEUED","RUNNING"}:
                raise OrchestrationError("worker is not active")
            self.db.execute("UPDATE workers SET status='FAILED',updated_at=? WHERE worker_id=?", (time.time(), worker))
            self.transition(project, w["task_id"], "FAILED", "TASK_FAILED", {"reason": reason})

    def retry(self, project, task):
        with self.tx():
            row = self.task_row(project, task)
            if row["status"] != "FAILED":
                raise OrchestrationError("only FAILED tasks can retry")
            if row["attempt"] >= row["max_attempts"]:
                raise OrchestrationError("retry limit reached")
            self.transition(project, task, "PENDING", "TASK_RETRY_QUEUED")
            self.db.execute("UPDATE tasks SET worker_id=NULL,result_json=NULL,evidence_json=NULL,updated_at=? WHERE task_id=?",
                            (time.time(), task))

    def stop(self, project, worker):
        with self.tx():
            w = self.worker_row(project, worker)
            if w["status"] in WORKER_TERMINAL:
                return
            self.db.execute("UPDATE workers SET status='STOPPED',updated_at=? WHERE worker_id=?", (time.time(), worker))
            if self.task_row(project, w["task_id"])["status"] not in {"COMPLETED","FAILED","CANCELLED","BLOCKED"}:
                self.transition(project, w["task_id"], "CANCELLED", "TASK_CANCELLED")

    def poll_wait(self, project, dependency, now=None):
        with self.tx():
            row = self.db.execute("SELECT * FROM waits WHERE dependency_id=? AND project_id=?",
                                  (dependency, project)).fetchone()
            if not row:
                raise OrchestrationError("unknown wait dependency")
            if row["status"] != "PENDING":
                return row["status"]
            statuses = [self.worker_row(project, wid)["status"] for wid in json.loads(row["worker_ids_json"])]
            done = all(s in WORKER_TERMINAL for s in statuses) if row["mode"] == "all" else any(s in WORKER_TERMINAL for s in statuses)
            now = time.time() if now is None else now
            status = "COMPLETED" if done else ("TIMED_OUT" if now >= row["deadline"] else "PENDING")
            if status != "PENDING":
                self.db.execute("UPDATE waits SET status=?,updated_at=? WHERE dependency_id=?", (status, now, dependency))
                self.event(project, "wait", dependency, "WAIT_"+status)
            return status

    def task(self, project, task):
        return dict(self.task_row(project, task))

    def worker(self, project, worker):
        return dict(self.worker_row(project, worker))

    def event_count(self, project):
        return self.db.execute("SELECT COUNT(*) FROM events WHERE project_id=?", (project,)).fetchone()[0]
