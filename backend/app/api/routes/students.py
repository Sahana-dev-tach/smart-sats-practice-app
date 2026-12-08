"""
Student progress across all of their practice sessions.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.database.models import PracticeSession, Student
from backend.app.schemas.topic import WeakTopicReport
from backend.app.services import weak_topics

router = APIRouter(prefix="/students", tags=["Students"])


@router.get("/{student_id}/weak-topics", response_model=WeakTopicReport)
def get_student_weak_topics(student_id: uuid.UUID, db: Session = Depends(get_db)):
    """Topics needing improvement across all of the student's submitted sessions."""
    if db.get(Student, student_id) is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    sessions = db.scalars(
        select(PracticeSession).where(PracticeSession.student_id == student_id)
    ).all()

    return weak_topics.build_weak_topic_report(db, sessions)
