import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class QuestionUpdate(BaseModel):
    """Corrections an administrator makes after comparing with the PDF."""

    question_text: str | None = Field(default=None, min_length=1)
    marks: int | None = Field(default=None, ge=1, le=10)
    question_type: str | None = Field(default=None, max_length=50)
    show_your_method: bool | None = None


class MarkSchemeInput(BaseModel):
    """Answer key typed in by an administrator from the official mark scheme."""

    accepted_answers: list[str] = Field(min_length=1)
    marking_guidance: list[str] = Field(default_factory=list)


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
