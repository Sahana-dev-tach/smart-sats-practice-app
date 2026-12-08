"""
MCP tools for a student's profile and topic performance.

Only what the tutor needs is shared: the year group, never the student's
name or any other personal details.
"""

from sqlalchemy import select

from backend.app.database.database import SessionLocal
from backend.app.database.models import PracticeSession, Student
from backend.app.schemas.topic import WeakTopicReport
from backend.app.services.weak_topics import build_weak_topic_report
from mcp_server.tools.validation import ToolError, get_student_id, parse_id


def get_student_profile(access_token: str) -> dict:
    """The student's year group (no name or personal details)."""
    student_id = get_student_id(access_token)

    with SessionLocal() as db:
        student = db.get(Student, student_id)
        if student is None:
            raise ToolError("Access denied.")
        return {"year_group": student.year_group}


def get_topic_performance(access_token: str, session_id: str | None = None) -> dict:
    """
    Marks by topic and weak topics, for one submitted session or (if no
    session_id is given) for all of the student's submitted sessions.
    """
    student_id = get_student_id(access_token)

    with SessionLocal() as db:
        if session_id is not None:
            session = db.get(PracticeSession, parse_id(session_id, "session_id"))
            if session is None or session.student_id != student_id:
                raise ToolError("Practice session not found.")
            sessions = [session]
        else:
            sessions = db.scalars(
                select(PracticeSession).where(PracticeSession.student_id == student_id)
            ).all()

        report = build_weak_topic_report(db, sessions)
        return WeakTopicReport.model_validate(report).model_dump(mode="json")
