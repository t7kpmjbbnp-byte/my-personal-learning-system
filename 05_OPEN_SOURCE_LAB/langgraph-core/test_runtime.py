import pytest

from datetime import datetime, timezone

from fsrs import Card
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from runtime import (
    LearningPlan,
    LearningRequest,
    SourceEvidence,
    build_learning_graph,
    pydantic_ai_test_planner,
    resume_learning_request,
    start_learning_request,
)


def synthetic_source_verifier(learning_request):
    return all(
        item.review_status == "APPROVED" and item.source_ref.startswith("SRC-SYNTHETIC-")
        for item in learning_request.source_evidence
    )


def request(status="APPROVED"):
    return LearningRequest(
        task_id="synthetic-task-001",
        topic_id="synthetic-topic-001",
        objective="Practice one clinical reasoning question.",
        source_evidence=[
            SourceEvidence(
                source_ref="SRC-SYNTHETIC-001",
                locator="page:1",
                review_status=status,
            )
        ],
    )


def test_unapproved_source_blocks_before_agent_or_interrupt():
    app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    result = start_learning_request(app, request("PENDING_HUMAN"), thread_id="pending-source")
    assert result["status"] == "BLOCKED_SOURCE_REVIEW"
    assert "SRC-SYNTHETIC-001" in result["blocked_reason"]
    assert "__interrupt__" not in result


def test_approval_resumes_and_only_creates_non_persistent_proposal():
    app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    paused = start_learning_request(app, request(), thread_id="approved-task")
    assert paused["status"] == "AWAITING_HUMAN_APPROVAL"
    assert paused["plan"]["action"] == "teach_one_mcq"
    assert paused["plan"]["questions_per_turn"] == 1
    assert paused["plan"]["initial_tutor_turn"]["action"] == "ask_one_mcq"
    assert paused["plan"]["initial_tutor_turn"]["reveal_answer"] is False
    assert "__interrupt__" in paused
    assert "event_proposal" not in paused

    resumed = resume_learning_request(app, thread_id="approved-task", approved=True)
    assert resumed["status"] == "PROPOSED_NOT_WRITTEN"
    assert resumed["event_proposal"]["persistence"] == "NOT_WRITTEN"
    assert resumed["event_proposal"]["topic_id"] == "synthetic-topic-001"
    assert resumed["event_proposal"]["requires_separate_authorized_commit"] is True


def test_rejection_never_creates_learning_event():
    app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    start_learning_request(app, request(), thread_id="rejected-task")
    resumed = resume_learning_request(app, thread_id="rejected-task", approved=False)
    assert resumed["status"] == "REJECTED_BY_HUMAN"
    assert resumed["event_proposal"] == {}


def test_plan_cannot_reference_unprovided_source():
    def bad_planner(_request):
        return LearningPlan(
            action="teach_one_mcq",
            summary="Synthetic invalid plan.",
            source_refs=["NOT-IN-REQUEST"],
            requires_human_review=True,
        )

    app = build_learning_graph(bad_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    try:
        start_learning_request(app, request(), thread_id="bad-source-ref")
    except ValueError as exc:
        assert "not present" in str(exc)
    else:
        raise AssertionError("Unprovided source reference was accepted")



def test_graph_attaches_fsrs_recommendation_only_after_human_approval():
    app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    paused = start_learning_request(
        app,
        request(),
        thread_id="fsrs-review-proposal",
        review_schedule={
            "card_json": Card().to_json(),
            "rating": 3,
            "reviewed_at": "2026-12-02T01:00:00Z",
        },
    )
    assert paused["status"] == "AWAITING_HUMAN_APPROVAL"
    assert "event_proposal" not in paused

    resumed = resume_learning_request(app, thread_id="fsrs-review-proposal", approved=True)
    recommendation = resumed["event_proposal"]["review_schedule_recommendation"]
    assert recommendation["persistence"] == "PROPOSAL_ONLY"
    assert recommendation["mastery_mutation"] is False
    assert recommendation["event_log_mutation"] is False
    assert recommendation["due_at"]


def test_graph_rejects_incomplete_fsrs_input():
    app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    try:
        start_learning_request(
            app,
            request(),
            thread_id="invalid-fsrs-input",
            review_schedule={"rating": 3},
        )
    except ValueError as exc:
        assert "exactly" in str(exc)
    else:
        raise AssertionError("Incomplete FSRS input was accepted")



def test_sqlite_checkpoint_resumes_after_reopening_database(tmp_path):
    database = tmp_path / "learning-checkpoints.sqlite"
    with SqliteSaver.from_conn_string(str(database)) as saver:
        app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=saver)
        paused = start_learning_request(app, request(), thread_id="sqlite-restart-task")
        assert paused["status"] == "AWAITING_HUMAN_APPROVAL"
        assert "__interrupt__" in paused

    # Reopen the same on-disk checkpoint store with a fresh saver/graph instance.
    with SqliteSaver.from_conn_string(str(database)) as reopened_saver:
        reopened_app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=reopened_saver)
        resumed = resume_learning_request(
            reopened_app, thread_id="sqlite-restart-task", approved=True
        )

    assert resumed["status"] == "PROPOSED_NOT_WRITTEN"
    assert resumed["event_proposal"]["persistence"] == "NOT_WRITTEN"
    assert resumed["event_proposal"]["requires_separate_authorized_commit"] is True

def test_resume_rejects_non_boolean_approval_values():
    app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    start_learning_request(app, request(), thread_id="strict-approval-bool")

    for invalid in ("false", 0, 1, None):
        try:
            resume_learning_request(
                app, thread_id="strict-approval-bool", approved=invalid
            )
        except ValueError as exc:
            assert "boolean" in str(exc)
        else:
            raise AssertionError(f"Non-boolean approval was accepted: {invalid!r}")

    # Also protect the graph boundary if a caller bypasses the public helper.
    try:
        app.invoke(
            Command(resume={"approved": "false"}),
            {"configurable": {"thread_id": "strict-approval-bool"}},
        )
    except ValueError as exc:
        assert "boolean approved" in str(exc)
    else:
        raise AssertionError("Graph accepted a string as an approval decision")



def test_missing_or_untrusted_source_attestation_fails_closed():
    try:
        build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=None)
    except ValueError as exc:
        assert "required" in str(exc)
    else:
        raise AssertionError("Graph was built without a trusted source verifier")

    def verifier_returns_truthy_non_boolean(_request):
        return "yes"

    app = build_learning_graph(
        pydantic_ai_test_planner,
        source_attestation_verifier=verifier_returns_truthy_non_boolean,
        checkpointer=InMemorySaver(),
    )
    result = start_learning_request(app, request(), thread_id="non-bool-source-verifier")
    assert result["status"] == "BLOCKED_SOURCE_REVIEW"
    assert "verification failed" in result["blocked_reason"]


def test_source_verifier_exception_fails_closed():
    def broken_verifier(_request):
        raise RuntimeError("synthetic verifier outage")

    app = build_learning_graph(
        pydantic_ai_test_planner,
        source_attestation_verifier=broken_verifier,
        checkpointer=InMemorySaver(),
    )
    result = start_learning_request(app, request(), thread_id="verifier-outage")
    assert result["status"] == "BLOCKED_SOURCE_REVIEW"


def test_learner_context_rejects_unapproved_payload_fields_and_invalid_mastery():
    from pydantic import ValidationError
    from runtime import LearnerContext

    with pytest.raises(ValidationError):
        LearnerContext.model_validate({"topic_id": "topic-a", "privateExtra": "not allowed"})
    with pytest.raises(ValidationError):
        LearnerContext.model_validate({"topic_id": "topic-a", "light_level": 99})
