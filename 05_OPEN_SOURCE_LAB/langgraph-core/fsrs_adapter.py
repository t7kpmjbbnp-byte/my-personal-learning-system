"""FSRS adapter: review scheduling recommendations only, never mastery writes."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fsrs import Card, Rating, Scheduler


_RATING_MAP = {
    1: Rating.Again,
    2: Rating.Hard,
    3: Rating.Good,
    4: Rating.Easy,
}


def recommend_next_review(
    card_json: str | None,
    rating: int,
    *,
    reviewed_at: datetime,
) -> dict[str, Any]:
    """Return an updated FSRS card state and due date for a separately stored proposal.

    The caller must persist this as a review-scheduler artifact only after its own
    authorization. It must never translate an FSRS rating into SÁCH TRỜI mastery,
    brightness, forget counts, competency evidence, or Event Log mutations.
    """
    if reviewed_at.tzinfo is None or reviewed_at.utcoffset() != timezone.utc.utcoffset(reviewed_at):
        raise ValueError("reviewed_at must be timezone-aware UTC")
    if rating not in _RATING_MAP:
        raise ValueError("rating must be 1=Again, 2=Hard, 3=Good, or 4=Easy")

    card = Card.from_json(card_json) if card_json else Card()
    scheduler = Scheduler(enable_fuzzing=False)
    updated_card, review_log = scheduler.review_card(
        card=card,
        rating=_RATING_MAP[rating],
        review_datetime=reviewed_at.astimezone(timezone.utc),
    )
    return {
        "format": "SACH_TROI_FSRS_RECOMMENDATION_V1",
        "algorithm": "FSRS-6",
        "card_json": updated_card.to_json(),
        "review_log_json": review_log.to_json(),
        "due_at": updated_card.due.isoformat(),
        "reviewed_at": reviewed_at.astimezone(timezone.utc).isoformat(),
        "rating": rating,
        "persistence": "PROPOSAL_ONLY",
        "mastery_mutation": False,
        "brightness_mutation": False,
        "forget_count_mutation": False,
        "event_log_mutation": False,
    }


def validate_recommendation_payload(payload: dict[str, Any]) -> None:
    required = {
        "format", "algorithm", "card_json", "review_log_json", "due_at",
        "reviewed_at", "rating", "persistence", "mastery_mutation",
        "brightness_mutation", "forget_count_mutation", "event_log_mutation",
    }
    if set(payload) != required:
        raise ValueError("Unexpected or missing FSRS recommendation fields")
    if payload["format"] != "SACH_TROI_FSRS_RECOMMENDATION_V1":
        raise ValueError("Unsupported FSRS recommendation format")
    if payload["persistence"] != "PROPOSAL_ONLY":
        raise ValueError("FSRS adapter may only emit proposal payloads")
    if any(payload[key] is not False for key in (
        "mastery_mutation", "brightness_mutation", "forget_count_mutation", "event_log_mutation"
    )):
        raise ValueError("FSRS recommendation cannot mutate learning progress")
    json.loads(payload["card_json"])
    json.loads(payload["review_log_json"])
