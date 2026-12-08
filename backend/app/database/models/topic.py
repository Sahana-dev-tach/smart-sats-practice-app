from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.database import Base
from backend.app.database.models.associations import question_topics


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    subject: Mapped[str] = mapped_column(
        String(50),
        default="Maths",
        nullable=False,
    )

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("topics.id", ondelete="SET NULL"),
        nullable=True,
    )

    parent: Mapped[Topic | None] = relationship(
        back_populates="children",
        remote_side=lambda: [Topic.id],
    )

    children: Mapped[list[Topic]] = relationship(
        back_populates="parent",
    )

    questions: Mapped[list[Question]] = relationship(
        secondary=question_topics,
        back_populates="topics",
    )