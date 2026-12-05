"""One-way, non-destructive migration from the v1 simulator to a new v2 DB.

The source is opened read-only and never altered. Legacy evidence is retained as
opaque data; it is never upgraded to trusted evidence during migration.
"""
import json
import os
import sqlite3
import tempfile
from pathlib import Path

from orchestrator import OrchestratorV2, canonical_json



def _canonical_schema_sql(sql):
    return " ".join((sql or "").strip().split()).lower()


def _schema_fingerprint(conn):
    objects = conn.execute("""
        SELECT type, name, tbl_name, sql FROM sqlite_master
        WHERE type IN ('table','index','trigger','view')
          AND name NOT LIKE 'sqlite_%'
        ORDER BY type, name
    """).fetchall()
    structure = []
    for obj in objects:
        item = {"type": obj["type"], "name": obj["name"], "table": obj["tbl_name"],
                "sql": _canonical_schema_sql(obj["sql"])}
        if obj["type"] == "table":
            item["columns"] = [tuple(row) for row in conn.execute(
                "PRAGMA table_info('" + obj["name"].replace("'", "''") + "')")]
            item["foreign_keys"] = [tuple(row) for row in conn.execute(
                "PRAGMA foreign_key_list('" + obj["name"].replace("'", "''") + "')")]
            item["indexes"] = []
            for index in conn.execute("PRAGMA index_list('" + obj["name"].replace("'", "''") + "')"):
                item["indexes"].append({
                    "name": index["name"], "unique": index["unique"], "origin": index["origin"],
                    "columns": [tuple(row) for row in conn.execute(
                        "PRAGMA index_info('" + index["name"].replace("'", "''") + "')")]
                })
        structure.append(item)
    encoded = canonical_json(structure).encode("utf-8")
    import hashlib
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _expected_v1_fingerprint():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE projects(project_id TEXT PRIMARY KEY, created_at REAL NOT NULL);
    CREATE TABLE tasks(
      task_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
      name TEXT NOT NULL, status TEXT NOT NULL, priority TEXT NOT NULL,
      attempt INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
      worker_id TEXT, result_json TEXT, evidence_json TEXT,
      created_at REAL NOT NULL, updated_at REAL NOT NULL);
    CREATE TABLE workers(
      worker_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
      session_id TEXT NOT NULL UNIQUE, task_id TEXT NOT NULL REFERENCES tasks,
      status TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL);
    CREATE TABLE task_dependencies(
      task_id TEXT NOT NULL REFERENCES tasks, depends_on TEXT NOT NULL REFERENCES tasks,
      PRIMARY KEY(task_id,depends_on), CHECK(task_id<>depends_on));
    CREATE TABLE waits(
      dependency_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects,
      coordinator_session_id TEXT NOT NULL, worker_ids_json TEXT NOT NULL,
      mode TEXT NOT NULL, deadline REAL NOT NULL, status TEXT NOT NULL,
      created_at REAL NOT NULL, updated_at REAL NOT NULL);
    CREATE TABLE events(
      event_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL REFERENCES projects,
      entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, event_type TEXT NOT NULL,
      payload_json TEXT NOT NULL, created_at REAL NOT NULL);
    CREATE TABLE idempotency(
      project_id TEXT NOT NULL REFERENCES projects, idempotency_key TEXT NOT NULL,
      worker_id TEXT NOT NULL REFERENCES workers, PRIMARY KEY(project_id,idempotency_key));
    CREATE TRIGGER events_no_update BEFORE UPDATE ON events
      BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
    CREATE TRIGGER events_no_delete BEFORE DELETE ON events
      BEGIN SELECT RAISE(ABORT,'events are append-only'); END;
    """)
    result = _schema_fingerprint(db)
    db.close()
    return result


def _row_manifest(rows):
    import hashlib
    encoded = canonical_json(rows).encode("utf-8")
    return {"count": len(rows), "sha256": "sha256:" + hashlib.sha256(encoded).hexdigest()}


def _read_rows(conn, table):
    quoted = '"' + table.replace('"', '""') + '"'
    columns = [row["name"] for row in conn.execute("PRAGMA table_info(" + quoted + ")")]
    pk = [(row["pk"], row["name"]) for row in conn.execute("PRAGMA table_info(" + quoted + ")") if row["pk"]]
    order = [name for _, name in sorted(pk)] or columns
    order_sql = ",".join('"' + name.replace('"', '""') + '"' for name in order)
    return [{column: row[column] for column in columns}
            for row in conn.execute("SELECT * FROM " + quoted + " ORDER BY " + order_sql)]


def _verify_migration_projection(src, dst):
    source_tables = ("projects", "tasks", "workers", "task_dependencies", "waits", "events", "idempotency")
    source_manifest = {table: _row_manifest(_read_rows(src, table)) for table in source_tables}
    projections = {
        "projects": _read_rows(dst, "projects"),
        "tasks": [json.loads(row["payload_json"])["original_row"] for row in dst.execute(
            "SELECT payload_json FROM legacy_records WHERE source_table='tasks' ORDER BY record_key")],
        "workers": [json.loads(row["payload_json"])["original_row"] for row in dst.execute(
            "SELECT payload_json FROM legacy_records WHERE source_table='workers' ORDER BY record_key")],
        "task_dependencies": _read_rows(dst, "task_dependencies"),
        "waits": [json.loads(row["payload_json"]) for row in dst.execute(
            "SELECT payload_json FROM legacy_records WHERE source_table='waits' ORDER BY record_key")],
        "events": _read_rows(dst, "events"),
        "idempotency": [json.loads(row["payload_json"]) for row in dst.execute(
            "SELECT payload_json FROM legacy_records WHERE source_table='idempotency' ORDER BY record_key")]
    }
    target_manifest = {table: _row_manifest(projections[table]) for table in source_tables}
    for table in source_tables:
        if source_manifest[table] != target_manifest[table]:
            raise RuntimeError("migration row reconciliation failed for " + table)
    return source_manifest, target_manifest


def migrate_v1_database(source_path, target_path):
    source = Path(source_path).resolve()
    target = Path(target_path).resolve()
    if source == target:
        raise ValueError("source and target databases must be different")
    if not source.is_file():
        raise FileNotFoundError(source)
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".migration", dir=target.parent)
    os.close(fd)
    os.unlink(temp_name)

    src = sqlite3.connect("file:" + str(source) + "?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    dst = None
    try:
        expected_schema = {
            "projects": ["project_id", "created_at"],
            "tasks": ["task_id", "project_id", "name", "status", "priority", "attempt",
                      "max_attempts", "worker_id", "result_json", "evidence_json",
                      "created_at", "updated_at"],
            "workers": ["worker_id", "project_id", "session_id", "task_id", "status",
                        "created_at", "updated_at"],
            "task_dependencies": ["task_id", "depends_on"],
            "waits": ["dependency_id", "project_id", "coordinator_session_id",
                      "worker_ids_json", "mode", "deadline", "status", "created_at", "updated_at"],
            "events": ["event_id", "project_id", "entity_type", "entity_id", "event_type",
                       "payload_json", "created_at"],
            "idempotency": ["project_id", "idempotency_key", "worker_id"],
        }
        present = {r["name"] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if set(expected_schema) != present:
            missing = sorted(set(expected_schema) - present)
            unexpected = sorted(present - set(expected_schema))
            raise ValueError(f"source table set does not match v1 schema; missing={missing}, unexpected={unexpected}")
        for table, expected_columns in expected_schema.items():
            actual_columns = [r["name"] for r in src.execute("PRAGMA table_info(" + table + ")")]
            if actual_columns != expected_columns:
                raise ValueError(f"source table {table} does not match v1 columns")
        source_schema_fingerprint = _schema_fingerprint(src)
        expected_schema_fingerprint = _expected_v1_fingerprint()
        if source_schema_fingerprint != expected_schema_fingerprint:
            raise ValueError("source schema fingerprint does not match canonical v1 DDL")
        source_row_manifest = {table: _row_manifest(_read_rows(src, table))
                               for table in expected_schema}
        fk_errors = list(src.execute("PRAGMA foreign_key_check"))
        if fk_errors:
            raise ValueError("source database contains foreign-key violations")

        # The v1 schema constrains worker.task_id and worker.project_id separately,
        # not as a composite pair. Reject cross-project worker/task associations.
        mismatched_workers = src.execute("""
            SELECT w.worker_id FROM workers w
            JOIN tasks t ON t.task_id=w.task_id
            WHERE w.project_id <> t.project_id LIMIT 1
        """).fetchone()
        if mismatched_workers:
            raise ValueError("legacy worker belongs to a different project than its task")
        mismatched_idempotency = src.execute("""
            SELECT i.idempotency_key FROM idempotency i
            JOIN workers w ON w.worker_id=i.worker_id
            WHERE i.project_id <> w.project_id LIMIT 1
        """).fetchone()
        if mismatched_idempotency:
            raise ValueError("legacy idempotency record crosses project boundary")
        dst = OrchestratorV2(temp_name)
        with dst.tx():
            project_count = 0
            task_count = 0
            event_count = 0
            for row in src.execute("SELECT * FROM projects ORDER BY created_at, project_id"):
                project_count += 1
                dst.db.execute("INSERT INTO projects VALUES(?,?)", (row["project_id"], row["created_at"]))

            worker_rows = list(src.execute("SELECT * FROM workers ORDER BY created_at, worker_id"))
            workers_by_task = {}
            for worker in worker_rows:
                workers_by_task.setdefault(worker["task_id"], []).append(worker)

            for task in src.execute("SELECT * FROM tasks ORDER BY created_at, task_id"):
                task_count += 1
                related = workers_by_task.get(task["task_id"], [])
                legacy_attempt = int(task["attempt"] or 0)
                has_history = legacy_attempt > 0 or bool(related) or bool(task["evidence_json"]) or bool(task["result_json"])
                legacy_attempt_id = "legacy-att_" + str(task["task_id"]) if has_history else None
                attempt_id = legacy_attempt_id if has_history else None
                migrated_status = "PENDING" if task["status"] == "PENDING" and not has_history else "INCOMPLETE"
                criteria = [{"criterion_id": "legacy_unverified", "description": "Imported v1 task; acceptance criteria require review"}]
                dst.db.execute(
                    "INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (task["task_id"], task["project_id"], task["name"], migrated_status,
                     task["priority"], task["max_attempts"], attempt_id, "ALL_REQUIRED", None,
                     canonical_json(criteria), task["created_at"], task["updated_at"]))
                if has_history:
                    number = max(1, legacy_attempt)
                    dst.db.execute("INSERT INTO task_attempts VALUES(?,?,?,?,?,?)",
                                   (legacy_attempt_id, task["task_id"], number, "LEGACY_UNVERIFIED",
                                    task["created_at"], task["updated_at"]))
                # Preserve every original task field, including its pre-migration
                # status. The live v2 state is deliberately downgraded, while this
                # snapshot remains immutable historical data and is never trusted.
                legacy_payload = {
                    "original_row": {column: task[column] for column in expected_schema["tasks"]},
                    "legacy_attempt_count": legacy_attempt,
                    "trust_status": "LEGACY_UNVERIFIED"
                }
                dst.db.execute(
                    "INSERT INTO legacy_records VALUES(?,?,?)",
                    ("tasks", task["task_id"], canonical_json(legacy_payload)))

            for worker in worker_rows:
                attempt_id = "legacy-att_" + str(worker["task_id"])
                dst.db.execute(
                    "INSERT INTO workers VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (worker["worker_id"], worker["project_id"], worker["task_id"], attempt_id,
                     worker["session_id"], "legacy-unbound", "STOPPED",
                     "legacy-unbound", worker["created_at"], worker["updated_at"]))
                # Keep the original worker state/session binding for audit. The
                # migrated STOPPED worker is a tombstone, not a live JCode session.
                dst.db.execute(
                    "INSERT INTO legacy_records VALUES(?,?,?)",
                    ("workers", worker["worker_id"], canonical_json({
                        "original_row": {column: worker[column] for column in expected_schema["workers"]},
                        "trust_status": "LEGACY_UNVERIFIED"
                    })))

            if "task_dependencies" in present:
                for row in src.execute("SELECT * FROM task_dependencies"):
                    child = dst.db.execute("SELECT project_id FROM tasks WHERE task_id=?",
                                           (row["task_id"],)).fetchone()
                    parent = dst.db.execute("SELECT project_id FROM tasks WHERE task_id=?",
                                            (row["depends_on"],)).fetchone()
                    if child is None or parent is None or child["project_id"] != parent["project_id"]:
                        raise ValueError("legacy dependency is missing or crosses project boundary")
                    dst.db.execute("INSERT INTO task_dependencies VALUES(?,?)",
                                   (row["task_id"], row["depends_on"]))

            # Preserve legacy waits and idempotency mappings verbatim as untrusted records.
            for table in ("waits", "idempotency"):
                if table in present:
                    columns = [r["name"] for r in src.execute("PRAGMA table_info(" + table + ")")]
                    for row in src.execute("SELECT * FROM " + table):
                        payload = {column: row[column] for column in columns}
                        key = (canonical_json([payload["project_id"], payload["idempotency_key"]])
                               if table == "idempotency" and {"project_id", "idempotency_key"}.issubset(payload)
                               else str(row[columns[0]]))
                        dst.db.execute("INSERT INTO legacy_records VALUES(?,?,?)",
                                       (table, key, canonical_json(payload)))

            event_columns = [r["name"] for r in src.execute("PRAGMA table_info(events)")]
            expected = {"event_id", "project_id", "entity_type", "entity_id", "event_type", "payload_json", "created_at"}
            if not expected.issubset(set(event_columns)):
                raise ValueError("legacy events schema is incomplete")
            for event in src.execute("SELECT * FROM events ORDER BY event_id"):
                event_count += 1
                dst.db.execute(
                    "INSERT INTO events(event_id,project_id,entity_type,entity_id,event_type,payload_json,created_at) VALUES(?,?,?,?,?,?,?)",
                    tuple(event[k] for k in ("event_id", "project_id", "entity_type", "entity_id",
                                             "event_type", "payload_json", "created_at")))

        # Reopen the completed temporary target and reconcile every source row.
        dst.close()
        dst = None
        check = sqlite3.connect(temp_name)
        check.row_factory = sqlite3.Row
        integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            check.close()
            raise RuntimeError("migrated database failed SQLite integrity_check")
        target_schema_fingerprint = _schema_fingerprint(check)
        source_manifest, target_manifest = _verify_migration_projection(src, check)
        if source_manifest != source_row_manifest:
            check.close()
            raise RuntimeError("source changed while migration was in progress")
        receipt = {
            "schema_version": "migration-receipt-v1",
            "source_schema_fingerprint": source_schema_fingerprint,
            "expected_v1_schema_fingerprint": expected_schema_fingerprint,
            "target_schema_fingerprint": target_schema_fingerprint,
            "source_manifest": source_manifest,
            "target_projection_manifest": target_manifest,
            "integrity_check": integrity,
            "reconciliation": "PASS"
        }
        check.execute("INSERT INTO legacy_records VALUES(?,?,?)",
                      ("__migration__", "v1-to-v2-receipt", canonical_json(receipt)))
        check.commit()
        check.close()
        # Re-open read-only to verify the persisted receipt and SQLite integrity.
        final = sqlite3.connect("file:" + temp_name + "?mode=ro", uri=True)
        final.row_factory = sqlite3.Row
        final_receipt = final.execute(
            "SELECT payload_json FROM legacy_records WHERE source_table='__migration__' AND record_key='v1-to-v2-receipt'"
        ).fetchone()
        if final_receipt is None or json.loads(final_receipt["payload_json"]) != receipt:
            final.close()
            raise RuntimeError("migration receipt persistence verification failed")
        if final.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            final.close()
            raise RuntimeError("migrated database failed final integrity_check")
        final.close()
        os.link(temp_name, target)
        os.unlink(temp_name)
        return {"target_path": str(target), "integrity_check": integrity,
                "projects": project_count, "tasks": task_count, "events": event_count,
                "source_schema_fingerprint": source_schema_fingerprint,
                "target_schema_fingerprint": target_schema_fingerprint,
                "source_manifest": source_manifest,
                "target_projection_manifest": target_manifest,
                "reconciliation": "PASS",
                "legacy_evidence_trust": "LEGACY_UNVERIFIED"}
    except Exception:
        if dst is not None:
            dst.close()
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    finally:
        src.close()
