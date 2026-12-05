import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from migrate_v1 import migrate_v1_database
from orchestrator import OrchestratorV2


class MigrationTests(unittest.TestCase):
    def test_migration_preserves_source_events_and_marks_legacy_evidence_untrusted(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "v1.sqlite"
            target = Path(tmp) / "v2.sqlite"
            db = sqlite3.connect(source)
            db.executescript("""
            PRAGMA foreign_keys=ON;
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
            db.execute("INSERT INTO projects VALUES('p1',1.0)")
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                       ("t1","p1","legacy task","RUNNING","normal",2,3,"w1",
                        json.dumps({"ok": True}),json.dumps({"old_report":"data"}),2.0,3.0))
            db.execute("INSERT INTO workers VALUES(?,?,?,?,?,?,?)",
                       ("w1","p1","session-1","t1","RUNNING",2.0,3.0))
            db.execute("INSERT INTO idempotency VALUES('p1','key-a','w1')")
            db.execute("INSERT INTO idempotency VALUES('p1','key-b','w1')")
            db.execute("INSERT INTO events VALUES(1,'p1','task','t1','TASK_RUNNING','{}',3.0)")
            db.commit()
            source_events = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            db.close()

            result = migrate_v1_database(source, target)
            self.assertEqual(result["integrity_check"], "ok")
            self.assertEqual(result["reconciliation"], "PASS")
            self.assertTrue(result["source_schema_fingerprint"].startswith("sha256:"))
            self.assertTrue(result["target_schema_fingerprint"].startswith("sha256:"))
            self.assertEqual(result["source_manifest"], result["target_projection_manifest"])
            self.assertEqual(result["events"], source_events)

            src_check = sqlite3.connect(source)
            self.assertEqual(src_check.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)
            src_check.close()

            v2 = OrchestratorV2(str(target))
            task = v2.task("p1", "t1")
            self.assertEqual(task["status"], "INCOMPLETE")
            self.assertEqual(v2.event_count("p1"), 1)
            v2.create_task("p1","child","dependent",[{"criterion_id":"c1"}])
            v2.add_dependency("p1","child","t1")
            self.assertFalse(v2.dependencies_ready("p1","child"))
            self.assertEqual(v2.db.execute("SELECT MAX(attempt_number) FROM task_attempts WHERE task_id='t1'").fetchone()[0],2)
            v2.retry("p1","t1")
            v2.spawn("p1","t1","new-worker","new-session","coord","new-key",{"retry":True})
            self.assertEqual(v2.db.execute("SELECT MAX(attempt_number) FROM task_attempts WHERE task_id='t1'").fetchone()[0],3)
            legacy = v2.db.execute(
                "SELECT payload_json FROM legacy_records WHERE source_table='tasks' AND record_key='t1'"
            ).fetchone()
            legacy_payload = json.loads(legacy["payload_json"])
            self.assertEqual(legacy_payload["original_row"]["status"], "RUNNING")
            self.assertEqual(legacy_payload["original_row"]["attempt"], 2)
            self.assertEqual(legacy_payload["original_row"]["worker_id"], "w1")
            self.assertEqual(legacy_payload["trust_status"], "LEGACY_UNVERIFIED")
            legacy_worker = v2.db.execute(
                "SELECT payload_json FROM legacy_records WHERE source_table='workers' AND record_key='w1'"
            ).fetchone()
            self.assertEqual(json.loads(legacy_worker["payload_json"])["original_row"]["status"], "RUNNING")
            self.assertEqual(v2.db.execute("SELECT status FROM workers WHERE worker_id='w1'").fetchone()["status"], "STOPPED")
            self.assertEqual(v2.event_count("p1"), 6)
            self.assertEqual(v2.db.execute("SELECT COUNT(*) FROM legacy_records WHERE source_table='idempotency'").fetchone()[0],2)
            v2.close()

    def test_migration_rejects_incomplete_or_unexpected_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.sqlite"
            target = Path(tmp) / "target.sqlite"
            db = sqlite3.connect(source)
            db.executescript("""
            CREATE TABLE projects(project_id TEXT PRIMARY KEY, created_at REAL NOT NULL);
            CREATE TABLE tasks(task_id TEXT PRIMARY KEY);
            CREATE TABLE workers(worker_id TEXT PRIMARY KEY);
            CREATE TABLE events(event_id INTEGER PRIMARY KEY);
            """)
            db.close()
            with self.assertRaisesRegex(ValueError, "table set"):
                migrate_v1_database(source, target)
            self.assertFalse(target.exists())

    def test_migration_rejects_cross_project_worker_task_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.sqlite"
            target = Path(tmp) / "target.sqlite"
            db = sqlite3.connect(source)
            db.executescript("""
            PRAGMA foreign_keys=ON;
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
            db.executemany("INSERT INTO projects VALUES(?,?)", [("p1",1.0),("p2",1.0)])
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                       ("t1","p1","task","RUNNING","normal",1,3,"w1",None,None,1.0,2.0))
            db.execute("INSERT INTO workers VALUES(?,?,?,?,?,?,?)",
                       ("w1","p2","session","t1","RUNNING",1.0,2.0))
            db.commit()
            db.close()
            with self.assertRaisesRegex(ValueError, "different project"):
                migrate_v1_database(source, target)
            self.assertFalse(target.exists())

    def test_migration_refuses_to_overwrite_existing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.sqlite"
            target = Path(tmp) / "target.sqlite"
            sqlite3.connect(source).close()
            target.write_text("keep")
            with self.assertRaises(FileExistsError):
                migrate_v1_database(source, target)


if __name__ == "__main__":
    unittest.main(verbosity=2)
