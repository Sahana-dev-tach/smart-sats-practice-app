
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.database import Base

from backend.app.database.models.associations import question_topics
# from backend.app.database.models.mark_scheme import MarkScheme
# from backend.app.database.models.paper import Paper
# from backend.app.database.models.topic import Topic


# Review workflow for extracted questions:
#   pending_review -> verified -> published
#   any status     -> rejected (not a real question, or extracted wrongly)
# Editing the text or marks sends a question back to pending_review.
QUESTION_STATUSES = ("pending_review", "verified", "rejected", "published")


class Question(Base):
    __tablename__ = "questions"

    __table_args__ = (
        CheckConstraint(
            "verification_status IN "
            "('pending_review', 'verified', 'rejected', 'published')",
            name="check_question_verification_status",
        ),
        CheckConstraint(
            "marks IS NULL OR marks > 0",
            name="check_question_marks_positive",
        ),
    )

    # Primary key
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    # Link to the parent paper
    paper_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("papers.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Question information
    question_number: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    question_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    question_type: Mapped[str | None] = mapped_column(String(50))

    # Null when the marks label could not be found in the PDF. The marks
    # must be entered by an administrator before the question is verified.
    marks: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    page_number: Mapped[int | None] = mapped_column(Integer)

    order_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # "Show your method" questions (long multiplication and long division)
    show_your_method: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
        nullable=False,
    )

    # PDF extraction details, kept so an administrator can compare the
    # extracted question with the original PDF page.
    extracted_text: Mapped[str | None] = mapped_column(Text)

    # [x0, y0, x1, y1] in PDF points on page_number
    bbox: Mapped[list | None] = mapped_column(JSONB)

    # "high", "medium" or "low"
    extraction_confidence: Mapped[str | None] = mapped_column(String(20))

    extraction_warnings: Mapped[list] = mapped_column(
        JSONB,
        default=list,
        server_default=text("'[]'::jsonb"),
        nullable=False,
    )

    # Human verification
    verification_status: Mapped[str] = mapped_column(
        String(30),
        default="pending_review",
        nullable=False,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Creation time
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationship with Paper
    paper: Mapped["Paper"] = relationship(
        back_populates="questions"
    )

    mark_scheme: Mapped["MarkScheme | None"] = relationship(
    back_populates="question",
    cascade="all, delete-orphan",
    )

    topics: Mapped[list["Topic"]] = relationship(
    secondary=question_topics,
    back_populates="questions",
   )
