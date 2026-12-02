"""SÁCH TRỜI's isolated LangGraph learning-workflow pilot.

This module proposes work; it never writes learner progress, Notion, Dropbox,
the question bank, or Cloudflare. Every publish-like action remains a human
review proposal for a separate, explicitly authorized adapter.
"""
from __future__ import annotations

from typing import Any, Callable, Literal, TypedDict

from pydantic import BaseModel, Field
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from tutor_policy import TutorTurnInput, decide_tutor_turn


class SourceEvidence(BaseModel):
    source_ref: str = Field(min_length=1)
    locator: str = Field(min_length=1)
    review_status: Literal["APPROVED", "PENDING_HUMAN", "REJECTED"]


class LearnerContext(BaseModel):
    """Strict allowlist for minimal progress metadata; never accept opaque payloads."""
    model_config = {"extra": "forbid", "populate_by_name": True, "strict": True}

    topic_id: str | None = Field(default=None, min_length=1, max_length=160)
    title: str | None = Field(default=None, max_length=300)
    map_name: str | None = Field(default=None, alias="map", max_length=200)
    light_level: int | None = Field(default=None, ge=0, le=5)
    forget_count: int | None = Field(default=None, ge=0)
    learned: bool | None = None
    status: str | None = Field(default=None, max_length=100)
    revision: int | None = Field(default=None, ge=0)


class LearningRequest(BaseModel):
    task_id: str = Field(min_length=1)
    topic_id: str = Field(min_length=1)
    objective: str = Field(min_length=1)
    source_evidence: list[SourceEvidence] = Field(min_length=1)
    # Canonical progress snapshot only; source evidence remains independently required.
    learner_context: LearnerContext = Field(default_factory=LearnerContext)


class LearningPlan(BaseModel):
    action: Literal["teach_one_mcq", "review_mistake", "source_review"]
    summary: str = Field(min_length=1)
    source_refs: list[str] = Field(min_length=1)
    requires_human_review: bool = True
    questions_per_turn: Literal[1] = 1
    hint_before_answer: Literal[True] = True
    explain_after_failed_attempts: Literal[3] = 3


class WorkflowState(TypedDict, total=False):
    request: dict[str, Any]
    plan: dict[str, Any]
    approved: bool
    blocked_reason: str
    status: str
    event_proposal: dict[str, Any]
    review_schedule: dict[str, Any]


PlanProvider = Callable[[LearningRequest], LearningPlan]
SourceAttestationVerifier = Callable[[LearningRequest], bool]


def pydantic_ai_test_planner(request: LearningRequest) -> LearningPlan:
    """Offline Pydantic AI adapter for CI/demo only; no model or network calls."""
    from pydantic_ai import Agent
    from pydantic_ai.models.test import TestModel

    refs = [item.source_ref for item in request.source_evidence]
    expected = {
        "action": "teach_one_mcq",
        "summary": "Draft one source-grounded MCQ for human review.",
        "source_refs": refs,
        "requires_human_review": True,
    }
    agent = Agent("test", output_type=LearningPlan)
    result = agent.run_sync(
        f"Create a learning plan for topic {request.topic_id}.",
        model=TestModel(custom_output_args=expected),
    )
    return result.output


def _validate_source(request: LearningRequest) -> str | None:
    if not request.source_evidence:
        return "No source evidence supplied."
    rejected = [item.source_ref for item in request.source_evidence if item.review_status != "APPROVED"]
    if rejected:
        return "Source evidence is not approved: " + ", ".join(rejected)
    return None


def build_learning_graph(
    plan_provider: PlanProvider,
    *,
    source_attestation_verifier: SourceAttestationVerifier,
    checkpointer: Any | None = None,
):
    """Build a graph with a mandatory trusted source-verification boundary.

    The verifier must be supplied by trusted server-side application wiring. A
    client-provided reviewer name or APPROVED status is not an attestation.
    """
    if not callable(source_attestation_verifier):
        raise ValueError("A trusted source_attestation_verifier is required.")

    def validate_source(state: WorkflowState) -> dict[str, Any]:
        request = LearningRequest.model_validate(state["request"])
        reason = _validate_source(request)
        if reason:
            return {"blocked_reason": reason, "status": "BLOCKED_SOURCE_REVIEW"}
        try:
            verified = source_attestation_verifier(request)
        except Exception:
            verified = False
        if verified is not True:
            return {
                "blocked_reason": "Trusted source attestation verification failed.",
                "status": "BLOCKED_SOURCE_REVIEW",
            }
        return {"status": "SOURCE_VERIFIED"}

    def create_plan(state: WorkflowState) -> dict[str, Any]:
        request = LearningRequest.model_validate(state["request"])
        plan = plan_provider(request)
        plan = LearningPlan.model_validate(plan)
        allowed_refs = {item.source_ref for item in request.source_evidence}
        if not set(plan.source_refs).issubset(allowed_refs):
            raise ValueError("Plan cites a source not present in the verified request.")
        if not plan.requires_human_review:
            raise ValueError("Learning plans must require human review.")
        plan_payload = plan.model_dump()
        plan_payload["initial_tutor_turn"] = decide_tutor_turn(TutorTurnInput()).model_dump()
        return {"plan": plan_payload, "status": "AWAITING_HUMAN_APPROVAL"}

    def human_approval(state: WorkflowState) -> dict[str, Any]:
        decision = interrupt({
            "kind": "SACH_TROI_LEARNING_PLAN_REVIEW",
            "task_id": state["request"]["task_id"],
            "topic_id": state["request"]["topic_id"],
            "plan": state["plan"],
            "warning": "Approval permits creating a proposal only; it does not write learner progress.",
        })
        if not isinstance(decision, dict) or type(decision.get("approved")) is not bool:
            raise ValueError("Human approval decision must contain a boolean approved value.")
        return {"approved": decision["approved"]}

    def route_after_approval(state: WorkflowState) -> str:
        return "propose" if state.get("approved") else "reject"

    def propose_event(state: WorkflowState) -> dict[str, Any]:
        request = LearningRequest.model_validate(state["request"])
        proposal = {
            "event_type": "LEARNING_ACTION_PROPOSED",
            "task_id": request.task_id,
            "topic_id": request.topic_id,
            "objective": request.objective,
            "plan": state["plan"],
            "source_evidence": [item.model_dump() for item in request.source_evidence],
            "persistence": "NOT_WRITTEN",
            "requires_separate_authorized_commit": True,
        }
        review_schedule = state.get("review_schedule")
        if review_schedule is not None:
            from datetime import datetime
            from fsrs_adapter import recommend_next_review, validate_recommendation_payload

            reviewed_at = datetime.fromisoformat(
                review_schedule["reviewed_at"].replace("Z", "+00:00")
            )
            recommendation = recommend_next_review(
                review_schedule.get("card_json"),
                int(review_schedule["rating"]),
                reviewed_at=reviewed_at,
            )
            validate_recommendation_payload(recommendation)
            proposal["review_schedule_recommendation"] = recommendation
        return {"event_proposal": proposal, "status": "PROPOSED_NOT_WRITTEN"}

    def reject(state: WorkflowState) -> dict[str, Any]:
        return {"status": "REJECTED_BY_HUMAN", "event_proposal": {}}

    graph = StateGraph(WorkflowState)
    graph.add_node("validate_source", validate_source)
    graph.add_node("create_plan", create_plan)
    graph.add_node("human_approval", human_approval)
    graph.add_node("propose_event", propose_event)
    graph.add_node("reject", reject)
    graph.add_edge(START, "validate_source")
    graph.add_conditional_edges(
        "validate_source",
        lambda state: "blocked" if state.get("blocked_reason") else "plan",
        {"blocked": END, "plan": "create_plan"},
    )
    graph.add_edge("create_plan", "human_approval")
    graph.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {"propose": "propose_event", "reject": "reject"},
    )
    graph.add_edge("propose_event", END)
    graph.add_edge("reject", END)
    return graph.compile(checkpointer=checkpointer or InMemorySaver())


def start_learning_request(
    app: Any,
    request: LearningRequest,
    *,
    thread_id: str,
    review_schedule: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Start a request; optional explicit FSRS input is only a recommendation request."""
    state: dict[str, Any] = {"request": request.model_dump()}
    if review_schedule is not None:
        if set(review_schedule) != {"card_json", "rating", "reviewed_at"}:
            raise ValueError("review_schedule requires exactly card_json, rating and reviewed_at")
        state["review_schedule"] = review_schedule
    return app.invoke(
        state,
        {"configurable": {"thread_id": thread_id}},
    )


def resume_learning_request(app: Any, *, thread_id: str, approved: bool) -> dict[str, Any]:
    """Resume a paused request. Approval creates a proposal, never a data write."""
    if type(approved) is not bool:
        raise ValueError("approved must be a boolean.")
    return app.invoke(
        Command(resume={"approved": approved}),
        {"configurable": {"thread_id": thread_id}},
    )
