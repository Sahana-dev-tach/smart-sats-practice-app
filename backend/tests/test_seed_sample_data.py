"""
Tests for the sample-data script.

The paper is only built, never saved: the session is rolled back, so these
tests leave the database unchanged.
"""

from decimal import Decimal
from fractions import Fraction

import pytest

from backend.app.database.database import SessionLocal
from backend.app.services.marking import is_accepted
from scripts.seed_sample_data import (
    SAMPLE_PAPER_TITLE,
    SAMPLE_QUESTIONS,
    answer_as_text,
    build_sample_paper,
)


@pytest.fixture
def sample_paper():
    db = SessionLocal()
    try:
        yield build_sample_paper(db)
    finally:
        db.rollback()
        db.close()


def test_answers_are_written_like_a_pupil_would():
    assert answer_as_text(915) == "915"
    assert answer_as_text(Decimal("6.35")) == "6.35"
    assert answer_as_text(Fraction(3, 5)) == "3/5"
    assert answer_as_text(Fraction(936, 4)) == "234"


def test_every_division_comes_out_exactly():
    for text, answer, *_ in SAMPLE_QUESTIONS:
        if isinstance(answer, Fraction) and "/" not in text:
            assert answer.denominator == 1, text


def test_spot_check_answers():
    answers = {text: answer_as_text(answer) for text, answer, *_ in SAMPLE_QUESTIONS}
    assert answers["347 + 568 ="] == "915"
    assert answers["10 − 4.38 ="] == "5.62"
    assert answers["3/4 − 1/8 ="] == "5/8"
    assert answers["236 × 24"] == "5664"
    assert answers["864 ÷ 32"] == "27"


def test_paper_is_published_with_verified_mark_schemes(sample_paper):
    assert sample_paper.title == SAMPLE_PAPER_TITLE
    assert sample_paper.verification_status == "published"
    assert len(sample_paper.questions) == len(SAMPLE_QUESTIONS)

    for number, question in enumerate(sample_paper.questions, start=1):
        assert question.question_number == str(number)
        assert question.order_index == number
        assert question.verification_status == "published"
        assert question.published_at is not None
        assert question.mark_scheme.verification_status == "verified"
        assert len(question.topics) == 1


def test_each_official_answer_is_marked_correct(sample_paper):
    for question in sample_paper.questions:
        official = question.mark_scheme.accepted_answers[0]
        assert is_accepted(official, question.mark_scheme.accepted_answers)
        assert not is_accepted("0", question.mark_scheme.accepted_answers)


def test_long_methods_are_worth_two_marks(sample_paper):
    long_questions = [q for q in sample_paper.questions if q.show_your_method]
    assert [q.question_type for q in long_questions] == ["long_multiplication", "long_division"]
    assert all(q.marks == 2 for q in long_questions)


def test_questions_on_the_same_topic_share_one_topic(sample_paper):
    topics_by_name = {}
    for question in sample_paper.questions:
        topic = question.topics[0]
        topics_by_name.setdefault(topic.name, topic)
        assert topics_by_name[topic.name] is topic

    assert sorted(topics_by_name) == [
        "Addition", "Decimals", "Division", "Fractions",
        "Multiplication", "Percentages", "Subtraction",
    ]
