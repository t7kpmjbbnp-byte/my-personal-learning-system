#!/usr/bin/env python3
"""Deep, offline LangGraph benchmark for SÁCH TRỜI.

Each approval case crosses a real Python process boundary: one process pauses
and closes SQLite; a second process reopens the database and resumes. Approved
runs fan out to parallel branches, retry an injected transient failure, verify
an AND-join, and exercise file-backed idempotency keys. Rejected runs must not
perform any side effect.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, interrupt


class State(TypedDict, total=False):
    operation_id: str
    prepared: bool
    approved: bool
    branch_a_done: bool
    branch_b_done: bool
    joined: bool


def build_graph(work_dir: Path):
    def prepare(state: State):
        # Inject exactly one transient failure, then succeed on bounded retry.
        failure_marker = work_dir / "prepare-transient-failure.injected"
        if not failure_marker.exists():
            failure_marker.write_text("injected once", encoding="utf-8")
            raise RuntimeError("synthetic transient preparation failure")
        return {"prepared": True}

    def approval(state: State):
        decision = interrupt({
            "kind": "human-approval",
            "operation_id": state["operation_id"],
            "summary": "Approve synthetic two-branch operation?",
        })
        return {"approved": bool(decision.get("approved", False))}

    def route(state: State):
        return "approved" if state.get("approved") else "rejected"

    def apply_once(key: str) -> dict:
        marker = work_dir / (key + ".effect")
        try:
            with marker.open("x", encoding="utf-8") as handle:
                handle.write("applied")
            return {"created": True, "value": "applied"}
        except FileExistsError:
            # Repeated delivery of the same idempotency key has no second effect.
            return {"created": False, "value": marker.read_text(encoding="utf-8")}

    def branch_a(state: State):
        key = state["operation_id"] + "-branch-a"
        first = apply_once(key)
        replay = apply_once(key)
        return {"branch_a_done": first["value"] == "applied" and replay["value"] == "applied"}

    def branch_b(state: State):
        # Inject a transient failure once; RetryPolicy must retry this node.
        failure_marker = work_dir / "branch-b-transient-failure.injected"
        if not failure_marker.exists():
            failure_marker.write_text("injected once", encoding="utf-8")
            raise RuntimeError("synthetic transient branch failure")
        key = state["operation_id"] + "-branch-b"
        first = apply_once(key)
        replay = apply_once(key)
        return {"branch_b_done": first["value"] == "applied" and replay["value"] == "applied"}

    def fanout(state: State):
        return {}

    def join(state: State):
        return {"joined": bool(state.get("branch_a_done") and state.get("branch_b_done"))}

    builder = StateGraph(State)
    builder.add_node("prepare", prepare, retry_policy=RetryPolicy(max_attempts=2, retry_on=RuntimeError))
    builder.add_node("approval", approval)
    builder.add_node("fanout", fanout)
    builder.add_node("branch_a", branch_a, retry_policy=RetryPolicy(max_attempts=2, retry_on=RuntimeError))
    builder.add_node("branch_b", branch_b, retry_policy=RetryPolicy(max_attempts=2, retry_on=RuntimeError))
    builder.add_node("join", join)
    builder.add_edge(START, "prepare")
    builder.add_edge("prepare", "approval")
    builder.add_conditional_edges(
        "approval",
        route,
        {"approved": "fanout", "rejected": END},
    )
    builder.add_edge("fanout", "branch_a")
    builder.add_edge("fanout", "branch_b")
    builder.add_edge(["branch_a", "branch_b"], "join")
    builder.add_edge("join", END)
    return builder


def phase_pause(args) -> int:
    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    config = {"configurable": {"thread_id": args.thread_id}}
    with SqliteSaver.from_conn_string(args.db) as saver:
        graph = build_graph(work_dir).compile(checkpointer=saver)
        result = graph.invoke({"operation_id": args.operation_id}, config)
    paused = bool(result.get("__interrupt__"))
    effects = sorted(p.name for p in work_dir.glob("*.effect"))
    payload = {
        "phase": "pause",
        "paused": paused,
        "effects_before_decision": effects,
        "prepared": result.get("prepared") is True,
        "operation_id": args.operation_id,
    }
    Path(args.report).write_text(json.dumps(payload), encoding="utf-8")
    if not paused or effects:
        raise AssertionError(f"invalid pre-approval state: {payload}")
    return 0


def phase_resume(args) -> int:
    work_dir = Path(args.work_dir)
    config = {"configurable": {"thread_id": args.thread_id}}
    with SqliteSaver.from_conn_string(args.db) as saver:
        graph = build_graph(work_dir).compile(checkpointer=saver)
        result = graph.invoke(
            Command(resume={"approved": args.decision == "approve"}),
            config,
        )
    effects = sorted(p.name for p in work_dir.glob("*.effect"))
    expected_effects = (
        sorted([
            args.operation_id + "-branch-a.effect",
            args.operation_id + "-branch-b.effect",
        ])
        if args.decision == "approve"
        else []
    )
    assert effects == expected_effects, (effects, expected_effects)
    assert result.get("approved") is (args.decision == "approve")
    if args.decision == "approve":
        assert result.get("branch_a_done") is True
        assert result.get("branch_b_done") is True
        assert result.get("joined") is True
        assert (work_dir / "prepare-transient-failure.injected").exists()
        assert (work_dir / "branch-b-transient-failure.injected").exists()
    else:
        assert not result.get("branch_a_done")
        assert not result.get("branch_b_done")
        assert not result.get("joined")

    payload = {
        "phase": "resume",
        "decision": args.decision,
        "passed": True,
        "approved": result.get("approved"),
        "branch_a_done": result.get("branch_a_done", False),
        "branch_b_done": result.get("branch_b_done", False),
        "joined": result.get("joined", False),
        "side_effect_files": effects,
        "prepare_retry_observed": (work_dir / "prepare-transient-failure.injected").exists(),
        "branch_b_retry_observed": (work_dir / "branch-b-transient-failure.injected").exists(),
        "fresh_process": True,
    }
    Path(args.report).write_text(json.dumps(payload), encoding="utf-8")
    return 0


def run_case(root: Path, decision: str, iteration: int) -> dict:
    case_dir = root / f"{decision}-{iteration}"
    case_dir.mkdir(parents=True)
    db = case_dir / "checkpoint.sqlite"
    pause_report = case_dir / "pause.json"
    resume_report = case_dir / "resume.json"
    operation_id = f"synthetic-{decision}-{iteration}"
    thread_id = f"thread-{decision}-{iteration}"
    common = [
        "--db", str(db),
        "--work-dir", str(case_dir),
        "--operation-id", operation_id,
        "--thread-id", thread_id,
    ]
    start = time.perf_counter()
    pause_cmd = [
        sys.executable, str(Path(__file__).resolve()), "--phase", "pause",
        *common, "--report", str(pause_report),
    ]
    try:
        subprocess.run(pause_cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            "pause subprocess failed; stdout=" + (exc.stdout or "")
            + "\\nstderr=" + (exc.stderr or "")
        ) from exc
    pause = json.loads(pause_report.read_text(encoding="utf-8"))
    assert pause["paused"] is True
    assert pause["effects_before_decision"] == []
    assert pause["prepared"] is True

    resume_cmd = [
        sys.executable, str(Path(__file__).resolve()), "--phase", "resume",
        *common, "--decision", decision, "--report", str(resume_report),
    ]
    try:
        subprocess.run(resume_cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            "resume subprocess failed; stdout=" + (exc.stdout or "")
            + "\\nstderr=" + (exc.stderr or "")
        ) from exc
    resume = json.loads(resume_report.read_text(encoding="utf-8"))
    assert resume["passed"] is True
    return {
        "decision": decision,
        "iteration": iteration,
        "passed": True,
        "fresh_process_restart": True,
        "pause_effects": pause["effects_before_decision"],
        "resume": resume,
        "duration_ms": (time.perf_counter() - start) * 1000,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["all", "pause", "resume"], default="all")
    parser.add_argument("--db")
    parser.add_argument("--work-dir")
    parser.add_argument("--operation-id")
    parser.add_argument("--thread-id")
    parser.add_argument("--decision", choices=["approve", "reject"])
    parser.add_argument("--report")
    parser.add_argument("--iterations", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.phase in ("pause", "resume"):
        if not all([args.db, args.work_dir, args.operation_id, args.thread_id, args.report]):
            parser.error("phase pause/resume requires db, work-dir, operation-id, thread-id, and report")
        if args.phase == "resume" and not args.decision:
            parser.error("phase resume requires --decision")
        return phase_pause(args) if args.phase == "pause" else phase_resume(args)

    if not 1 <= args.iterations <= 20:
        parser.error("--iterations must be between 1 and 20")

    durations = {"approve": [], "reject": []}
    cases = []
    with tempfile.TemporaryDirectory(prefix="sach-troi-langgraph-deep-") as temp:
        root = Path(temp)
        for decision in ("approve", "reject"):
            for index in range(args.iterations):
                case = run_case(root, decision, index)
                cases.append(case)
                durations[decision].append(case["duration_ms"])

    approved = [c for c in cases if c["decision"] == "approve"]
    rejected = [c for c in cases if c["decision"] == "reject"]
    report = {
        "format": "SACH_TROI_LANGGRAPH_DEEP_ORCHESTRATION_V1",
        "synthetic_only": True,
        "network_calls": 0,
        "live_model_inference": False,
        "private_or_learner_data": False,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "packages": {
            "langgraph": version("langgraph"),
            "langgraph-checkpoint-sqlite": version("langgraph-checkpoint-sqlite"),
        },
        "iterations_per_decision": args.iterations,
        "approve_passed": len(approved) == args.iterations,
        "reject_passed": len(rejected) == args.iterations,
        "process_restart_passed": all(c["fresh_process_restart"] for c in cases),
        "parallel_join_passed": all(c["resume"]["joined"] for c in approved),
        "approval_side_effects_exactly_once": all(
            len(c["resume"]["side_effect_files"]) == 2 for c in approved
        ),
        "rejection_has_no_side_effects": all(
            c["resume"]["side_effect_files"] == [] for c in rejected
        ),
        "bounded_retry_passed": all(
            c["resume"]["prepare_retry_observed"] and c["resume"]["branch_b_retry_observed"]
            for c in approved
        ),
        "idempotency_passed": all(
            len(c["resume"]["side_effect_files"]) == 2 for c in approved
        ),
        "p50_ms_approve_process_restart": round(statistics.median(durations["approve"]), 3),
        "p50_ms_reject_process_restart": round(statistics.median(durations["reject"]), 3),
        "all_passed": all(c["passed"] for c in cases),
        "cases": cases,
        "limitations": [
            "No LLM agent, provider, model inference or tool ecosystem is measured; this tests LangGraph orchestration semantics.",
            "SQLite is a local temporary checkpointer on a single CI runner; no multi-host, concurrent-writer, backup/restore or production durability claim.",
            "The idempotency ledger is a local filesystem stand-in, not a transactional production service.",
            "Five iterations per decision are smoke tests, not statistical performance estimates.",
            "Windows and Ubuntu CI do not certify iOS Safari or Cloudflare Worker compatibility.",
        ],
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    required = [
        "approve_passed", "reject_passed", "process_restart_passed",
        "parallel_join_passed", "approval_side_effects_exactly_once",
        "rejection_has_no_side_effects", "bounded_retry_passed",
        "idempotency_passed", "all_passed",
    ]
    return 0 if all(report[k] for k in required) else 1


if __name__ == "__main__":
    raise SystemExit(main())
