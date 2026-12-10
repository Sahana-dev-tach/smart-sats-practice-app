"""
Administrator review of extracted questions.

The routes only load and save records; the review rules live in
backend/app/services/question_review.py. Publishing is done for a whole
paper (POST /papers/{paper_id}/publish), not for single questions.

Every route here needs the admin token: the responses include answer keys.
"""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from backend.app.api.dependencies import require_admin
from backend.app.database.database import get_db
from backend.app.database.models.question import Question
from backend.app.schemas.question import (
    MarkSchemeInput,
    QuestionResponse,
    QuestionUpdate,
)
from backend.app.schemas.topic import QuestionTopicsResponse, QuestionTopicsUpdate
from backend.app.services import question_review, topics
from backend.app.services.pdf_extractor import render_page_png
from backend.app.services.question_review import ReviewError
from backend.app.services.topics import TopicError

router = APIRouter(
    prefix="/questions",
    tags=["Question review"],
    dependencies=[Depends(require_admin)],
)


def _get_question_or_404(db: Session, question_id: uuid.UUID) -> Question:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found.")
    return question


def _save(db: Session, question: Question) -> Question:
    db.commit()
    db.refresh(question)
    return question


@router.get("/{question_id}", response_model=QuestionResponse)
def get_question(question_id: uuid.UUID, db: Session = Depends(get_db)):
    return _get_question_or_404(db, question_id)


@router.get("/{question_id}/image")
def get_question_image(question_id: uuid.UUID, db: Session = Depends(get_db)):
    """Show the question's area of the original PDF page as a PNG."""
    question = _get_question_or_404(db, question_id)
    file_path = question.paper.file_path

    if question.page_number is None or not Path(file_path).exists():
        raise HTTPException(status_code=404, detail="The original PDF page is not available.")

    try:
        png = render_page_png(file_path, question.page_number, clip=question.bbox)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(content=png, media_type="image/png")


@router.patch("/{question_id}", response_model=QuestionResponse)
def update_question(
    question_id: uuid.UUID,
    changes: QuestionUpdate,
    db: Session = Depends(get_db),
):
    """Correct the extracted number, text, marks or type. Requires re-verifying."""
    question = _get_question_or_404(db, question_id)

    try:
        question_review.update_question(question, changes.model_dump(exclude_unset=True))
    except ReviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _save(db, question)


@router.post("/{question_id}/verify", response_model=QuestionResponse)
def verify_question(question_id: uuid.UUID, db: Session = Depends(get_db)):
    """Confirm the question matches the original PDF."""
    question = _get_question_or_404(db, question_id)

    try:
        question_review.verify_question(question)
    except ReviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _save(db, question)


@router.post("/{question_id}/reject", response_model=QuestionResponse)
def reject_question(question_id: uuid.UUID, db: Session = Depends(get_db)):
    question = _get_question_or_404(db, question_id)
    question_review.reject_question(question)
    return _save(db, question)


@router.post("/{question_id}/restore", response_model=QuestionResponse)
def restore_question(question_id: uuid.UUID, db: Session = Depends(get_db)):
    """Bring back a rejected question. It must be verified again."""
    question = _get_question_or_404(db, question_id)

    try:
        question_review.restore_question(question)
    except ReviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _save(db, question)


@router.put("/{question_id}/mark-scheme", response_model=QuestionResponse)
def save_mark_scheme(
    question_id: uuid.UUID,
    mark_scheme: MarkSchemeInput,
    db: Session = Depends(get_db),
):
    """Enter the answer key from the official mark scheme."""
    question = _get_question_or_404(db, question_id)

    try:
        question_review.save_mark_scheme(
            question,
            mark_scheme.accepted_answers,
            mark_scheme.marking_guidance,
        )
    except ReviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _save(db, question)


@router.post("/{question_id}/mark-scheme/verify", response_model=QuestionResponse)
def verify_mark_scheme(question_id: uuid.UUID, db: Session = Depends(get_db)):
    """Confirm the answer key matches the official mark scheme."""
    question = _get_question_or_404(db, question_id)

    try:
        question_review.verify_mark_scheme(question)
    except ReviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _save(db, question)


@router.put("/{question_id}/topics", response_model=QuestionTopicsResponse)
def set_question_topics(
    question_id: uuid.UUID,
    update: QuestionTopicsUpdate,
    db: Session = Depends(get_db),
):
    """Tag a question with topics (replaces its current topics)."""
    question = _get_question_or_404(db, question_id)

    try:
        topics.set_question_topics(db, question, update.topic_ids)
    except TopicError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    db.commit()
    db.refresh(question)

    return {
        "question_id": question.id,
        "question_number": question.question_number,
        "topics": question.topics,
    }
