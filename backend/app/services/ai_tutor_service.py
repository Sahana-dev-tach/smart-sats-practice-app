"""
The AI tutor service: connects the API to the agents and the MCP server.

For each request it:
1. finds the student (directly, or from the practice session),
2. creates a short-lived access token for that one student,
3. connects to the MCP server and runs the right agent (or the Team),
4. returns the checked result in the API's response schema.

All the rules live elsewhere: the agents and guardrails decide what the AI
may do and say, and the MCP tools decide what data it may read. This file
never touches marks, answers or questions itself.

The MCP server runs in-process here (MCP protocol over memory). It is the
same server that `python -m mcp_server.server` runs on its own.
"""

import os
import uuid

from agno.models.base import Model
from dotenv import load_dotenv
from mcp import Client
from sqlalchemy.orm import Session

from backend.app.agents.agent_team import handle_student_request
from backend.app.agents.assessment_agent import ASSESSMENT_AGENT_TOOLS, analyse_session
from backend.app.agents.common import StudentToolbox, close_model, default_model
from backend.app.agents.paper_agent import PAPER_AGENT_TOOLS, select_practice_questions
from backend.app.agents.tutor_agent import (
    TUTOR_AGENT_TOOLS,
    explain_question,
    make_practice_questions,
)
from backend.app.database.models import PracticeSession, Student
from backend.app.guardrails.access_control import AccessDenied, create_access_token
from backend.app.schemas.ai_tutor import (
    AskResponse,
    ExplanationResponse,
    FeedbackResponse,
    PracticeQuestionsResponse,
    SimilarQuestionsResponse,
)
from mcp_server.server import server as mcp_server


class AITutorUnavailable(Exception):
    """The AI tutor is not set up (no OpenAI key or no access token secret)."""


class NotFound(Exception):
    """The student or practice session does not exist."""


# --- The shared OpenAI model ---------------------------------------------------------------


def create_model() -> Model | None:
    """One model for the whole app, or None if no OpenAI key is set."""
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return default_model()


async def close(model: Model | None) -> None:
    if model is not None:
        await close_model(model)


# --- Finding the student -------------------------------------------------------------------


def _get_student(db: Session, student_id: uuid.UUID) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise NotFound("Student not found.")
    return student


def _get_session(db: Session, session_id: uuid.UUID) -> PracticeSession:
    session = db.get(PracticeSession, session_id)
    if session is None:
        raise NotFound("Practice session not found.")
    return session


def _access_token(student_id: uuid.UUID) -> str:
    try:
        return create_access_token(student_id)
    except AccessDenied as error:
        raise AITutorUnavailable(str(error)) from error


# --- The AI tutor features -----------------------------------------------------------------


async def suggest_practice_questions(
    db: Session, model: Model, student_id: uuid.UUID, message: str | None, question_count: int
) -> PracticeQuestionsResponse:
    student = _get_student(db, student_id)
    token = _access_token(student.id)

    async with Client(mcp_server) as mcp_client:
        toolbox = StudentToolbox(mcp_client, token, PAPER_AGENT_TOOLS)
        result = await select_practice_questions(toolbox, message, "Maths", question_count, model)

    return PracticeQuestionsResponse.model_validate(result.model_dump())


async def session_feedback(
    db: Session, model: Model, session_id: uuid.UUID, message: str | None
) -> FeedbackResponse:
    session = _get_session(db, session_id)
    token = _access_token(session.student_id)

    async with Client(mcp_server) as mcp_client:
        toolbox = StudentToolbox(mcp_client, token, ASSESSMENT_AGENT_TOOLS)
        result = await analyse_session(toolbox, str(session.id), message, model)

    return FeedbackResponse.model_validate(result.model_dump())


async def explain(
    db: Session, model: Model, session_id: uuid.UUID, question_number: str, message: str | None
) -> ExplanationResponse:
    session = _get_session(db, session_id)
    token = _access_token(session.student_id)

    async with Client(mcp_server) as mcp_client:
        toolbox = StudentToolbox(mcp_client, token, TUTOR_AGENT_TOOLS)
        result = await explain_question(toolbox, str(session.id), question_number, message, model)

    return ExplanationResponse.model_validate(result.model_dump())


async def similar_questions(
    db: Session, model: Model, session_id: uuid.UUID, question_number: str, count: int
) -> SimilarQuestionsResponse:
    session = _get_session(db, session_id)
    token = _access_token(session.student_id)

    async with Client(mcp_server) as mcp_client:
        toolbox = StudentToolbox(mcp_client, token, TUTOR_AGENT_TOOLS)
        result = await make_practice_questions(toolbox, str(session.id), question_number, count, model)

    return SimilarQuestionsResponse.model_validate(result.model_dump())


# Which field of AskResponse each Team task fills in.
RESPONSE_FIELDS = {
    "practice_questions": ("practice_questions", PracticeQuestionsResponse),
    "explain_results": ("feedback", FeedbackResponse),
    "explain_question": ("explanation", ExplanationResponse),
    "similar_questions": ("similar_questions", SimilarQuestionsResponse),
}


async def ask(
    db: Session, model: Model, student_id: uuid.UUID, message: str, session_id: uuid.UUID | None
) -> AskResponse:
    """A free-text request, routed by the Agno Team."""
    student = _get_student(db, student_id)
    if session_id is not None:
        session = _get_session(db, session_id)
        if session.student_id != student.id:
            raise NotFound("Practice session not found.")
    token = _access_token(student.id)

    async with Client(mcp_server) as mcp_client:
        result = await handle_student_request(
            mcp_client, token, message, str(session_id) if session_id else None, model
        )

    response = AskResponse(
        agent=result.agent,
        task=result.task,
        message=result.message,
        blocked_reason=result.blocked_reason,
    )
    if result.result is not None and result.task in RESPONSE_FIELDS:
        field, schema = RESPONSE_FIELDS[result.task]
        setattr(response, field, schema.model_validate(result.result.model_dump()))
    return response
