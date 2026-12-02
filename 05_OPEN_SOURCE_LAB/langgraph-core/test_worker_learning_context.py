import pytest

from runtime import LearningRequest, SourceEvidence
from worker_read_adapter import WorkerReadClient
from worker_learning_context import with_worker_progress


def _request(topic_id="cls-tieu-hoa"):
    return LearningRequest(
        task_id="context-test",
        topic_id=topic_id,
        objective="Review the topic",
        source_evidence=[
            SourceEvidence(
                source_ref="verified-source:page-1",
                locator="page:1",
                review_status="APPROVED",
            )
        ],
    )


def _snapshot(topic_id="cls-tieu-hoa"):
    raw = {
        "topicId": topic_id,
        "title": "CLS Tiêu hóa",
        "map": "Nội cơ sở",
        "lightLevel": 3,
        "forgetCount": 1,
        "learned": True,
        "status": "Đang học",
        "revision": 9,
        "payloadValid": True,
        "payload": {"appRecord": {"level": 3, "privateExtra": "not for model"}},
    }
    return WorkerReadClient(
        "https://worker.example", "token",
        transport=lambda *_: {"states": [raw], "hasMore": False, "nextCursor": None},
    ).get_topic_snapshot(topic_id)


def test_progress_context_attaches_only_to_matching_topic_and_keeps_sources():
    original = _request()
    enriched = with_worker_progress(original, _snapshot())
    assert enriched.topic_id == original.topic_id
    assert enriched.learner_context.model_dump(by_alias=True, exclude_none=True) == {
        "topic_id": "cls-tieu-hoa",
        "title": "CLS Tiêu hóa",
        "map": "Nội cơ sở",
        "light_level": 3,
        "forget_count": 1,
        "learned": True,
        "status": "Đang học",
        "revision": 9,
    }
    assert [item.source_ref for item in enriched.source_evidence] == ["verified-source:page-1"]
    assert original.learner_context.model_dump(exclude_none=True) == {}


def test_progress_context_rejects_cross_topic_attachment():
    with pytest.raises(ValueError, match="does not match"):
        with_worker_progress(_request("topic-a"), _snapshot("topic-b"))


def test_learner_context_rejects_unapproved_or_unbounded_fields():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        LearningRequest(
            task_id="bad-context",
            topic_id="topic-a",
            objective="Review",
            source_evidence=[SourceEvidence(
                source_ref="verified-source:page-1",
                locator="page:1",
                review_status="APPROVED",
            )],
            learner_context={"privateExtra": "must not reach model"},
        )

    with pytest.raises(ValidationError):
        LearningRequest(
            task_id="bad-level",
            topic_id="topic-a",
            objective="Review",
            source_evidence=[SourceEvidence(
                source_ref="verified-source:page-1",
                locator="page:1",
                review_status="APPROVED",
            )],
            learner_context={"topic_id": "topic-a", "light_level": 99},
        )
