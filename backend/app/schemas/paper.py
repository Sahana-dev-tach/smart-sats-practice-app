import uuid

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
