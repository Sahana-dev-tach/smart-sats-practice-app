import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.database import Base


class PracticeSession(Base):
    __tablename__ = "practice_sessions"

    __table_args__ = (
    CheckConstraint(
        "mode IN ('timed', 'untimed')",
        name="check_practice_session_mode",
    ),
    CheckConstraint(
        "status IN ('in_progress', 'completed')",
        name="check_practice_session_status",
    ),
    # Timed sessions need a positive time limit; untimed sessions have none.
    CheckConstraint(
        "(mode = 'timed' AND time_limit_minutes IS NOT NULL "
        "AND time_limit_minutes > 0) "
        "OR (mode = 'untimed' AND time_limit_minutes IS NULL)",
        name="check_practice_session_time_limit",
    ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
    )

    paper_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("papers.id", ondelete="RESTRICT"),
        nullable=False,
    )

    mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # Only used for timed sessions, e.g. 30 for KS2 arithmetic.
    time_limit_minutes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="in_progress",
        nullable=False,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )