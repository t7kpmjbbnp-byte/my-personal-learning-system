"""Bind canonical Worker progress to a request without replacing source evidence.

This module is read-only. It never invents a missing topic or source locator.
"""
from __future__ import annotations

from runtime import LearnerContext, LearningRequest
from worker_read_adapter import WorkerTopicSnapshot


def with_worker_progress(
    request: LearningRequest, snapshot: WorkerTopicSnapshot
) -> LearningRequest:
    """Return a copy enriched with minimal progress, requiring exact topic match."""
    if request.topic_id != snapshot.topic_id:
        raise ValueError("Worker snapshot topic does not match the learning request")
    context = snapshot.learning_context()
    if context.get("topic_id") != request.topic_id:
        raise ValueError("Worker progress context has an inconsistent topic ID")
    return request.model_copy(update={"learner_context": LearnerContext.model_validate(context)})
