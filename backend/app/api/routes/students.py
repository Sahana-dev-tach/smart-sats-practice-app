"""
Student progress across all of their practice sessions.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.database.models import PracticeSession, Student
from backend.app.schemas.student import StudentCreate, StudentProfile
from backend.app.schemas.topic import WeakTopicReport
from backend.app.services import weak_topics

router = APIRouter(prefix="/students", tags=["Students"])


@router.get("", response_model=list[StudentProfile])
def list_students(db: Session = Depends(get_db)):
    """
    Student profiles for the "Who's practising?" screen, by name.
    Only names and year groups. (There is no login yet, so this suits a
    family or classroom device, not a public website.)
    """
    return db.scalars(select(Student).order_by(Student.name, Student.created_at)).all()


@router.post("", response_model=StudentProfile, status_code=201)
def create_student(new_student: StudentCreate, db: Session = Depends(get_db)):
    """Add a profile: a first name or nickname and a year group (4, 5 or 6)."""
    student = Student(name=new_student.name, year_group=new_student.year_group)
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


@router.get("/{student_id}/weak-topics", response_model=WeakTopicReport)
def get_student_weak_topics(student_id: uuid.UUID, db: Session = Depends(get_db)):
    """Topics needing improvement across all of the student's submitted sessions."""
    if db.get(Student, student_id) is None:
        raise HTTPException(status_code=404, detail="Student not found.")

    sessions = db.scalars(
        select(PracticeSession).where(PracticeSession.student_id == student_id)
    ).all()

    return weak_topics.build_weak_topic_report(db, sessions)
