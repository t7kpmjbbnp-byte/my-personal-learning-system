from datetime import datetime, timezone
import hashlib
import json

import pytest
from fsrs import Card

from fsrs_adapter import recommend_next_review, validate_recommendation_payload
from source_adapter import build_learning_request_from_source_artifacts, load_approved_source_evidence
from runtime import build_learning_graph, pydantic_ai_test_planner, resume_learning_request, start_learning_request
from langgraph.checkpoint.memory import InMemorySaver
from tutor_policy import TutorTurnInput, decide_tutor_turn


def synthetic_source_verifier(learning_request):
    return all(
        item.review_status == "APPROVED" and item.source_ref.startswith("SRC-")
        for item in learning_request.source_evidence
    )


def test_tutor_asks_one_question_and_hints_before_revealing():
    first = decide_tutor_turn(TutorTurnInput())
    second = decide_tutor_turn(TutorTurnInput(failed_attempts=1))
    third = decide_tutor_turn(TutorTurnInput(failed_attempts=2, hints_already_given=1))
    fourth = decide_tutor_turn(TutorTurnInput(failed_attempts=3, hints_already_given=2))
    assert [x.questions_this_turn for x in (first, second, third, fourth)] == [1, 1, 1, 1]
    assert first.action == "ask_one_mcq" and first.reveal_answer is False
    assert second.action == "give_targeted_hint_and_reask" and second.reveal_answer is False
    assert third.action == "give_targeted_hint_and_reask" and third.reveal_answer is False
    assert fourth.action == "explain_then_retest" and fourth.reveal_answer is True


def test_fsrs_returns_due_date_proposal_without_mastery_side_effects():
    result = recommend_next_review(
        Card().to_json(),
        3,
        reviewed_at=datetime(2026, 12, 2, 1, 0, tzinfo=timezone.utc),
    )
    validate_recommendation_payload(result)
    assert result["algorithm"] == "FSRS-6"
    assert result["persistence"] == "PROPOSAL_ONLY"
    assert result["mastery_mutation"] is False
    assert result["brightness_mutation"] is False
    assert result["forget_count_mutation"] is False
    assert result["event_log_mutation"] is False


def test_fsrs_rejects_naive_datetime_and_invalid_rating():
    with pytest.raises(ValueError, match="UTC"):
        recommend_next_review(None, 3, reviewed_at=datetime(2026, 12, 2, 1, 0))
    with pytest.raises(ValueError, match="rating"):
        recommend_next_review(None, 9, reviewed_at=datetime(2026, 12, 2, 1, 0, tzinfo=timezone.utc))


def test_source_adapter_requires_matching_explicit_human_approval(tmp_path):
    units = [{
        "source_id": "SRC-SYNTHETIC-001",
        "source_version": "a" * 64,
        "unit_id": "U001",
        "content_type": "text",
        "content": "Synthetic educational text.",
        "locator": {"kind": "page", "page": 1},
    }]
    units_path = tmp_path / "source-units.jsonl"
    units_path.write_text(json.dumps(units[0]) + "\n", encoding="utf-8")
    units_hash = hashlib.sha256(
        json.dumps(units, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    sidecar = {
        "format": "SACH_TROI_SOURCE_ENGINE_REVIEW_BRIDGE_V1",
        "source_id": "SRC-SYNTHETIC-001",
        "source_version_sha256": "a" * 64,
        "source_units_sha256": units_hash,
        "approval_status": "PENDING_HUMAN",
    }
    sidecar_path = tmp_path / "report.review.json"
    sidecar_path.write_text(json.dumps(sidecar), encoding="utf-8")
    attestation_path = tmp_path / "approval.json"
    attestation = {
        "decision": "APPROVED",
        "source_id": sidecar["source_id"],
        "source_version_sha256": sidecar["source_version_sha256"],
        "source_units_sha256": units_hash,
        "reviewer": "synthetic-reviewer",
        "reviewed_at": "2026-12-02T01:00:00Z",
    }
    attestation_path.write_text(json.dumps(attestation), encoding="utf-8")

    evidence = load_approved_source_evidence(sidecar_path, units_path, attestation_path)
    assert len(evidence) == 1
    assert evidence[0].source_ref == "SRC-SYNTHETIC-001:U001"
    assert evidence[0].review_status == "APPROVED"

    attestation["source_units_sha256"] = "0" * 64
    attestation_path.write_text(json.dumps(attestation), encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprint"):
        load_approved_source_evidence(sidecar_path, units_path, attestation_path)



def _write_source_fixture(tmp_path, *, decision="APPROVED"):
    units = [{
        "source_id": "SRC-E2E-001",
        "source_version": "b" * 64,
        "unit_id": "PAGE-001",
        "content_type": "text",
        "content": "Synthetic source content for a learning workflow test.",
        "locator": {"kind": "page", "page": 1},
    }]
    units_path = tmp_path / "source-units.jsonl"
    units_path.write_text(json.dumps(units[0]) + "\n", encoding="utf-8")
    units_hash = hashlib.sha256(
        json.dumps(units, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    sidecar = {
        "format": "SACH_TROI_SOURCE_ENGINE_REVIEW_BRIDGE_V1",
        "source_id": "SRC-E2E-001",
        "source_version_sha256": "b" * 64,
        "source_units_sha256": units_hash,
        "approval_status": "PENDING_HUMAN",
    }
    sidecar_path = tmp_path / "source.review.json"
    sidecar_path.write_text(json.dumps(sidecar), encoding="utf-8")
    attestation_path = tmp_path / "human-attestation.json"
    attestation_path.write_text(json.dumps({
        "decision": decision,
        "source_id": "SRC-E2E-001",
        "source_version_sha256": "b" * 64,
        "source_units_sha256": units_hash,
        "reviewer": "synthetic-human-reviewer",
        "reviewed_at": "2026-12-02T01:00:00Z",
    }), encoding="utf-8")
    return sidecar_path, units_path, attestation_path


def test_source_engine_to_graph_human_approval_end_to_end(tmp_path):
    sidecar, units, attestation = _write_source_fixture(tmp_path)
    learning_request = build_learning_request_from_source_artifacts(
        task_id="e2e-source-task",
        topic_id="synthetic-topic",
        objective="Create one source-grounded practice MCQ.",
        sidecar_path=sidecar,
        units_path=units,
        attestation_path=attestation,
    )
    app = build_learning_graph(pydantic_ai_test_planner, source_attestation_verifier=synthetic_source_verifier, checkpointer=InMemorySaver())
    paused = start_learning_request(app, learning_request, thread_id="source-e2e-approved")
    assert paused["status"] == "AWAITING_HUMAN_APPROVAL"
    assert paused["plan"]["source_refs"] == ["SRC-E2E-001:PAGE-001"]
    assert "event_proposal" not in paused

    resumed = resume_learning_request(app, thread_id="source-e2e-approved", approved=True)
    assert resumed["status"] == "PROPOSED_NOT_WRITTEN"
    assert resumed["event_proposal"]["persistence"] == "NOT_WRITTEN"
    assert resumed["event_proposal"]["source_evidence"][0]["source_ref"] == "SRC-E2E-001:PAGE-001"


def test_source_engine_rejected_attestation_never_enters_graph(tmp_path):
    sidecar, units, attestation = _write_source_fixture(tmp_path, decision="REJECTED")
    with pytest.raises(ValueError, match="explicit human approval"):
        build_learning_request_from_source_artifacts(
            task_id="e2e-rejected-task",
            topic_id="synthetic-topic",
            objective="This must never reach the planner.",
            sidecar_path=sidecar,
            units_path=units,
            attestation_path=attestation,
        )
