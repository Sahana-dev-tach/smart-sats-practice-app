import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PracticeSessionCreate(BaseModel):
    student_id: uuid.UUID
    paper_id: uuid.UUID
    mode: Literal["timed", "untimed"]
    # Required for timed sessions, not allowed for untimed ones.
    time_limit_minutes: int | None = Field(default=None, ge=1, le=180)

    @model_validator(mode="after")
    def check_time_limit(self):
        if self.mode == "timed" and self.time_limit_minutes is None:
            raise ValueError("time_limit_minutes is required for a timed session.")
        if self.mode == "untimed" and self.time_limit_minutes is not None:
            raise ValueError("An untimed session cannot have a time limit.")
        return self


class PracticeQuestion(BaseModel):
    """A question as a student sees it: no answers or mark scheme."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_number: str
    question_text: str
    question_type: str | None
    marks: int
    show_your_method: bool


class PracticeSessionSummary(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    paper_id: uuid.UUID
    paper_title: str
    mode: str
    status: str
    time_limit_minutes: int | None
    started_at: datetime
    ends_at: datetime | None
    completed_at: datetime | None


class PracticeSessionDetail(PracticeSessionSummary):
    question_count: int
    total_marks: int
    questions: list[PracticeQuestion]


class AnswerSave(BaseModel):
    """A student's answer to one question. Send null or "" to clear it."""

    answer_text: str | None = Field(default=None, max_length=200)


class SessionAnswer(BaseModel):
    question_id: uuid.UUID
    question_number: str
    answer_text: str | None


class AnswerSheet(BaseModel):
    session_id: uuid.UUID
    status: str
    answered_count: int
    question_count: int
    answers: list[SessionAnswer]


class ExamSubmit(BaseModel):
    # Must be true to submit while some questions are unanswered.
    confirm_incomplete: bool = False


class SubmissionResult(BaseModel):
    session_id: uuid.UUID
    status: str
    completed_at: datetime
    question_count: int
    answered_count: int
    unanswered_question_numbers: list[str]
    submitted_after_time_limit: bool


class QuestionResult(BaseModel):
    question_id: uuid.UUID
    question_number: str
    question_text: str
    question_type: str | None
    answer_text: str | None
    marks_available: int
    marks_awarded: int | None  # None = waiting for an administrator to mark
    is_correct: bool | None
    accepted_answers: list[str]
    marking_guidance: list[str]
    notes: list[str]


class SessionResults(BaseModel):
    session_id: uuid.UUID
    paper_id: uuid.UUID
    paper_title: str
    mode: str
    started_at: datetime
    completed_at: datetime
    total_marks: int
    marks_awarded: int
    percentage: float
    marking_complete: bool
    unmarked_marks: int
    question_count: int
    correct_count: int
    incorrect_count: int
    unanswered_count: int
    questions: list[QuestionResult]
