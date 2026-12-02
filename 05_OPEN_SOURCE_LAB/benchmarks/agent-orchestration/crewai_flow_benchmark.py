#!/usr/bin/env python3
"""Offline CrewAI Flow pause/resume and concurrency-regression probe.

No Crew, LLM, API key, model provider, network, or learner data is used.
This deliberately separates linear approval from the known concurrent-join risk.
"""
from __future__ import annotations

import contextlib
import io
import json
import platform
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

from crewai.flow import HumanFeedbackPending, HumanFeedbackProvider, human_feedback
from crewai.flow.flow import Flow, and_, listen, start
from crewai.flow.persistence import SQLiteFlowPersistence


class SyntheticApprovalProvider(HumanFeedbackProvider):
    def request_feedback(self, context, flow):
        raise HumanFeedbackPending(context=context)


def run_linear_case(decision: str, db_path: Path) -> dict:
    persistence = SQLiteFlowPersistence(str(db_path))
    provider = SyntheticApprovalProvider()

    class LinearApprovalFlow(Flow):
        @start()
        def begin(self):
            self.state["operation_id"] = "synthetic-op-001"
            return "synthetic draft"

        @listen(begin)
        @human_feedback(
            message="Approve synthetic operation?",
            provider=provider,
        )
        def review(self, draft):
            return draft

        @listen(review)
        def finalize(self, result):
            self.state["decision"] = result.feedback
            self.state["effect_count"] = 1 if result.feedback == "approved" else 0

    try:
        with contextlib.redirect_stdout(io.StringIO()):
            first = LinearApprovalFlow(persistence=persistence).kickoff()
            if not isinstance(first, HumanFeedbackPending):
                raise AssertionError(
                    f"expected HumanFeedbackPending, got {type(first).__name__}"
                )
            resumed = LinearApprovalFlow.from_pending(
                first.context.flow_id, persistence
            )
            resumed.resume(decision)
            state = {
                key: value
                for key, value in resumed.state.items()
                if key != "id"
            }
            expected_count = 1 if decision == "approved" else 0
            assert state.get("decision") == decision, state
            assert state.get("effect_count") == expected_count, state
        return {
            "passed": True,
            "decision": decision,
            "effect_count": state["effect_count"],
            "state": state,
        }
    except Exception as exc:
        return {
            "passed": False,
            "decision": decision,
            "error": f"{type(exc).__name__}: {exc}",
        }


def run_parallel_join_case(db_path: Path) -> dict:
    persistence = SQLiteFlowPersistence(str(db_path))
    provider = SyntheticApprovalProvider()

    class ParallelReviewFlow(Flow):
        @start()
        def begin(self):
            return "synthetic draft"

        @listen(begin)
        @human_feedback(
            message="Approve synthetic operation?",
            provider=provider,
        )
        def review(self, draft):
            return draft

        @listen(begin)
        def enrich(self):
            # Widen the race window from the public CrewAI regression report.
            time.sleep(0.05)
            self.state["enriched"] = True

        @listen(review)
        def record_review(self, result):
            self.state["review"] = result.feedback

        @listen(and_(record_review, enrich))
        def publish(self):
            self.state["published"] = True

    try:
        with contextlib.redirect_stdout(io.StringIO()):
            first = ParallelReviewFlow(persistence=persistence).kickoff()
            if not isinstance(first, HumanFeedbackPending):
                raise AssertionError(
                    f"expected HumanFeedbackPending, got {type(first).__name__}"
                )
            resumed = ParallelReviewFlow.from_pending(
                first.context.flow_id, persistence
            )
            resumed.resume("approved")
            state = {
                key: value
                for key, value in resumed.state.items()
                if key != "id"
            }
            passed = (
                state.get("review") == "approved"
                and state.get("enriched") is True
                and state.get("published") is True
            )
        return {
            "passed": passed,
            "review": state.get("review"),
            "enriched": state.get("enriched", False),
            "published": state.get("published", False),
            "state": state,
        }
    except Exception as exc:
        return {
            "passed": False,
            "error": f"{type(exc).__name__}: {exc}",
        }


def main() -> int:
    iterations = 5
    linear_results: list[dict] = []
    parallel_results: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="sach-troi-crewai-") as tmp:
        root = Path(tmp)
        for index in range(iterations):
            linear_results.append({
                "approve": run_linear_case(
                    "approved", root / f"linear-approve-{index}.sqlite"
                ),
                "reject": run_linear_case(
                    "rejected", root / f"linear-reject-{index}.sqlite"
                ),
            })
            parallel_results.append(
                run_parallel_join_case(root / f"parallel-{index}.sqlite")
            )

    linear_passed = all(
        row[decision]["passed"]
        for row in linear_results
        for decision in ("approve", "reject")
    )
    parallel_passed = all(row["passed"] for row in parallel_results)
    report = {
        "format": "SACH_TROI_CREWAI_FLOW_BENCHMARK_V1",
        "synthetic_only": True,
        "network_calls": 0,
        "live_model_inference": False,
        "private_or_learner_data": False,
        "checkpoint_backend": "SQLiteFlowPersistence in temporary directory",
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "package": "crewai",
        "package_version": version("crewai"),
        "iterations": iterations,
        "benchmark_completed": True,
        "linear_approval_passed": linear_passed,
        "parallel_pause_join_passed": parallel_passed,
        "candidate_passed_all_checks": linear_passed and parallel_passed,
        "linear_results": linear_results,
        "parallel_join_results": parallel_results,
        "limitations": [
            "No Crew agent, model reasoning, tools or provider adapters are exercised; this tests Flow orchestration.",
            "The parallel pause/join scenario is a regression probe for public issue #8439/#9290, not an assertion that those reports are necessarily still reproducible.",
            "Five iterations are a bounded smoke test, not a race-free concurrency proof.",
            "SQLite persistence is tested only on one local CI runner; no multi-process or cross-host durability claim.",
            "A green CI job means the probe completed and produced evidence; candidate_passed_all_checks must be inspected separately.",
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    # The probe must complete and publish evidence even if CrewAI exposes a
    # regression. Candidate acceptance is represented by the JSON fields above.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
