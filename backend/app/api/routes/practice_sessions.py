"""
Practice session API for students.

The routes only load and save records; the rules live in
backend/app/services/practice_sessions.py.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.database.models import Paper, PracticeSession, Student
from backend.app.schemas.practice_session import (
    AnswerSave,
    AnswerSheet,
    ExamSubmit,
    PracticeSessionCreate,
    PracticeSessionDetail,
    PracticeSessionSummary,
    SessionAnswer,
    SessionResults,
    SubmissionResult,
)
from backend.app.schemas.topic import WeakTopicReport
from backend.app.services import practice_sessions, results, weak_topics
from backend.app.services.practice_sessions import PracticeSessionError

router = APIRouter(prefix="/practice-sessions", tags=["Practice sessions"])


def _get_student_or_404(db: Session, student_id: uuid.UUID) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    return student


def _get_session_or_404(db: Session, session_id: uuid.UUID) -> PracticeSession:
    session = db.get(PracticeSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Practice session not found.")
    return session


@router.post("", response_model=PracticeSessionDetail, status_code=201)
def create_practice_session(
    new_session: PracticeSessionCreate,
    db: Session = Depends(get_db),
):
    """Start a timed or untimed practice session on a published paper."""
    student = _get_student_or_404(db, new_session.student_id)

    paper = db.get(Paper, new_session.paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")

    try:
        session = practice_sessions.create_practice_session(
            db,
            student,
            paper,
            new_session.mode,
            new_session.time_limit_minutes,
        )
    except PracticeSessionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.add(session)
    db.commit()
    db.refresh(session)

    return practice_sessions.build_session_detail(db, session)


@router.get("", response_model=list[PracticeSessionSummary])
def list_practice_sessions(
    student_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """List a student's practice sessions, newest first."""
    _get_student_or_404(db, student_id)

    sessions = db.scalars(
        select(PracticeSession)
        .where(PracticeSession.student_id == student_id)
        .order_by(PracticeSession.started_at.desc())
    ).all()

    return [
        practice_sessions.build_session_summary(session, db.get(Paper, session.paper_id))
        for session in sessions
    ]


@router.get("/{session_id}", response_model=PracticeSessionDetail)
def get_practice_session(session_id: uuid.UUID, db: Session = Depends(get_db)):
    """A practice session with its questions (no answers or mark schemes)."""
    session = _get_session_or_404(db, session_id)
    return practice_sessions.build_session_detail(db, session)


@router.put("/{session_id}/answers/{question_id}", response_model=SessionAnswer)
def save_answer(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    answer: AnswerSave,
    db: Session = Depends(get_db),
):
    """
    Save or change the answer to one question. Refused (409) once the
    session has been submitted or a timed session has run out of time.
    """
    session = _get_session_or_404(db, session_id)

    question = practice_sessions.get_session_question(db, session, question_id)
    if question is None:
        raise HTTPException(
            status_code=404,
            detail="Question is not part of this practice session.",
        )

    try:
        saved = practice_sessions.save_answer(db, session, question, answer.answer_text)
    except PracticeSessionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()

    return {
        "question_id": question.id,
        "question_number": question.question_number,
        "answer_text": saved.answer_text,
    }


@router.get("/{session_id}/answers", response_model=AnswerSheet)
def get_answers(session_id: uuid.UUID, db: Session = Depends(get_db)):
    """All questions of the session with the answers saved so far."""
    session = _get_session_or_404(db, session_id)
    answers = practice_sessions.build_answer_sheet(db, session)

    return {
        "session_id": session.id,
        "status": session.status,
        "answered_count": sum(1 for a in answers if a["answer_text"] is not None),
        "question_count": len(answers),
        "answers": answers,
    }


@router.post("/{session_id}/submit", response_model=SubmissionResult)
def submit_exam(
    session_id: uuid.UUID,
    submission: ExamSubmit | None = None,
    db: Session = Depends(get_db),
):
    """
    Submit the exam and lock the session as completed. Answers cannot be
    changed afterwards. If questions are unanswered, send
    {"confirm_incomplete": true} to submit anyway.
    """
    session = _get_session_or_404(db, session_id)
    confirm_incomplete = submission.confirm_incomplete if submission else False

    try:
        result = practice_sessions.submit_session(db, session, confirm_incomplete)
    except PracticeSessionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return result


@router.get("/{session_id}/results", response_model=SessionResults)
def get_results(session_id: uuid.UUID, db: Session = Depends(get_db)):
    """
    Marks, percentage and question-by-question results. Only available
    after the exam has been submitted (409 before that).
    """
    session = _get_session_or_404(db, session_id)

    try:
        return results.build_session_results(db, session)
    except PracticeSessionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{session_id}/weak-topics", response_model=WeakTopicReport)
def get_session_weak_topics(session_id: uuid.UUID, db: Session = Depends(get_db)):
    """Topics needing improvement in one submitted session."""
    session = _get_session_or_404(db, session_id)

    if session.status != "completed":
        raise HTTPException(
            status_code=409,
            detail="Weak topics are available once the exam has been submitted.",
        )

    return weak_topics.build_weak_topic_report(db, [session])
