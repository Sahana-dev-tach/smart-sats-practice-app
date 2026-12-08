
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.database import Base


class MarkScheme(Base):
    __tablename__ = "mark_schemes"

    # Primary key
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    # Link to the question
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("questions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    # Accepted answers and marking rules
    accepted_answers: Mapped[list] = mapped_column(
        JSONB,
        default=list,
        nullable=False,
    )

    marking_guidance: Mapped[list] = mapped_column(
        JSONB,
        default=list,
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

    # Creation time
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationship with Question
    question: Mapped["Question"] = relationship(
        back_populates="mark_scheme"
    )
