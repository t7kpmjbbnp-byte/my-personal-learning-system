#!/usr/bin/env python3
"""Synthetic, no-network comparison of Python, LangGraph and Pydantic AI."""
from __future__ import annotations
import argparse, json, os, platform, statistics, sys, time
from pathlib import Path
from typing import Literal, TypedDict
from importlib.metadata import version
from pydantic import BaseModel

class TaskPlan(BaseModel):
    route: Literal["ocr", "retrieval", "tutor"]
    requires_approval: bool
    summary: str

SYNTHETIC_TASK = "Synthetic request: explain an unfamiliar medical term using a cited source."

def expected_plan():
    return {"route": "tutor", "requires_approval": True,
            "summary": "Draft a source-grounded explanation for human review."}

def validate_plan(plan):
    data = plan.model_dump() if isinstance(plan, BaseModel) else plan
    try:
        return TaskPlan.model_validate(data).model_dump() == expected_plan()
    except Exception:
        return False

def run_python_baseline():
    plan = expected_plan()
    paused = {"plan": plan, "status": "waiting_for_human"}
    resumed = {**paused, "approved": True, "status": "resumed"}
    return {"plan": resumed["plan"], "approved": resumed["approved"]}

def run_pydantic_ai():
    from pydantic_ai import Agent
    from pydantic_ai.models.test import TestModel
    agent = Agent("test", output_type=TaskPlan)
    result = agent.run_sync(SYNTHETIC_TASK, model=TestModel(custom_output_args=expected_plan()))
    return {"plan": result.output, "approved": True}

class GraphState(TypedDict, total=False):
    plan: dict
    approved: bool

def make_langgraph_runner(plan_provider):
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import interrupt, Command
    def classify(state: GraphState):
        provided = plan_provider()
        # Providers may return the benchmark envelope {plan, approved}; only
        # pass the typed plan into graph state. Approval is always a separate
        # interrupt/resume step and is never trusted from provider output.
        plan = provided.get("plan") if isinstance(provided, dict) and "plan" in provided else provided
        return {"plan": plan.model_dump() if isinstance(plan, BaseModel) else plan}
    def approval(state: GraphState):
        decision = interrupt({"kind": "synthetic-approval", "plan": state["plan"]})
        return {"approved": bool(decision.get("approved", False))}
    builder = StateGraph(GraphState)
    builder.add_node("classify", classify)
    builder.add_node("approval", approval)
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "approval")
    builder.add_edge("approval", END)
    app = builder.compile(checkpointer=InMemorySaver())
    def run():
        config = {"configurable": {"thread_id": f"synthetic-{time.perf_counter_ns()}"}}
        first = app.invoke({}, config)
        if not first.get("__interrupt__"):
            raise AssertionError("LangGraph did not pause for approval")
        resumed = app.invoke(Command(resume={"approved": True}), config)
        return {"plan": resumed["plan"], "approved": resumed["approved"]}
    return run


def make_sqlite_restart_runner(plan_provider, database_path):
    """Pause, close the DB, reopen it, then resume from a durable SQLite checkpoint."""
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import interrupt, Command

    def classify(state: GraphState):
        provided = plan_provider()
        plan = provided.get("plan") if isinstance(provided, dict) and "plan" in provided else provided
        return {"plan": plan.model_dump() if isinstance(plan, BaseModel) else plan}

    def approval(state: GraphState):
        decision = interrupt({"kind": "synthetic-approval", "plan": state["plan"]})
        return {"approved": bool(decision.get("approved", False))}

    builder = StateGraph(GraphState)
    builder.add_node("classify", classify)
    builder.add_node("approval", approval)
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "approval")
    builder.add_edge("approval", END)
    config = {"configurable": {"thread_id": f"sqlite-restart-{time.perf_counter_ns()}"}}

    def run():
        # First process/session: persist the interrupt, then close SQLite.
        with SqliteSaver.from_conn_string(str(database_path)) as saver:
            app = builder.compile(checkpointer=saver)
            first = app.invoke({}, config)
            if not first.get("__interrupt__"):
                raise AssertionError("SQLite-backed graph did not pause for approval")
        # Second process/session: reopen the same DB and resume the same thread.
        with SqliteSaver.from_conn_string(str(database_path)) as saver:
            app = builder.compile(checkpointer=saver)
            resumed = app.invoke(Command(resume={"approved": True}), config)
        return {"plan": resumed["plan"], "approved": resumed["approved"]}

    return run

def measure(name, runner, iterations):
    durations, errors = [], []
    for _ in range(iterations):
        start = time.perf_counter()
        try:
            result = runner()
            if not validate_plan(result["plan"]) or result.get("approved") is not True:
                raise AssertionError(f"schema/approval assertion failed: plan={result.get('plan')!r}, approved={result.get('approved')!r}")
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
        durations.append((time.perf_counter() - start) * 1000)
    ordered = sorted(durations)
    return {"name": name, "iterations": iterations, "passed": not errors,
            "p50_ms": round(statistics.median(ordered), 3),
            "min_ms": round(min(ordered), 3), "max_ms": round(max(ordered), 3),
            "errors": errors}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.iterations <= 30:
        parser.error("--iterations must be between 1 and 30")
    from langgraph.graph import StateGraph  # noqa: F401
    from pydantic_ai import Agent  # noqa: F401
    import tempfile

    with tempfile.TemporaryDirectory(prefix="sach-troi-agent-benchmark-") as temp_dir:
        sqlite_runner = make_sqlite_restart_runner(
            expected_plan, Path(temp_dir) / "checkpoints.sqlite"
        )
        results = [
            measure("python-baseline", run_python_baseline, args.iterations),
            measure("pydantic-ai-testmodel", run_pydantic_ai, args.iterations),
            measure(
                "langgraph-checkpoint-human-approval",
                make_langgraph_runner(expected_plan),
                args.iterations,
            ),
            measure(
                "langgraph-plus-pydantic-ai",
                make_langgraph_runner(run_pydantic_ai),
                args.iterations,
            ),
            measure(
                "langgraph-sqlite-persist-close-reopen-resume",
                sqlite_runner,
                args.iterations,
            ),
        ]
    report = {
        "format": "SACH_TROI_AGENT_ORCHESTRATION_BENCHMARK_V1",
        "synthetic_only": True,
        "network_calls": 0,
        "real_model_inference": False,
        "provider_test_model": True,
        "private_or_learner_data": False,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "os": os.name,
        "packages": {
            "langgraph": version("langgraph"),
            "pydantic-ai": version("pydantic-ai"),
            "pydantic": version("pydantic"),
            "langgraph-checkpoint-sqlite": version("langgraph-checkpoint-sqlite"),
        },
        "results": results,
        "decision_rule": (
            "No adoption on latency alone; require correctness, measurable workflow "
            "value, acceptable dependency footprint, Windows/Linux compatibility "
            "and human review."
        ),
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0 if all(row["passed"] for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
