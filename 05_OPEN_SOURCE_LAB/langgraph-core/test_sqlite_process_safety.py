"""Process-level SQLite safety probes (stdlib only; synthetic data).

These tests exercise SQLite locking/crash recovery and one narrow LangGraph
checkpoint concurrency scenario: two independent processes writing distinct
thread IDs to one database. They do not establish same-thread concurrent update
semantics, high-contention safety, or SQLite suitability for multi-host
production deployment.
"""
from __future__ import annotations

import multiprocessing
import os
import queue
import sqlite3
import time
from pathlib import Path


def _hold_write_lock(database: str, acquired, release) -> None:
    connection = sqlite3.connect(database, timeout=5.0)
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "INSERT INTO probe_events(event_id) VALUES (?)", ("lock-holder",)
        )
        acquired.set()
        if not release.wait(10):
            raise TimeoutError("test did not release SQLite writer lock")
        connection.commit()
    finally:
        connection.close()


def _write_with_busy_timeout(database: str, started, results) -> None:
    connection = sqlite3.connect(database, timeout=5.0)
    try:
        started.set()
        connection.execute(
            "INSERT INTO probe_events(event_id) VALUES (?)", ("waiting-writer",)
        )
        connection.commit()
        results.put(("committed", None))
    except Exception as exc:  # reported to the parent process for assertion
        results.put(("error", repr(exc)))
        raise
    finally:
        connection.close()


def _crash_with_uncommitted_transaction(database: str, transaction_open) -> None:
    connection = sqlite3.connect(database, timeout=5.0)
    connection.execute("BEGIN IMMEDIATE")
    connection.execute(
        "INSERT INTO probe_events(event_id) VALUES (?)", ("uncommitted-crash",)
    )
    transaction_open.set()
    # Simulate abrupt process termination: no commit, rollback, or connection close.
    os._exit(23)


def _initialize_database(database: Path) -> None:
    with sqlite3.connect(database, timeout=5.0) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            "CREATE TABLE probe_events (event_id TEXT PRIMARY KEY NOT NULL)"
        )


def test_two_process_writers_observe_lock_and_busy_timeout_serializes(tmp_path):
    context = multiprocessing.get_context("spawn")
    database = tmp_path / "concurrent-writers.sqlite"
    _initialize_database(database)

    acquired = context.Event()
    release = context.Event()
    holder = context.Process(
        target=_hold_write_lock, args=(str(database), acquired, release)
    )
    holder.start()
    assert acquired.wait(10), "lock-holder process did not acquire write lock"

    # A short busy timeout must fail explicitly rather than silently losing a write.
    with sqlite3.connect(database, timeout=0.1) as contender:
        try:
            contender.execute(
                "INSERT INTO probe_events(event_id) VALUES (?)", ("short-timeout",)
            )
            contender.commit()
        except sqlite3.OperationalError as exc:
            assert "locked" in str(exc).lower()
        else:
            raise AssertionError("competing writer unexpectedly bypassed SQLite lock")

    started = context.Event()
    results = context.Queue()
    writer = context.Process(
        target=_write_with_busy_timeout,
        args=(str(database), started, results),
    )
    writer.start()
    assert started.wait(10), "waiting writer did not start"
    time.sleep(0.2)  # allow the child to enter SQLite's busy wait
    release.set()

    writer.join(10)
    holder.join(10)
    if writer.is_alive():
        writer.terminate()
        writer.join()
        raise AssertionError("waiting writer did not finish within timeout")
    if holder.is_alive():
        holder.terminate()
        holder.join()
        raise AssertionError("lock-holder process did not finish")
    assert writer.exitcode == 0
    assert holder.exitcode == 0
    try:
        result = results.get(timeout=2)
    except queue.Empty as exc:
        raise AssertionError("writer process returned no result") from exc
    assert result == ("committed", None)

    with sqlite3.connect(database) as connection:
        rows = {
            row[0]
            for row in connection.execute(
                "SELECT event_id FROM probe_events ORDER BY event_id"
            )
        }
    assert rows == {"lock-holder", "waiting-writer"}


def test_wal_database_recovers_after_process_dies_mid_transaction(tmp_path):
    context = multiprocessing.get_context("spawn")
    database = tmp_path / "crash-recovery.sqlite"
    _initialize_database(database)

    transaction_open = context.Event()
    crashed = context.Process(
        target=_crash_with_uncommitted_transaction,
        args=(str(database), transaction_open),
    )
    crashed.start()
    assert transaction_open.wait(10), "crash process did not open transaction"
    crashed.join(10)
    if crashed.is_alive():
        crashed.terminate()
        crashed.join()
        raise AssertionError("crash process did not terminate")
    assert crashed.exitcode == 23

    # Reopening forces SQLite recovery; the uncommitted row must not appear.
    with sqlite3.connect(database, timeout=5.0) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        assert integrity == "ok"
        rows = connection.execute(
            "SELECT event_id FROM probe_events"
        ).fetchall()
        assert rows == []
        connection.execute(
            "INSERT INTO probe_events(event_id) VALUES (?)", ("post-recovery",)
        )
        connection.commit()
        assert connection.execute(
            "SELECT event_id FROM probe_events"
        ).fetchall() == [("post-recovery",)]


def _langgraph_checkpoint_writer(database: str, thread_id: str, value: str, barrier, results) -> None:
    from typing import TypedDict

    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph

    class CheckpointState(TypedDict, total=False):
        value: str
        writer: str

    def persist(state: CheckpointState):
        return {"value": state["value"], "writer": state["writer"]}

    builder = StateGraph(CheckpointState)
    builder.add_node("persist", persist)
    builder.add_edge(START, "persist")
    builder.add_edge("persist", END)

    try:
        with SqliteSaver.from_conn_string(database) as saver:
            graph = builder.compile(checkpointer=saver)
            barrier.wait(timeout=10)
            graph.invoke(
                {"value": value, "writer": thread_id},
                {"configurable": {"thread_id": thread_id}},
            )
        results.put(("committed", thread_id, None))
    except Exception as exc:
        results.put(("error", thread_id, repr(exc)))
        raise


def test_two_process_langgraph_checkpoint_writers_persist_distinct_threads(tmp_path):
    from langgraph.checkpoint.sqlite import SqliteSaver

    context = multiprocessing.get_context("spawn")
    database = tmp_path / "langgraph-concurrent-checkpoints.sqlite"

    # Initialize the checkpointer schema before racing independent processes.
    with SqliteSaver.from_conn_string(str(database)) as saver:
        saver.setup()

    barrier = context.Barrier(2)
    results = context.Queue()
    writers = [
        context.Process(
            target=_langgraph_checkpoint_writer,
            args=(str(database), f"concurrent-thread-{index}", f"value-{index}", barrier, results),
        )
        for index in range(2)
    ]
    for process in writers:
        process.start()
    for process in writers:
        process.join(15)
        if process.is_alive():
            process.terminate()
            process.join()
            raise AssertionError("LangGraph checkpoint writer exceeded timeout")

    assert [process.exitcode for process in writers] == [0, 0]
    returned = [results.get(timeout=2) for _ in writers]
    assert all(result[0] == "committed" and result[2] is None for result in returned)

    # Reopen the DB in a fresh parent-process saver and verify both threads.
    from langgraph.graph import END, START, StateGraph
    from typing import TypedDict

    class CheckpointState(TypedDict, total=False):
        value: str
        writer: str

    def persist(state: CheckpointState):
        return {"value": state["value"], "writer": state["writer"]}

    builder = StateGraph(CheckpointState)
    builder.add_node("persist", persist)
    builder.add_edge(START, "persist")
    builder.add_edge("persist", END)

    with SqliteSaver.from_conn_string(str(database)) as saver:
        graph = builder.compile(checkpointer=saver)
        for index in range(2):
            thread_id = f"concurrent-thread-{index}"
            state = graph.get_state({"configurable": {"thread_id": thread_id}})
            assert state.values == {"value": f"value-{index}", "writer": thread_id}
