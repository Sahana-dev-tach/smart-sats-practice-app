"""
MCP tools for reading a student's own practice results.

Results come from the Milestone 2 results service: the official marks
stored at submission. These tools only read; nothing can be changed.
"""

from sqlalchemy import select

from backend.app.database.database import SessionLocal
from backend.app.database.models import Paper, PracticeSession
from backend.app.schemas.practice_session import SessionResults
from backend.app.services.results import build_session_results
from mcp_server.tools.validation import ToolError, get_student_id, parse_id


def list_completed_sessions(access_token: str) -> list[dict]:
    """The student's submitted practice sessions, newest first."""
    student_id = get_student_id(access_token)

    with SessionLocal() as db:
        sessions = db.scalars(
            select(PracticeSession)
            .where(
                PracticeSession.student_id == student_id,
                PracticeSession.status == "completed",
            )
            .order_by(PracticeSession.completed_at.desc())
        ).all()

        return [
            {
                "session_id": str(session.id),
                "paper_id": str(session.paper_id),
                "paper_title": db.get(Paper, session.paper_id).title,
                "mode": session.mode,
                "completed_at": session.completed_at.isoformat(),
            }
            for session in sessions
        ]


def get_session_results(access_token: str, session_id: str) -> dict:
    """Official marks and question-by-question results of one submitted session."""
    student_id = get_student_id(access_token)
    session_uuid = parse_id(session_id, "session_id")

    with SessionLocal() as db:
        session = db.get(PracticeSession, session_uuid)

        # Another student's session gets the same reply as a missing one,
        # so session ids cannot be probed.
        if session is None or session.student_id != student_id:
            raise ToolError("Practice session not found.")

        if session.status != "completed":
            raise ToolError("Results are available once the exam has been submitted.")

        results = build_session_results(db, session)
        return SessionResults.model_validate(results).model_dump(mode="json")
