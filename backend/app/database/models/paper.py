
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.database import Base
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.models.question import Question


class Paper(Base):
    __tablename__ = "papers"

    # Primary key
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    # Paper information
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str] = mapped_column(String(50), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    paper_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # Original paper source and copyright information
    source_name: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(Text)
    licence: Mapped[str | None] = mapped_column(String(200))
    attribution: Mapped[str | None] = mapped_column(Text)

    # Uploaded PDF location
    file_path: Mapped[str] = mapped_column(Text, nullable=False)

    # Human verification status
    verification_status: Mapped[str] = mapped_column(
        String(30),
        default="pending_review",
        nullable=False,
    )

    # Record creation time
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    questions: Mapped[list["Question"]] = relationship(
    back_populates="paper",
    cascade="all, delete-orphan",
    )
