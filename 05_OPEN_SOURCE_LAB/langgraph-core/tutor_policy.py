"""Socratic Tutor policy adapter; pedagogy only, no learner-record writes."""
from pydantic import BaseModel, ConfigDict, Field


class TutorTurnInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    failed_attempts: int = Field(default=0, ge=0)
    hints_already_given: int = Field(default=0, ge=0)


class TutorTurnDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str
    questions_this_turn: int = 1
    reveal_answer: bool = False
    hint_number: int = 0


def decide_tutor_turn(state: TutorTurnInput) -> TutorTurnDecision:
    """One MCQ per turn; hint before answer; explain after three failed attempts."""
    if state.failed_attempts >= 3:
        return TutorTurnDecision(
            action="explain_then_retest",
            questions_this_turn=1,
            reveal_answer=True,
            hint_number=state.hints_already_given,
        )
    if state.failed_attempts > 0:
        return TutorTurnDecision(
            action="give_targeted_hint_and_reask",
            questions_this_turn=1,
            reveal_answer=False,
            hint_number=state.hints_already_given + 1,
        )
    return TutorTurnDecision(
        action="ask_one_mcq",
        questions_this_turn=1,
        reveal_answer=False,
        hint_number=0,
    )
