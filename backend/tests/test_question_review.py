"""
Unit tests for the human verification rules. These use unsaved model
objects, so they do not need the database.
"""

import pytest

from backend.app.database.models import Paper, Question
from backend.app.services.question_review import (
    ReviewError,
    add_question,
    build_questions_from_extraction,
    get_publish_blockers,
    import_mark_schemes,
    publish_paper,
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


def make_paper(*questions: Question) -> Paper:
    paper = Paper(title="Test", subject="Maths", year=2025, paper_number=1,
                  file_path="paper.pdf", verification_status="pending_review")
    for index, question in enumerate(questions, start=1):
        question.question_number = str(index)
        question.order_index = index
        paper.questions.append(question)
    return paper


def make_ready_question(answer: str = "71") -> Question:
    """A verified question with a verified answer key."""
    question = verify_question(make_question())
    save_mark_scheme(question, [answer], [])
    verify_mark_scheme(question)
    return question


def test_cannot_publish_paper_with_unverified_question():
    paper = make_paper(make_ready_question(), make_question())

    with pytest.raises(ReviewError):
        publish_paper(paper)
    assert "Question 2 is not verified." in get_publish_blockers(paper)
    assert paper.verification_status == "pending_review"


def test_cannot_publish_paper_without_answer_key():
    paper = make_paper(verify_question(make_question()))

    assert get_publish_blockers(paper) == ["Question 1 has no mark scheme."]
    with pytest.raises(ReviewError):
        publish_paper(paper)


def test_cannot_publish_paper_with_unverified_answer_key():
    question = verify_question(make_question())
    save_mark_scheme(question, ["71"], [])
    paper = make_paper(question)

    assert get_publish_blockers(paper) == ["Question 1 mark scheme is not verified."]
    with pytest.raises(ReviewError):
        publish_paper(paper)


def test_cannot_publish_empty_paper():
    with pytest.raises(ReviewError):
        publish_paper(make_paper())


def test_publish_paper_when_everything_is_verified():
    paper = make_paper(make_ready_question(), make_ready_question("12"))

    publish_paper(paper)

    assert paper.verification_status == "published"
    assert all(q.verification_status == "published" for q in paper.questions)
    assert all(q.published_at is not None for q in paper.questions)


def test_rejected_questions_do_not_block_publishing():
    paper = make_paper(make_ready_question(), reject_question(make_question()))

    publish_paper(paper)

    assert paper.verification_status == "published"
    assert paper.questions[1].verification_status == "rejected"


def test_editing_a_question_unpublishes_the_paper():
    paper = make_paper(make_ready_question(), make_ready_question())
    publish_paper(paper)

    update_question(paper.questions[0], {"marks": 2})

    assert paper.verification_status == "pending_review"
    assert paper.questions[0].verification_status == "pending_review"
    assert paper.questions[1].verification_status == "verified"
    assert paper.questions[1].published_at is None


def test_changing_answer_key_unpublishes_the_paper():
    paper = make_paper(make_ready_question())
    publish_paper(paper)

    save_mark_scheme(paper.questions[0], ["72"], [])

    assert paper.verification_status == "pending_review"
    assert paper.questions[0].verification_status == "verified"
    assert paper.questions[0].mark_scheme.verification_status == "pending_review"


def test_add_question_manually():
    paper = make_paper(make_question())

    question = add_question(paper, "2", "904 − 8 =", 1, 4, "subtraction")

    assert question.order_index == 2
    assert question.verification_status == "pending_review"
    assert question.extracted_text is None
    with pytest.raises(ReviewError, match="already exists"):
        add_question(paper, "2", "1 + 1 =", 1, None, None)


def test_import_mark_schemes_for_a_paper():
    paper = make_paper(make_question(), make_question())

    imported = import_mark_schemes(paper, [
        {"question_number": "1", "accepted_answers": ["71"], "marking_guidance": []},
        {"question_number": "2", "accepted_answers": ["896"], "marking_guidance": ["Accept 896.0"]},
    ])

    assert imported == 2
    assert paper.questions[1].mark_scheme.accepted_answers == ["896"]
    assert paper.questions[1].mark_scheme.verification_status == "pending_review"


def test_import_with_unknown_question_changes_nothing():
    paper = make_paper(make_question())

    with pytest.raises(ReviewError, match="Question 9"):
        import_mark_schemes(paper, [
            {"question_number": "1", "accepted_answers": ["71"], "marking_guidance": []},
            {"question_number": "9", "accepted_answers": ["5"], "marking_guidance": []},
        ])

    assert paper.questions[0].mark_scheme is None


def test_answer_key_needs_at_least_one_answer():
    with pytest.raises(ReviewError):
        save_mark_scheme(make_question(), ["  "], [])


def test_cannot_verify_missing_answer_key():
    with pytest.raises(ReviewError):
        verify_mark_scheme(make_question())
