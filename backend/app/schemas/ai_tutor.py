"""
Request and response schemas for the AI tutor API.

The response schemas list exactly which fields may leave the API, so they
also act as a final filter: anything else in an agent's result (such as an
answer field that should never be there) is dropped, never sent.
"""

import uuid

from pydantic import BaseModel, Field

# Longer messages are refused by the guardrails with a friendly reply;
# this limit only stops very large requests reaching the server at all.
MAX_REQUEST_MESSAGE_LENGTH = 2000


# --- Requests ------------------------------------------------------------------------------


class AskRequest(BaseModel):
    student_id: uuid.UUID
    message: str = Field(max_length=MAX_REQUEST_MESSAGE_LENGTH)
    session_id: uuid.UUID | None = None  # the session the student is looking at, if any


class PracticeQuestionsRequest(BaseModel):
    student_id: uuid.UUID
    message: str | None = Field(default=None, max_length=MAX_REQUEST_MESSAGE_LENGTH)
    question_count: int = Field(default=5, ge=1, le=10)


class FeedbackRequest(BaseModel):
    message: str | None = Field(default=None, max_length=MAX_REQUEST_MESSAGE_LENGTH)


class ExplanationRequest(BaseModel):
    message: str | None = Field(default=None, max_length=MAX_REQUEST_MESSAGE_LENGTH)


class SimilarQuestionsRequest(BaseModel):
    count: int = Field(default=3, ge=1, le=5)


# --- Responses -----------------------------------------------------------------------------


class SuggestedQuestion(BaseModel):
    """A published question chosen by the Paper Agent. Never includes answers."""

    id: uuid.UUID
    paper_id: uuid.UUID
    question_number: str
    question_text: str
    question_type: str | None
    marks: int
    show_your_method: bool
    topics: list[str]


class PracticeQuestionsResponse(BaseModel):
    questions: list[SuggestedQuestion]
    message: str
    used_fallback: bool
    blocked_reason: str | None


class MistakeNoteResponse(BaseModel):
    question_number: str
    note: str


class FeedbackResponse(BaseModel):
    """AI feedback on a submitted session. The numbers are the official ones."""

    session_id: uuid.UUID | None
    marks_awarded: int | None
    total_marks: int | None
    percentage: float | None
    marking_complete: bool | None
    weak_topics: list[str]
    summary: str
    strengths: list[str]
    mistakes: list[MistakeNoteResponse]
    next_steps: list[str]
    used_fallback: bool
    blocked_reason: str | None


class ExplanationResponse(BaseModel):
    """A step-by-step explanation. The question, answers and marks are official."""

    question_number: str | None
    question_text: str | None
    student_answer: str | None
    correct_answers: list[str]
    marks_awarded: int | None
    marks_available: int | None
    steps: list[str]
    message: str
    used_fallback: bool
    blocked_reason: str | None


class GeneratedQuestionResponse(BaseModel):
    """An AI-written practice question whose answer was checked by Python. Not an official question."""

    question_text: str
    answer: str


class SimilarQuestionsResponse(BaseModel):
    based_on_question_number: str | None
    questions: list[GeneratedQuestionResponse]
    message: str
    used_fallback: bool
    blocked_reason: str | None


class AskResponse(BaseModel):
    """The answer to a free-text request. At most one of the result fields is filled in."""

    agent: str | None
    task: str | None
    message: str
    blocked_reason: str | None
    practice_questions: PracticeQuestionsResponse | None = None
    feedback: FeedbackResponse | None = None
    explanation: ExplanationResponse | None = None
    similar_questions: SimilarQuestionsResponse | None = None
