"""
Practice sessions: a student working through one published paper.

Only published papers can be practised, and only their published
(verified) questions are shown. Answers and mark schemes are never
included in what the student sees.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.models import (
    Paper,
    PracticeSession,
    Question,
    Student,
    StudentAnswer,
)
from backend.app.services.marking import mark_answer


class PracticeSessionError(Exception):
    """Raised when a practice session action is not allowed."""


def get_practice_questions(db: Session, paper_id) -> list[Question]:
    """The published questions of a paper, in paper order."""
    return db.scalars(
        select(Question)
        .where(
            Question.paper_id == paper_id,
            Question.verification_status == "published",
        )
        .order_by(Question.order_index)
    ).all()


def create_practice_session(
    db: Session,
    student: Student,
    paper: Paper,
    mode: str,
    time_limit_minutes: int | None,
) -> PracticeSession:
    """Start a new practice session (not yet saved)."""
    if paper.verification_status != "published":
        raise PracticeSessionError("This paper has not been published for practice.")

    if not get_practice_questions(db, paper.id):
        raise PracticeSessionError("This paper has no published questions.")

    # One unfinished session per student and paper, so answers are not
    # split across several attempts.
    existing_session = db.scalars(
        select(PracticeSession).where(
            PracticeSession.student_id == student.id,
            PracticeSession.paper_id == paper.id,
            PracticeSession.status == "in_progress",
        )
    ).first()

    if existing_session is not None:
        raise PracticeSessionError(
            "This student already has a session in progress for this paper "
            f"(session {existing_session.id})."
        )

    return PracticeSession(
        student_id=student.id,
        paper_id=paper.id,
        mode=mode,
        time_limit_minutes=time_limit_minutes if mode == "timed" else None,
        status="in_progress",
    )


def get_end_time(session: PracticeSession) -> datetime | None:
    """When a timed session ends (None for untimed sessions)."""
    if session.mode != "timed":
        return None
    return session.started_at + timedelta(minutes=session.time_limit_minutes)


def check_session_accepts_answers(session: PracticeSession) -> None:
    """Raise PracticeSessionError if answers can no longer be changed."""
    if session.status != "in_progress":
        raise PracticeSessionError(
            "This session has been submitted; answers can no longer be changed."
        )

    ends_at = get_end_time(session)
    if ends_at is not None and datetime.now(timezone.utc) > ends_at:
        raise PracticeSessionError(
            "Time is up for this session; answers can no longer be changed."
        )


def get_session_question(
    db: Session, session: PracticeSession, question_id
) -> Question | None:
    """A question of this session's paper that students may answer."""
    question = db.get(Question, question_id)
    if (
        question is None
        or question.paper_id != session.paper_id
        or question.verification_status != "published"
    ):
        return None
    return question


def save_answer(
    db: Session,
    session: PracticeSession,
    question: Question,
    answer_text: str | None,
) -> StudentAnswer:
    """
    Create or update the student's answer to one question (not yet saved).
    A blank answer is stored as None, meaning "not answered".
    """
    check_session_accepts_answers(session)

    if answer_text is not None:
        answer_text = answer_text.strip() or None

    answer = db.scalars(
        select(StudentAnswer).where(
            StudentAnswer.session_id == session.id,
            StudentAnswer.question_id == question.id,
        )
    ).first()

    if answer is None:
        answer = StudentAnswer(session_id=session.id, question_id=question.id)
        db.add(answer)

    answer.answer_text = answer_text
    return answer


def submit_session(
    db: Session,
    session: PracticeSession,
    confirm_incomplete: bool,
) -> dict:
    """
    Submit the exam, lock the session and mark it (changes are not yet saved).

    Every question gets an answer record (blank if unanswered) stamped with
    the submission time and marked, so the whole paper is marked.
    Unanswered questions must be confirmed by the student, unless a timed
    session has already run out of time.
    """
    if session.status != "in_progress":
        raise PracticeSessionError("This session has already been submitted.")

    now = datetime.now(timezone.utc)
    ends_at = get_end_time(session)
    time_is_up = ends_at is not None and now > ends_at

    questions = get_practice_questions(db, session.paper_id)
    answers_by_question = {
        answer.question_id: answer
        for answer in db.scalars(
            select(StudentAnswer).where(StudentAnswer.session_id == session.id)
        )
    }

    unanswered_numbers = [
        question.question_number
        for question in questions
        if answers_by_question.get(question.id) is None
        or answers_by_question[question.id].answer_text is None
    ]

    if unanswered_numbers and not confirm_incomplete and not time_is_up:
        raise PracticeSessionError(
            "Some questions have not been answered: "
            + ", ".join(unanswered_numbers)
            + ". Submit again with confirm_incomplete set to true to finish anyway."
        )

    # Lock every answer and mark it against the verified mark scheme.
    for question in questions:
        answer = answers_by_question.get(question.id)
        if answer is None:
            answer = StudentAnswer(session_id=session.id, question_id=question.id)
            db.add(answer)
        answer.submitted_at = now
        answer.marks_awarded = mark_answer(question, answer.answer_text)["marks_awarded"]

    session.status = "completed"
    session.completed_at = now

    return {
        "session_id": session.id,
        "status": session.status,
        "completed_at": now,
        "question_count": len(questions),
        "answered_count": len(questions) - len(unanswered_numbers),
        "unanswered_question_numbers": unanswered_numbers,
        "submitted_after_time_limit": time_is_up,
    }


def build_answer_sheet(db: Session, session: PracticeSession) -> list[dict]:
    """Every question of the session with the student's saved answer (or None)."""
    saved_answers = {
        answer.question_id: answer.answer_text
        for answer in db.scalars(
            select(StudentAnswer).where(StudentAnswer.session_id == session.id)
        )
    }

    return [
        {
            "question_id": question.id,
            "question_number": question.question_number,
            "answer_text": saved_answers.get(question.id),
        }
        for question in get_practice_questions(db, session.paper_id)
    ]


def build_session_summary(session: PracticeSession, paper: Paper) -> dict:
    """Session details without the questions."""
    ends_at = get_end_time(session)

    return {
        "id": session.id,
        "student_id": session.student_id,
        "paper_id": session.paper_id,
        "paper_title": paper.title,
        "mode": session.mode,
        "status": session.status,
        "time_limit_minutes": session.time_limit_minutes,
        "started_at": session.started_at,
        "ends_at": ends_at,
        "completed_at": session.completed_at,
    }


def build_session_detail(db: Session, session: PracticeSession) -> dict:
    """Session details with the questions the student must answer."""
    paper = db.get(Paper, session.paper_id)
    questions = get_practice_questions(db, session.paper_id)

    details = build_session_summary(session, paper)
    details["questions"] = questions
    details["question_count"] = len(questions)
    details["total_marks"] = sum(question.marks for question in questions)
    return details
