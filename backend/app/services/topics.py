"""
Topics and question tagging, managed by administrators.

Tagging only labels a question with topics; it does not change the
question itself, so it does not affect verification or publishing.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database.models import Question, Topic


class TopicError(Exception):
    """Raised when a topic action is not allowed."""


def create_topic(db: Session, name: str, subject: str, parent_id: uuid.UUID | None) -> Topic:
    """Create a topic (not yet saved). Names are unique within a subject."""
    name, subject = name.strip(), subject.strip()

    if not name or not subject:
        raise TopicError("Topic name and subject are required.")

    duplicate = db.scalars(
        select(Topic).where(
            func.lower(Topic.name) == name.lower(),
            Topic.subject == subject,
        )
    ).first()
    if duplicate is not None:
        raise TopicError(f"The topic '{name}' already exists for {subject}.")

    if parent_id is not None and db.get(Topic, parent_id) is None:
        raise TopicError("The parent topic does not exist.")

    topic = Topic(name=name, subject=subject, parent_id=parent_id)
    db.add(topic)
    return topic


def set_question_topics(db: Session, question: Question, topic_ids: list[uuid.UUID]) -> Question:
    """Replace the topics of a question with the given topics."""
    unique_ids = list(dict.fromkeys(topic_ids))  # remove repeats, keep order
    topics = db.scalars(select(Topic).where(Topic.id.in_(unique_ids))).all()

    missing = set(unique_ids) - {topic.id for topic in topics}
    if missing:
        raise TopicError(
            "Unknown topic id(s): " + ", ".join(sorted(str(topic_id) for topic_id in missing))
        )

    question.topics = list(topics)
    return question
