"""
Unit tests for the admin review additions: bulk verification, restoring a
rejected question, renumbering and review progress. These use unsaved model
objects, so they do not need the database.
"""

import uuid

import pytest

from backend.app.database.models import Paper, Question
from backend.app.services.question_review import (
    ReviewError,
    bulk_verify_mark_schemes,
    bulk_verify_questions,
    get_review_progress,
    publish_paper,
    reject_question,
    restore_question,
    save_mark_scheme,
    update_question,
    verify_mark_scheme,
    verify_question,
)


def make_question(text: str = "456 − 385 =", marks: int | None = 1) -> Question:
    # Unsaved questions have no id yet, so give them one for selecting.
    return Question(
        id=uuid.uuid4(),
        question_text=text,
        extracted_text=text,
        marks=marks,
        verification_status="pending_review",
    )


def make_paper(*questions: Question) -> Paper:
    paper = Paper(title="Test", subject="Maths", year=2025, paper_number=1,
                  file_path="paper.pdf", verification_status="pending_review")
    for index, question in enumerate(questions, start=1):
        question.question_number = str(index)
        question.order_index = index
        paper.questions.append(question)
    return paper


def results_by_number(results: list[dict]) -> dict[str, dict]:
    return {item["question_number"]: item for item in results}


# --- Bulk question verification -------------------------------------------

def test_bulk_verify_only_touches_selected_questions():
    paper = make_paper(make_question(), make_question(), make_question())

    results = bulk_verify_questions(paper, [paper.questions[0].id, paper.questions[2].id])

    assert [item["result"] for item in results] == ["verified", "verified"]
    assert paper.questions[0].verification_status == "verified"
    assert paper.questions[1].verification_status == "pending_review"
    assert paper.questions[2].verification_status == "verified"


def test_bulk_verify_skips_invalid_questions_with_reasons():
    unknown = make_question(text="6 [?] 832 =")
    no_marks = make_question(marks=None)
    rejected = reject_question(make_question())
    good = make_question()
    paper = make_paper(unknown, no_marks, rejected, good)

    results = results_by_number(
        bulk_verify_questions(paper, [q.id for q in paper.questions])
    )

    assert results["1"]["result"] == "skipped"
    assert "[?]" in results["1"]["reason"]
    assert results["2"]["result"] == "skipped"
    assert "marks" in results["2"]["reason"]
    assert results["3"]["result"] == "skipped"
    assert "rejected" in results["3"]["reason"]
    assert results["4"] == {
        "question_id": good.id, "question_number": "4", "result": "verified", "reason": None,
    }
    # Skipped questions are left exactly as they were.
    assert unknown.verification_status == "pending_review"
    assert no_marks.verification_status == "pending_review"
    assert rejected.verification_status == "rejected"


def test_bulk_verify_reports_unknown_and_already_verified_questions():
    verified = verify_question(make_question())
    paper = make_paper(verified)
    other_paper_question_id = uuid.uuid4()

    results = bulk_verify_questions(paper, [verified.id, other_paper_question_id])

    assert results[0]["result"] == "already_verified"
    assert results[1] == {
        "question_id": other_paper_question_id,
        "question_number": None,
        "result": "skipped",
        "reason": "This question is not in this paper.",
    }


def test_bulk_verify_ignores_repeated_ids():
    paper = make_paper(make_question())
    question_id = paper.questions[0].id

    results = bulk_verify_questions(paper, [question_id, question_id])

    assert len(results) == 1


def test_bulk_verify_never_publishes():
    question = make_question()
    save_mark_scheme(question, ["71"], [])
    paper = make_paper(question)

    bulk_verify_questions(paper, [question.id])
    bulk_verify_mark_schemes(paper, [question.id])

    # Everything is ready, but publishing is a separate, deliberate step.
    assert get_review_progress(paper)["can_publish"] is True
    assert paper.verification_status == "pending_review"
    assert question.verification_status == "verified"


# --- Bulk mark scheme verification ----------------------------------------

def test_bulk_verify_mark_schemes_only_touches_selected_ones():
    first, second = make_question(), make_question()
    save_mark_scheme(first, ["71"], [])
    save_mark_scheme(second, ["896"], [])
    paper = make_paper(first, second)

    results = bulk_verify_mark_schemes(paper, [first.id])

    assert results[0]["result"] == "verified"
    assert first.mark_scheme.verification_status == "verified"
    assert second.mark_scheme.verification_status == "pending_review"


def test_bulk_verify_mark_schemes_skips_missing_and_rejected():
    no_answer_key = make_question()
    rejected = make_question()
    save_mark_scheme(rejected, ["5"], [])
    reject_question(rejected)
    already = make_question()
    save_mark_scheme(already, ["7"], [])
    verify_mark_scheme(already)
    paper = make_paper(no_answer_key, rejected, already)

    results = results_by_number(
        bulk_verify_mark_schemes(paper, [q.id for q in paper.questions])
    )

    assert results["1"]["result"] == "skipped"
    assert "no answer key" in results["1"]["reason"]
    assert results["2"]["result"] == "skipped"
    assert "rejected" in results["2"]["reason"]
    assert results["3"]["result"] == "already_verified"
    assert rejected.mark_scheme.verification_status == "pending_review"


def test_publishing_still_needs_mark_schemes_after_bulk_verify():
    paper = make_paper(make_question(), make_question())

    bulk_verify_questions(paper, [q.id for q in paper.questions])

    assert get_review_progress(paper)["blockers"] == [
        "Question 1 has no mark scheme.",
        "Question 2 has no mark scheme.",
    ]
    with pytest.raises(ReviewError):
        publish_paper(paper)


# --- Rejected questions ----------------------------------------------------

def test_cannot_verify_a_rejected_question():
    with pytest.raises(ReviewError, match="Restore"):
        verify_question(reject_question(make_question()))


def test_cannot_verify_the_answer_key_of_a_rejected_question():
    question = make_question()
    save_mark_scheme(question, ["71"], [])
    reject_question(question)

    with pytest.raises(ReviewError, match="rejected"):
        verify_mark_scheme(question)


def test_restore_a_rejected_question():
    question = restore_question(reject_question(make_question()))

    assert question.verification_status == "pending_review"
    assert verify_question(question).verification_status == "verified"


def test_only_rejected_questions_can_be_restored():
    with pytest.raises(ReviewError):
        restore_question(make_question())


def test_restoring_a_question_unpublishes_the_paper():
    ready = make_question()
    verify_question(ready)
    save_mark_scheme(ready, ["71"], [])
    verify_mark_scheme(ready)
    paper = make_paper(ready, reject_question(make_question()))
    publish_paper(paper)

    restore_question(paper.questions[1])

    assert paper.verification_status == "pending_review"
    assert ready.verification_status == "verified"


# --- Renumbering -----------------------------------------------------------

def test_renumbering_a_verified_question_needs_review_again():
    paper = make_paper(verify_question(make_question()))

    update_question(paper.questions[0], {"question_number": " 12a "})

    assert paper.questions[0].question_number == "12a"
    assert paper.questions[0].verification_status == "pending_review"


def test_cannot_give_two_questions_the_same_number():
    paper = make_paper(make_question(), make_question())

    with pytest.raises(ReviewError, match="already exists"):
        update_question(paper.questions[1], {"question_number": "1"})
    assert paper.questions[1].question_number == "2"


def test_keeping_the_same_number_keeps_verification():
    paper = make_paper(verify_question(make_question()))

    update_question(paper.questions[0], {"question_number": "1"})

    assert paper.questions[0].verification_status == "verified"


# --- Review progress -------------------------------------------------------

def test_review_progress_counts():
    verified = verify_question(make_question())
    save_mark_scheme(verified, ["71"], [])
    verify_mark_scheme(verified)
    paper = make_paper(verified, make_question(), reject_question(make_question()))

    progress = get_review_progress(paper)

    assert progress["question_count"] == 3
    assert progress["questions_by_status"] == {
        "pending_review": 1, "verified": 1, "rejected": 1, "published": 0,
    }
    assert progress["mark_schemes_verified"] == 1
    assert progress["can_publish"] is False
    assert progress["blockers"] == [
        "Question 2 is not verified.",
        "Question 2 has no mark scheme.",
    ]
