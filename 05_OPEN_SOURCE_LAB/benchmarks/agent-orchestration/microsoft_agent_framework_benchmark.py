#!/usr/bin/env python3
"""Offline Microsoft Agent Framework approval + checkpoint-resume benchmark.

Uses a deterministic custom Executor and FileCheckpointStorage. No model client,
Azure resource, network call, or learner data is involved.
"""
from __future__ import annotations

import asyncio
import json
import platform
import statistics
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

from agent_framework import (
    Executor,
    FileCheckpointStorage,
    WorkflowBuilder,
    WorkflowContext,
    handler,
    response_handler,
)


class ApprovalGate(Executor):
    def __init__(self, effects: list[str]) -> None:
        super().__init__(id="synthetic-approval-gate")
        self.effects = effects

    @handler
    async def request_approval(
        self, operation_id: str, ctx: WorkflowContext[str, str]
    ) -> None:
        await ctx.request_info(
            request_data={"operation_id": operation_id},
            response_type=bool,
        )

    @response_handler
    async def apply_decision(
        self,
        original_request: dict[str, str],
        response: bool,
        ctx: WorkflowContext[bool, str],
    ) -> None:
        operation_id = original_request["operation_id"]
        if response:
            # Synthetic side effect, guarded by operation ID.
            if operation_id not in self.effects:
                self.effects.append(operation_id)
            output = "approved"
        else:
            output = "rejected"
        await ctx.yield_output(output)


def build_workflow(effects: list[str]):
    gate = ApprovalGate(effects)
    return WorkflowBuilder(
        start_executor=gate,
        name="sach-troi-ms-agent-offline-approval",
    ).build()


async def run_case(decision: bool) -> dict:
    effects: list[str] = []
    events: list[str] = []
    with tempfile.TemporaryDirectory(prefix="sach-troi-ms-agent-") as tmp:
        storage = FileCheckpointStorage(Path(tmp) / "checkpoints")
        first_workflow = build_workflow(effects)

        events.append("request_received")
        first_events = [
            event
            async for event in first_workflow.run(
                "synthetic-op-001",
                checkpoint_storage=storage,
                stream=True,
            )
        ]
        requests = [
            event for event in first_events if event.type == "request_info"
        ]
        assert len(requests) == 1, (
            f"expected one pending request, got {[e.type for e in first_events]}"
        )
        request_id = requests[0].request_id
        assert requests[0].data == {"operation_id": "synthetic-op-001"}
        events.append("approval_requested")
        assert effects == [], "side effect occurred before human decision"

        checkpoint_ids = await storage.list_checkpoint_ids(
            workflow_name="sach-troi-ms-agent-offline-approval"
        )
        assert checkpoint_ids, "no checkpoint persisted while approval was pending"
        checkpoint_id = checkpoint_ids[-1]

        # Simulate a process restart: create a fresh workflow/executor instance,
        # then restore the pending request from the same checkpoint directory.
        second_workflow = build_workflow(effects)
        events.append("process_restarted")
        events.append("human_approve" if decision else "human_reject")
        # Restore first so the framework re-emits pending request events into
        # the fresh workflow instance. Then deliver the human response on that
        # restored instance; combining restore + response skipped pending context
        # in the pinned 1.26.0 runtime on both CI operating systems.
        restored_events = [
            event
            async for event in second_workflow.run(
                checkpoint_id=checkpoint_id,
                checkpoint_storage=storage,
                stream=True,
            )
        ]
        restored_requests = [
            event for event in restored_events if event.type == "request_info"
        ]
        assert len(restored_requests) == 1, (
            f"expected one restored pending request, got "
            f"{[event.type for event in restored_events]}"
        )
        # A restored request may receive a fresh runtime request ID. The
        # checkpoint contract is that the pending request and its payload are
        # restored, not that an ephemeral request ID survives process restart.
        restored_request_id = restored_requests[0].request_id
        assert restored_requests[0].data == {"operation_id": "synthetic-op-001"}
        response_events = [
            event
            async for event in second_workflow.run(
                responses={restored_request_id: decision},
                checkpoint_storage=storage,
                stream=True,
            )
        ]
        outputs = [
            event.data
            for event in response_events
            if event.type == "output"
        ]
        expected = "approved" if decision else "rejected"
        assert expected in outputs, (
            f"expected output {expected!r}, got {outputs!r}; "
            f"events={[e.type for e in response_events]}"
        )

    expected_effects = ["synthetic-op-001"] if decision else []
    assert effects == expected_effects, (effects, expected_effects)
    assert len(effects) <= 1, "duplicate side effect"
    events.append("workflow_resumed")
    return {
        "decision": "approve" if decision else "reject",
        "passed": True,
        "checkpoint_persisted": True,
        "fresh_workflow_instance": True,
        "tool_effect_count": len(effects),
        "events": events,
    }


async def main() -> int:
    iterations = 5
    durations: list[float] = []
    results: list[dict] = []
    for _ in range(iterations):
        start = time.perf_counter()
        approved = await run_case(True)
        rejected = await run_case(False)
        durations.append((time.perf_counter() - start) * 1000)
        results.append({"approve": approved, "reject": rejected})

    report = {
        "format": "SACH_TROI_MICROSOFT_AGENT_FRAMEWORK_BENCHMARK_V1",
        "synthetic_only": True,
        "network_calls": 0,
        "live_model_inference": False,
        "azure_resources": False,
        "private_or_learner_data": False,
        "checkpoint_backend": "local FileCheckpointStorage in temporary directory",
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "package": "agent-framework-core",
        "package_version": version("agent-framework-core"),
        "iterations": iterations,
        "p50_ms_approve_plus_reject": round(statistics.median(durations), 3),
        "all_passed": all(
            row[decision]["passed"]
            for row in results
            for decision in ("approve", "reject")
        ),
        "results": results,
        "limitations": [
            "Uses a deterministic custom Executor; no LLM agent reasoning or provider adapter is measured.",
            "Checkpoint persistence is tested only with a local temporary FileCheckpointStorage on one runner.",
            "Does not establish cross-host storage, multi-process concurrency, backup/restore or production security.",
            "The synthetic side-effect list is not a production transaction or idempotency service.",
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
