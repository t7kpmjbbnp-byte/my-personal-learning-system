"""Independent-process concurrency tests for the local SQLite safety ledger."""
import multiprocessing
import tempfile
import unittest
from pathlib import Path

from sqlite_safety_ledger import SQLiteSafetyLedger
from test_sqlite_safety_ledger import NOW, approval_fixture, claim_kwargs

_WORKERS = 6


def _bare_ledger(database_path):
    # The parent initializes the schema before workers start. Each process then
    # uses independent SQLite connections without racing schema initialization.
    ledger = object.__new__(SQLiteSafetyLedger)
    ledger.database_path = str(database_path)
    ledger.timeout_seconds = 20.0
    return ledger


def _reserve_worker(database_path, approval, gate, ready, results):
    ledger = _bare_ledger(database_path)
    ready.put("ready")
    if not gate.wait(30):
        results.put(("error", "start gate timed out"))
        return
    try:
        results.put(("ok", ledger.reserve_approval(approval, NOW)))
    except Exception as exc:
        results.put(("error", repr(exc)))


def _claim_worker(database_path, kwargs, gate, ready, results):
    ledger = _bare_ledger(database_path)
    ready.put("ready")
    if not gate.wait(30):
        results.put(("error", "start gate timed out"))
        return
    try:
        results.put(("ok", ledger.claim_execution(**kwargs)["status"]))
    except Exception as exc:
        results.put(("error", repr(exc)))


class SQLiteProcessConcurrencyTests(unittest.TestCase):
    def _run_workers(self, target, args):
        context = multiprocessing.get_context("spawn")
        gate = context.Event()
        ready = context.Queue()
        results = context.Queue()
        processes = [
            context.Process(target=target, args=(*args, gate, ready, results))
            for _ in range(_WORKERS)
        ]
        for process in processes:
            process.start()
        try:
            for _ in processes:
                self.assertEqual(ready.get(timeout=60), "ready")
            gate.set()
            outcomes = [results.get(timeout=90) for _ in processes]
            for process in processes:
                process.join(timeout=30)
            self.assertTrue(all(not process.is_alive() for process in processes))
            self.assertEqual([process.exitcode for process in processes], [0] * _WORKERS)
            self.assertTrue(all(status == "ok" for status, _ in outcomes), outcomes)
            return [value for _, value in outcomes]
        finally:
            gate.set()
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)
            ready.close()
            results.close()

    def test_same_approval_nonce_is_reserved_once_across_processes(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "process-ledger.sqlite3"
            ledger = SQLiteSafetyLedger(database_path)
            outcomes = self._run_workers(
                _reserve_worker,
                (str(database_path), approval_fixture()),
            )
            self.assertEqual(outcomes.count(True), 1)
            self.assertEqual(outcomes.count(False), _WORKERS - 1)
            self.assertEqual(len(ledger.list_events("approval")), 1)

    def test_same_idempotency_key_creates_one_claim_across_processes(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "process-ledger.sqlite3"
            ledger = SQLiteSafetyLedger(database_path)
            self.assertTrue(ledger.reserve_approval(approval_fixture(), NOW))
            outcomes = self._run_workers(
                _claim_worker,
                (str(database_path), claim_kwargs()),
            )
            self.assertEqual(outcomes.count("created"), 1)
            self.assertEqual(outcomes.count("replay"), _WORKERS - 1)
            self.assertEqual(len(ledger.list_events("execution_claim")), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
