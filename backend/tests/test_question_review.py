"""
Unit tests for the human verification rules. These use unsaved model
objects, so they do not need the database.
"""

import pytest

from backend.app.database.models import Question
from backend.app.services.question_review import (
    ReviewError,
    build_questions_from_extraction,
    publish_question,
    reject_question,
    save_mark_scheme,
    update_question,
    verify_mark_scheme,
    verify_question,
)


def make_question(text: str = "456 − 385 =", marks: int | None = 1) -> Question:
    return Question(
        question_number="2",
        question_text=text,
        extracted_text=text,
        marks=marks,
        order_index=1,
        verification_status="pending_review",
    )


def test_build_questions_keeps_extracted_details():
    extracted = [
        {
            "question_number": 7,
            "page_number": 6,
            "question_text": "6 [?] 832 =",
            "marks": 1,
            "question_type": None,
            "show_your_method": False,
            "bbox": [41.0, 71.0, 545.0, 266.0],
            "confidence": "low",
            "warnings": ["Unrecognised symbol(s) shown as [?]"],
        }
    ]

    question = build_questions_from_extraction(extracted)[0]

    assert question.question_number == "7"
    assert question.question_text == "6 [?] 832 ="
    assert question.extracted_text == "6 [?] 832 ="
    assert question.page_number == 6
    assert question.order_index == 1
    assert question.bbox == [41.0, 71.0, 545.0, 266.0]
    assert question.extraction_confidence == "low"
    assert question.verification_status == "pending_review"


def test_verify_question():
    question = verify_question(make_question())

    assert question.verification_status == "verified"
    assert question.verified_at is not None


def test_cannot_verify_with_unknown_symbol():
    with pytest.raises(ReviewError, match=r"\[\?\]"):
        verify_question(make_question(text="6 [?] 832 ="))


def test_cannot_verify_without_marks():
    with pytest.raises(ReviewError, match="marks"):
        verify_question(make_question(marks=None))


def test_cannot_verify_empty_text():
    with pytest.raises(ReviewError):
        verify_question(make_question(text="  "))


def test_correcting_text_keeps_the_original_extraction():
    question = make_question(text="6 [?] 832 =")

    update_question(question, {"question_text": "6 × 832 ="})

    assert question.question_text == "6 × 832 ="
    assert question.extracted_text == "6 [?] 832 ="


def test_editing_a_verified_question_needs_review_again():
    question = verify_question(make_question())

    update_question(question, {"marks": 2})

    assert question.marks == 2
    assert question.verification_status == "pending_review"
    assert question.verified_at is None


def test_saving_unchanged_values_keeps_verification():
    question = verify_question(make_question())

    update_question(question, {"marks": 1, "question_text": "456 − 385 ="})

    assert question.verification_status == "verified"


def test_reject_question():
    question = reject_question(verify_question(make_question()))

    assert question.verification_status == "rejected"
    assert question.verified_at is None


def test_cannot_publish_unverified_question():
    with pytest.raises(ReviewError, match="verified"):
        publish_question(make_question())


def test_cannot_publish_without_answer_key():
    question = verify_question(make_question())

    with pytest.raises(ReviewError, match="answer key"):
        publish_question(question)


def test_cannot_publish_with_unverified_answer_key():
    question = verify_question(make_question())
    save_mark_scheme(question, ["71"], [])

    with pytest.raises(ReviewError, match="answer key"):
        publish_question(question)


def test_publish_after_question_and_answer_key_are_verified():
    question = verify_question(make_question())
    save_mark_scheme(question, ["71"], ["Accept 71 only."])
    verify_mark_scheme(question)

    publish_question(question)

    assert question.verification_status == "published"
    assert question.published_at is not None
    assert question.mark_scheme.accepted_answers == ["71"]


def test_changing_answer_key_unpublishes_question():
    question = verify_question(make_question())
    save_mark_scheme(question, ["71"], [])
    verify_mark_scheme(question)
    publish_question(question)

    save_mark_scheme(question, ["72"], [])

    assert question.verification_status == "verified"
    assert question.published_at is None
    assert question.mark_scheme.verification_status == "pending_review"


def test_answer_key_needs_at_least_one_answer():
    with pytest.raises(ReviewError):
        save_mark_scheme(make_question(), ["  "], [])


def test_cannot_verify_missing_answer_key():
    with pytest.raises(ReviewError):
        verify_mark_scheme(make_question())
