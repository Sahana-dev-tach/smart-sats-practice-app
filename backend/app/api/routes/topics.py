"""
Topic management for administrators. Questions are tagged with
PUT /questions/{question_id}/topics. Creating a topic needs the admin token;
the topic list is open.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.dependencies import require_admin
from backend.app.database.database import get_db
from backend.app.database.models import Topic
from backend.app.schemas.topic import TopicCreate, TopicResponse
from backend.app.services import topics
from backend.app.services.topics import TopicError

router = APIRouter(prefix="/topics", tags=["Topics"])


@router.post(
    "",
    response_model=TopicResponse,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_topic(new_topic: TopicCreate, db: Session = Depends(get_db)):
    try:
        topic = topics.create_topic(db, new_topic.name, new_topic.subject, new_topic.parent_id)
    except TopicError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    db.refresh(topic)
    return topic


@router.get("", response_model=list[TopicResponse])
def list_topics(subject: str | None = None, db: Session = Depends(get_db)):
    query = select(Topic).order_by(Topic.name)
    if subject is not None:
        query = query.where(Topic.subject == subject)
    return db.scalars(query).all()
