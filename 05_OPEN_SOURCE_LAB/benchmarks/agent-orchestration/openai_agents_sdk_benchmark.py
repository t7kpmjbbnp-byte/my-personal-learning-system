#!/usr/bin/env python3
"""Offline OpenAI Agents SDK orchestration benchmark for SÁCH TRỜI.

Exercises the SDK's real tool-call and human-approval path with ScriptedModel.
No provider API, network, external tool, or learner data is used.
"""
from __future__ import annotations

import json
import platform
import statistics
import sys
import time
from importlib.metadata import version

from agents import Agent, RunConfig, Runner
from agents.decorators import tool
from agents.testing import ScriptedModel, assistant_message, function_call

EXPECTED = {
    "operation_id": "synthetic-op-001",
    "idempotency_key": "synthetic-key-001",
    "amount": 42,
}


async def exercise_approval(decision: str) -> dict:
    """Run one approval/rejection cycle and return observable evidence."""
    effects: dict[str, dict] = {}
    events: list[str] = []

    @tool(needs_approval=True)
    def apply_synthetic_change(
        operation_id: str, idempotency_key: str, amount: int
    ) -> str:
        """Apply a synthetic change after explicit human approval."""
        events.append("tool_executed")
        # Demonstrate an idempotency guard at the side-effect boundary.
        effects.setdefault(
            idempotency_key,
            {"operation_id": operation_id, "amount": amount},
        )
        return f"accepted:{operation_id}"

    model = ScriptedModel(
        [
            [
                function_call(
                    "apply_synthetic_change",
                    EXPECTED,
                    call_id="synthetic_call_001",
                )
            ],
            [assistant_message("workflow-finished")],
        ]
    )
    agent = Agent(
        name="SACH_TROI synthetic coordinator",
        instructions="Route the synthetic request to the approved specialist tool.",
        model=model,
        tools=[apply_synthetic_change],
    )
    config = RunConfig(tracing_disabled=True)

    events.append("request_received")
    first = await Runner.run(
        agent,
        "Process the synthetic operation and request human approval.",
        run_config=config,
    )
    events.append("approval_requested")
    assert len(first.interruptions) == 1, "expected exactly one approval interruption"
    interruption = first.interruptions[0]
    assert interruption.tool_name == "apply_synthetic_change"
    assert effects == {}, "side effect occurred before human decision"

    state = first.to_state()
    if decision == "approve":
        state.approve(interruption)
    elif decision == "reject":
        state.reject(interruption)
    else:
        raise ValueError(f"unsupported decision: {decision}")

    events.append(f"human_{decision}")
    assert effects == {}, "approval decision must not execute tool before resume"
    resumed = await Runner.run(agent, state, run_config=config)
    events.append("workflow_resumed")
    model.assert_complete()

    expected_effects = {EXPECTED["idempotency_key"]: {
        "operation_id": EXPECTED["operation_id"],
        "amount": EXPECTED["amount"],
    }} if decision == "approve" else {}
    assert effects == expected_effects, (effects, expected_effects)
    assert len(effects) <= 1, "duplicate side effect detected"
    assert resumed.final_output == "workflow-finished"
    assert events.index("approval_requested") < events.index(f"human_{decision}")
    assert events.index(f"human_{decision}") < events.index("workflow_resumed")
    if decision == "approve":
        assert events.count("tool_executed") == 1
    else:
        assert "tool_executed" not in events

    return {
        "decision": decision,
        "passed": True,
        "interruptions": len(first.interruptions),
        "tool_effect_count": len(effects),
        "events": events,
        "model_calls": len(model.calls),
    }


async def main() -> int:
    iterations = 5
    durations: list[float] = []
    results: list[dict] = []
    for _ in range(iterations):
        start = time.perf_counter()
        approved = await exercise_approval("approve")
        rejected = await exercise_approval("reject")
        durations.append((time.perf_counter() - start) * 1000)
        results.append({"approve": approved, "reject": rejected})

    report = {
        "format": "SACH_TROI_OPENAI_AGENTS_SDK_BENCHMARK_V1",
        "synthetic_only": True,
        "network_calls": 0,
        "live_model_inference": False,
        "tracing_disabled": True,
        "private_or_learner_data": False,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "package": "openai-agents",
        "package_version": version("openai-agents"),
        "iterations": iterations,
        "p50_ms_approve_plus_reject": round(statistics.median(durations), 3),
        "all_passed": all(
            row[key]["passed"]
            for row in results
            for key in ("approve", "reject")
        ),
        "results": results,
        "limitations": [
            "ScriptedModel validates SDK-owned orchestration, not model reasoning quality.",
            "This test exercises in-process RunState approval/resume, not durable process-restart persistence.",
            "The synthetic idempotency guard is local to this test and is not a production transaction guarantee.",
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    import asyncio
    raise SystemExit(asyncio.run(main()))
