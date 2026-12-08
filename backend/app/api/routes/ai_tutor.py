"""
AI tutor API.

The routes only check the request and call the service in
backend/app/services/ai_tutor_service.py. None of these routes can change
questions, mark schemes, answers or marks: they only read, through the
MCP server's read-only tools.

Replies refused by the guardrails still return 200, with a friendly
`message` and a `blocked_reason`, so the app can show them to the student.
"""

import uuid

from agno.models.base import Model
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.schemas.ai_tutor import (
    AskRequest,
    AskResponse,
    ExplanationRequest,
    ExplanationResponse,
    FeedbackRequest,
    FeedbackResponse,
    PracticeQuestionsRequest,
    PracticeQuestionsResponse,
    SimilarQuestionsRequest,
    SimilarQuestionsResponse,
)
from backend.app.services import ai_tutor_service
from backend.app.services.ai_tutor_service import AITutorUnavailable, NotFound

router = APIRouter(prefix="/ai-tutor", tags=["AI tutor"])

UNAVAILABLE = "The AI tutor is not available right now."

# Question numbers look like "5", "12" or "12a".
QuestionNumber = Path(pattern=r"^[0-9]{1,3}[a-z]?$")


def get_ai_model(request: Request) -> Model:
    """The app's shared OpenAI model, created when the app starts."""
    model = getattr(request.app.state, "ai_model", None)
    if model is None:
        raise HTTPException(status_code=503, detail=UNAVAILABLE)
    return model


async def _run(service_call):
    """Await a service call, turning its errors into HTTP errors."""
    try:
        return await service_call
    except NotFound as error:
        raise HTTPException(status_code=404, detail=str(error))
    except AITutorUnavailable:
        raise HTTPException(status_code=503, detail=UNAVAILABLE)


@router.post("/ask", response_model=AskResponse)
async def ask_the_tutor(
    body: AskRequest,
    db: Session = Depends(get_db),
    model: Model = Depends(get_ai_model),
):
    """Ask anything about KS2 maths practice; the Agno Team picks the right agent."""
    return await _run(ai_tutor_service.ask(db, model, body.student_id, body.message, body.session_id))


@router.post("/practice-questions", response_model=PracticeQuestionsResponse)
async def suggest_practice_questions(
    body: PracticeQuestionsRequest,
    db: Session = Depends(get_db),
    model: Model = Depends(get_ai_model),
):
    """Published questions chosen by the Paper Agent. Answers are never included."""
    return await _run(
        ai_tutor_service.suggest_practice_questions(
            db, model, body.student_id, body.message, body.question_count
        )
    )


@router.post("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
async def session_feedback(
    session_id: uuid.UUID,
    body: FeedbackRequest | None = None,
    db: Session = Depends(get_db),
    model: Model = Depends(get_ai_model),
):
    """Feedback on a submitted session from the Assessment Agent. Marks are the official ones."""
    message = body.message if body else None
    return await _run(ai_tutor_service.session_feedback(db, model, session_id, message))


@router.post(
    "/sessions/{session_id}/questions/{question_number}/explanation",
    response_model=ExplanationResponse,
)
async def explain_question(
    session_id: uuid.UUID,
    question_number: str = QuestionNumber,
    body: ExplanationRequest | None = None,
    db: Session = Depends(get_db),
    model: Model = Depends(get_ai_model),
):
    """A step-by-step explanation of one question from a submitted session."""
    message = body.message if body else None
    return await _run(ai_tutor_service.explain(db, model, session_id, question_number, message))


@router.post(
    "/sessions/{session_id}/questions/{question_number}/similar-questions",
    response_model=SimilarQuestionsResponse,
)
async def similar_questions(
    session_id: uuid.UUID,
    question_number: str = QuestionNumber,
    body: SimilarQuestionsRequest | None = None,
    db: Session = Depends(get_db),
    model: Model = Depends(get_ai_model),
):
    """New practice questions like one from the session, each checked by Python. Never marked."""
    count = body.count if body else 3
    return await _run(ai_tutor_service.similar_questions(db, model, session_id, question_number, count))
