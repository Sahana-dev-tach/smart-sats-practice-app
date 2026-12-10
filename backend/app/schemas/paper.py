import uuid
from datetime import datetime

from pydantic import BaseModel


class PublishedPaper(BaseModel):
    """A paper students can practise. Never includes questions, answers or mark schemes."""

    paper_id: uuid.UUID
    title: str
    subject: str
    year: int
    paper_number: int
    question_count: int
    total_marks: int


class PaperSummary(BaseModel):
    """A paper in the administrators' list, with its review progress."""

    paper_id: uuid.UUID
    title: str
    subject: str
    year: int
    paper_number: int
    verification_status: str
    created_at: datetime
    question_count: int
    questions_by_status: dict[str, int]
    mark_schemes_verified: int
    can_publish: bool
    blocker_count: int


class PaperDetail(PaperSummary):
    """One paper for the review screen. page_count is None if the PDF is missing."""

    source_name: str | None
    source_url: str | None
    licence: str | None
    attribution: str | None
    page_count: int | None
    blockers: list[str]
