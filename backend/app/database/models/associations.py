from sqlalchemy import Column, ForeignKey, Table

from backend.app.database.database import Base


question_topics = Table(
    "question_topics",
    Base.metadata,
    Column(
        "question_id",
        ForeignKey("questions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "topic_id",
        ForeignKey("topics.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)