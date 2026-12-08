"""
Human verification workflow for extracted questions.

Rules:
- Extracted questions always start as "pending_review".
- A question can only be verified when it has text, marks, and no
  unresolved "[?]" symbols left by the extractor.
- Changing the text or marks sends a question back to "pending_review".
- The answer key (mark scheme) is entered and verified separately.
- Only a verified question with a verified mark scheme can be published.

Nothing here generates questions or answers: all content comes from the
PDF or from an administrator.
"""

from datetime import datetime, timezone

from backend.app.database.models import MarkScheme, Question
from backend.app.services.question_extractor import UNKNOWN_SYMBOL


class ReviewError(Exception):
    """Raised when a review action is not allowed in the current state."""


def build_questions_from_extraction(extracted_questions: list[dict]) -> list[Question]:
    """Turn extractor output into unsaved Question records."""
    questions = []

    for order_index, extracted in enumerate(extracted_questions, start=1):
        questions.append(
            Question(
                question_number=str(extracted["question_number"]),
                question_text=extracted["question_text"],
                extracted_text=extracted["question_text"],
                question_type=extracted["question_type"],
                marks=extracted["marks"],
                page_number=extracted["page_number"],
                order_index=order_index,
                show_your_method=extracted["show_your_method"],
                bbox=extracted["bbox"],
                extraction_confidence=extracted["confidence"],
                extraction_warnings=extracted["warnings"],
                verification_status="pending_review",
            )
        )

    return questions


def _send_back_to_review(question: Question) -> None:
    question.verification_status = "pending_review"
    question.verified_at = None
    question.published_at = None


def update_question(question: Question, changes: dict) -> Question:
    """Apply an administrator's corrections to a question."""
    content_changed = False

    for field in ("question_text", "marks", "question_type", "show_your_method"):
        if field in changes and changes[field] is not None:
            new_value = changes[field]
            if field == "question_text":
                new_value = new_value.strip()
                if not new_value:
                    raise ReviewError("Question text cannot be empty.")
            if getattr(question, field) != new_value:
                setattr(question, field, new_value)
                content_changed = True

    # A changed question must be checked again before students see it.
    if content_changed and question.verification_status != "rejected":
        _send_back_to_review(question)

    return question


def verify_question(question: Question) -> Question:
    """Mark a question as checked against the original PDF."""
    if question.verification_status == "published":
        raise ReviewError("The question is already published.")

    if not question.question_text.strip():
        raise ReviewError("Add the question text before verifying.")

    if UNKNOWN_SYMBOL in question.question_text:
        raise ReviewError(
            f"Replace every {UNKNOWN_SYMBOL} with the symbol shown in the "
            "original PDF before verifying."
        )

    if question.marks is None:
        raise ReviewError("Enter the marks before verifying.")

    question.verification_status = "verified"
    question.verified_at = datetime.now(timezone.utc)
    return question


def reject_question(question: Question) -> Question:
    """Reject a candidate that is not a real question (or is unusable)."""
    question.verification_status = "rejected"
    question.verified_at = None
    question.published_at = None
    return question


def publish_question(question: Question) -> Question:
    """Make a verified question available for student practice."""
    if question.verification_status == "published":
        return question

    if question.verification_status != "verified":
        raise ReviewError("Only verified questions can be published.")

    mark_scheme = question.mark_scheme
    if mark_scheme is None or mark_scheme.verification_status != "verified":
        raise ReviewError(
            "The answer key must be entered and verified before publishing."
        )

    question.verification_status = "published"
    question.published_at = datetime.now(timezone.utc)
    return question


def save_mark_scheme(question: Question, accepted_answers: list[str],
                     marking_guidance: list[str]) -> MarkScheme:
    """Create or replace the answer key for a question (needs verifying)."""
    answers = [answer.strip() for answer in accepted_answers if answer.strip()]
    if not answers:
        raise ReviewError("Enter at least one accepted answer.")

    if question.mark_scheme is None:
        question.mark_scheme = MarkScheme(accepted_answers=[], marking_guidance=[])

    mark_scheme = question.mark_scheme
    mark_scheme.accepted_answers = answers
    mark_scheme.marking_guidance = [g.strip() for g in marking_guidance if g.strip()]
    mark_scheme.verification_status = "pending_review"
    mark_scheme.verified_at = None

    # A published question must not stay live with an unchecked answer key.
    if question.verification_status == "published":
        question.verification_status = "verified"
        question.published_at = None

    return mark_scheme


def verify_mark_scheme(question: Question) -> MarkScheme:
    """Confirm the answer key matches the official mark scheme."""
    mark_scheme = question.mark_scheme
    if mark_scheme is None:
        raise ReviewError("This question has no answer key yet.")

    mark_scheme.verification_status = "verified"
    mark_scheme.verified_at = datetime.now(timezone.utc)
    return mark_scheme
