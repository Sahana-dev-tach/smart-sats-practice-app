"""
Human verification workflow for papers, questions and mark schemes.

Rules:
- Extracted questions always start as "pending_review".
- A question can only be verified when it has text, marks, and no
  unresolved "[?]" symbols left by the extractor.
- Changing the number, text or marks sends a question back to "pending_review".
- A rejected question must be restored before it can be verified again.
- The answer key (mark scheme) is entered and verified separately.
- A paper can only be published when every question that has not been
  rejected is verified and has a verified mark scheme. Publishing the paper
  publishes those questions for student practice.
- Any change to a published paper's questions or answer keys takes the
  paper out of practice until it is published again.
- Bulk verification only touches the items an administrator selected. Each
  item goes through the same checks as verifying it alone; items that fail
  are skipped with the reason, and nothing is ever published by it.

Nothing here generates questions or answers: all content comes from the
PDF or from an administrator.
"""

from datetime import datetime, timezone

import uuid

from backend.app.database.models import MarkScheme, Paper, Question
from backend.app.database.models.question import QUESTION_STATUSES
from backend.app.services.question_extractor import UNKNOWN_SYMBOL

PAPER_PENDING = "pending_review"
PAPER_PUBLISHED = "published"


class ReviewError(Exception):
    """Raised when a review action is not allowed in the current state."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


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


def _unpublish_paper(paper: Paper | None) -> None:
    """Take a paper out of student practice so it can be checked again."""
    if paper is None or paper.verification_status != PAPER_PUBLISHED:
        return

    paper.verification_status = PAPER_PENDING
    for question in paper.questions:
        if question.verification_status == "published":
            question.verification_status = "verified"
            question.published_at = None


def add_question(paper: Paper, question_number: str, question_text: str,
                 marks: int, page_number: int | None,
                 question_type: str | None) -> Question:
    """Add a question the extractor missed, typed in by an administrator."""
    question_number = question_number.strip()
    question_text = question_text.strip()

    if not question_number or not question_text:
        raise ReviewError("Question number and text are required.")

    if any(q.question_number == question_number for q in paper.questions):
        raise ReviewError(f"Question {question_number} already exists in this paper.")

    question = Question(
        question_number=question_number,
        question_text=question_text,
        marks=marks,
        page_number=page_number,
        question_type=question_type,
        order_index=max((q.order_index for q in paper.questions), default=0) + 1,
        extraction_warnings=["Added manually by an administrator."],
        verification_status="pending_review",
    )
    paper.questions.append(question)
    _unpublish_paper(paper)
    return question


def update_question(question: Question, changes: dict) -> Question:
    """Apply an administrator's corrections to a question."""
    content_changed = False

    # The number is checked first: mark schemes are imported by number, so
    # two questions of one paper must never share it.
    if changes.get("question_number") is not None:
        new_number = changes["question_number"].strip()
        if not new_number:
            raise ReviewError("Question number cannot be empty.")
        if new_number != question.question_number:
            other_questions = question.paper.questions if question.paper else []
            if any(q is not question and q.question_number == new_number
                   for q in other_questions):
                raise ReviewError(f"Question {new_number} already exists in this paper.")
            question.question_number = new_number
            content_changed = True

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
        _unpublish_paper(question.paper)
        question.verification_status = "pending_review"
        question.verified_at = None
        question.published_at = None

    return question


def verify_question(question: Question) -> Question:
    """Mark a question as checked against the original PDF."""
    if question.verification_status == "published":
        raise ReviewError("The question is already published.")

    if question.verification_status == "rejected":
        raise ReviewError("The question is rejected. Restore it before verifying.")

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
    question.verified_at = _now()
    return question


def reject_question(question: Question) -> Question:
    """Reject a candidate that is not a real question (or is unusable)."""
    _unpublish_paper(question.paper)
    question.verification_status = "rejected"
    question.verified_at = None
    question.published_at = None
    return question


def restore_question(question: Question) -> Question:
    """Bring back a question that was rejected by mistake. It needs verifying again."""
    if question.verification_status != "rejected":
        raise ReviewError("Only a rejected question can be restored.")

    # The paper now has one more question to check, so it cannot stay published.
    _unpublish_paper(question.paper)
    question.verification_status = "pending_review"
    question.verified_at = None
    question.published_at = None
    return question


def save_mark_scheme(question: Question, accepted_answers: list[str],
                     marking_guidance: list[str]) -> MarkScheme:
    """Create or replace the answer key for a question (needs verifying)."""
    answers = [answer.strip() for answer in accepted_answers if answer.strip()]
    if not answers:
        raise ReviewError(
            f"Question {question.question_number}: enter at least one accepted answer."
        )

    # A published paper must not stay live with an unchecked answer key.
    _unpublish_paper(question.paper)

    if question.mark_scheme is None:
        question.mark_scheme = MarkScheme(accepted_answers=[], marking_guidance=[])

    mark_scheme = question.mark_scheme
    mark_scheme.accepted_answers = answers
    mark_scheme.marking_guidance = [g.strip() for g in marking_guidance if g.strip()]
    mark_scheme.verification_status = "pending_review"
    mark_scheme.verified_at = None

    return mark_scheme


def import_mark_schemes(paper: Paper, entries: list[dict]) -> int:
    """
    Import the answer key for several questions at once, e.g. typed up from
    the official mark scheme. Every entry is checked before anything is
    saved, so a mistake in one entry changes nothing.

    Each entry: {"question_number", "accepted_answers", "marking_guidance"}.
    Imported answer keys still need verifying one by one.
    """
    questions_by_number = {q.question_number: q for q in paper.questions}
    seen_numbers = set()

    for entry in entries:
        number = str(entry["question_number"]).strip()
        if number not in questions_by_number:
            raise ReviewError(f"Question {number} is not in this paper.")
        if number in seen_numbers:
            raise ReviewError(f"Question {number} appears more than once.")
        if not any(answer.strip() for answer in entry["accepted_answers"]):
            raise ReviewError(f"Question {number}: enter at least one accepted answer.")
        seen_numbers.add(number)

    for entry in entries:
        save_mark_scheme(
            questions_by_number[str(entry["question_number"]).strip()],
            entry["accepted_answers"],
            entry.get("marking_guidance", []),
        )

    return len(entries)


def verify_mark_scheme(question: Question) -> MarkScheme:
    """Confirm the answer key matches the official mark scheme."""
    mark_scheme = question.mark_scheme
    if mark_scheme is None:
        raise ReviewError("This question has no answer key yet.")

    if question.verification_status == "rejected":
        raise ReviewError("The question is rejected, so its answer key is not used.")

    mark_scheme.verification_status = "verified"
    mark_scheme.verified_at = _now()
    return mark_scheme


def _bulk_verify(paper: Paper, question_ids: list[uuid.UUID], is_verified, verify) -> list[dict]:
    """
    Verify the selected items of one paper, one at a time, with the same
    checks as verifying each alone. A failed check skips that item only.
    The caller saves all the changes together, in one transaction.
    """
    questions_by_id = {q.id: q for q in paper.questions}
    results = []

    # dict.fromkeys drops repeated ids but keeps the administrator's order.
    for question_id in dict.fromkeys(question_ids):
        question = questions_by_id.get(question_id)
        item = {
            "question_id": question_id,
            "question_number": question.question_number if question else None,
            "result": "skipped",
            "reason": None,
        }

        if question is None:
            item["reason"] = "This question is not in this paper."
        elif is_verified(question):
            item["result"] = "already_verified"
        else:
            try:
                verify(question)
                item["result"] = "verified"
            except ReviewError as exc:
                item["reason"] = str(exc)

        results.append(item)

    return results


def bulk_verify_questions(paper: Paper, question_ids: list[uuid.UUID]) -> list[dict]:
    """Verify the questions an administrator selected after checking them."""
    return _bulk_verify(
        paper,
        question_ids,
        is_verified=lambda q: q.verification_status in ("verified", "published"),
        verify=verify_question,
    )


def bulk_verify_mark_schemes(paper: Paper, question_ids: list[uuid.UUID]) -> list[dict]:
    """Verify the answer keys of the questions an administrator selected."""
    return _bulk_verify(
        paper,
        question_ids,
        is_verified=lambda q: (
            q.mark_scheme is not None
            and q.mark_scheme.verification_status == "verified"
        ),
        verify=verify_mark_scheme,
    )


def get_review_progress(paper: Paper) -> dict:
    """How far the review of a paper has got, for the admin screens."""
    questions_by_status = {status: 0 for status in QUESTION_STATUSES}
    for question in paper.questions:
        questions_by_status[question.verification_status] += 1

    blockers = get_publish_blockers(paper)
    return {
        "question_count": len(paper.questions),
        "questions_by_status": questions_by_status,
        "mark_schemes_verified": sum(
            1
            for q in paper.questions
            if q.mark_scheme is not None
            and q.mark_scheme.verification_status == "verified"
        ),
        "can_publish": not blockers,
        "blockers": blockers,
    }


def get_publish_blockers(paper: Paper) -> list[str]:
    """List everything that still stops the paper from being published."""
    blockers = []
    required = [q for q in paper.questions if q.verification_status != "rejected"]

    if not required:
        blockers.append("The paper has no questions to publish.")

    for question in sorted(required, key=lambda q: q.order_index):
        label = f"Question {question.question_number}"
        if question.verification_status not in ("verified", "published"):
            blockers.append(f"{label} is not verified.")
        if question.mark_scheme is None:
            blockers.append(f"{label} has no mark scheme.")
        elif question.mark_scheme.verification_status != "verified":
            blockers.append(f"{label} mark scheme is not verified.")

    return blockers


def publish_paper(paper: Paper) -> Paper:
    """Publish a fully verified paper and its questions for student practice."""
    blockers = get_publish_blockers(paper)
    if blockers:
        raise ReviewError(
            "The paper cannot be published yet: " + " ".join(blockers)
        )

    published_at = _now()
    for question in paper.questions:
        if question.verification_status == "verified":
            question.verification_status = "published"
            question.published_at = published_at

    paper.verification_status = PAPER_PUBLISHED
    return paper
