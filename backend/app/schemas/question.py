import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class QuestionUpdate(BaseModel):
    """Corrections an administrator makes after comparing with the PDF."""

    question_number: str | None = Field(default=None, min_length=1, max_length=20)
    question_text: str | None = Field(default=None, min_length=1)
    marks: int | None = Field(default=None, ge=1, le=10)
    question_type: str | None = Field(default=None, max_length=50)
    show_your_method: bool | None = None


class QuestionCreate(BaseModel):
    """A question the extractor missed, typed in from the original PDF."""

    question_number: str = Field(min_length=1, max_length=20)
    question_text: str = Field(min_length=1)
    marks: int = Field(ge=1, le=10)
    page_number: int | None = Field(default=None, ge=1)
    question_type: str | None = Field(default=None, max_length=50)


class MarkSchemeInput(BaseModel):
    """Answer key typed in by an administrator from the official mark scheme."""

    accepted_answers: list[str] = Field(min_length=1)
    marking_guidance: list[str] = Field(default_factory=list)


class MarkSchemeImportEntry(MarkSchemeInput):
    question_number: str = Field(min_length=1, max_length=20)


class MarkSchemeImport(BaseModel):
    """The answer key for many questions of one paper at once."""

    mark_schemes: list[MarkSchemeImportEntry] = Field(min_length=1)


class BulkVerifyRequest(BaseModel):
    """
    The questions (or the answer keys of the questions) an administrator
    has checked and selected for verifying. Nothing else is verified.
    """

    question_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class BulkVerifyItem(BaseModel):
    question_id: uuid.UUID
    question_number: str | None
    # "verified", "already_verified" or "skipped"
    result: str
    # Why the item was skipped; None otherwise.
    reason: str | None = None


class BulkVerifyResponse(BaseModel):
    paper_id: uuid.UUID
    verified: int
    already_verified: int
    skipped: int
    results: list[BulkVerifyItem]


class AnswerSuggestion(BaseModel):
    """
    A calculated answer for one question, to pre-fill its answer key. Never
    an official answer: it must be checked against the official mark scheme.
    """

    question_id: uuid.UUID
    question_number: str
    # The forms a pupil may write it in, most usual first; [] if not calculated.
    accepted_answers: list[str]
    # Why there is no calculated answer; None when there is one.
    reason: str | None
    # Whether the saved answer key accepts the calculated answer (None if
    # there is no saved key or no calculated answer).
    saved_key_accepts_calculated: bool | None


class PaperReviewStatus(BaseModel):
    paper_id: uuid.UUID
    verification_status: str
    question_count: int
    questions_by_status: dict[str, int]
    mark_schemes_verified: int
    can_publish: bool
    blockers: list[str]


class MarkSchemeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    accepted_answers: list
    marking_guidance: list
    verification_status: str
    verified_at: datetime | None


class QuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    paper_id: uuid.UUID
    question_number: str
    question_text: str
    extracted_text: str | None
    question_type: str | None
    marks: int | None
    page_number: int | None
    order_index: int
    show_your_method: bool
    bbox: list | None
    extraction_confidence: str | None
    extraction_warnings: list
    verification_status: str
    verified_at: datetime | None
    published_at: datetime | None
    mark_scheme: MarkSchemeResponse | None
