"""
Unit tests for calculated answer suggestions. No database needed.
"""

import uuid

import pytest

from backend.app.database.models import MarkScheme, Paper, Question
from backend.app.services.answer_calculator import (
    CannotCalculate,
    calculate_answer,
    suggest_answer_keys,
)


@pytest.mark.parametrize(
    "text, expected",
    [
        # Whole numbers, with thousands commas
        ("456 − 385 =", ["71"]),
        ("6 × 832 =", ["4992"]),
        ("12 × 3 × 10 =", ["360"]),
        ("2,000 ÷ 4 =", ["500"]),
        ("1,004,235 − 52,346 =", ["951889"]),
        # Long multiplication and division have no "="
        ("614 × 32", ["19648"]),
        ("8190 ÷ 45", ["182"]),
        # Decimals are answered as decimals
        ("47.65 + 51.783 =", ["99.433"]),
        ("3 × 8.9 =", ["26.7"]),
        ("326.8 ÷ 10 =", ["32.68"]),
        ("17 − 3.6 =", ["13.4"]),
        # Percentages and "of"
        ("5% of 860 =", ["43"]),
        ("19% of 2,300 =", ["437"]),
        ("12.5% of 30 =", ["3.75"]),
        ("1/3 of 210 =", ["70"]),
        # Fractions: simplest form; mixed number and improper fraction above 1
        ("2/5 × 5/6 =", ["1/3"]),
        ("1/3 − 1/9 =", ["2/9"]),
        ("5/8 ÷ 3 =", ["5/24"]),
        ("1/6 + 2/3 + 3/12 =", ["1 1/12", "13/12"]),
        ("2 3/5 + 1 3/5 =", ["4 1/5", "21/5"]),
        ("4 3/7 − 1 1/6 =", ["3 11/42", "137/42"]),
        ("3 1/3 × 12 =", ["40"]),
        # Order of operations, brackets and powers
        ("(5² + 3) − 12 ÷ 4 =", ["25"]),
        ("2 + 3 × 4 =", ["14"]),
        ("2³ − 1 =", ["7"]),
        # Missing numbers, on either side and in any position
        ("326 + [ ] = 380", ["54"]),
        ("72 ÷ [ ] = 9", ["8"]),
        ("[ ] × 233 = 0", ["0"]),
        ("7,549 = 7,000 + [ ] + 40 + 9", ["500"]),
        ("[ ] − 15 = 27", ["42"]),
        ("100 − [ ] = 37", ["63"]),
        ("[ ] ÷ 4 = 12", ["48"]),
        # Whole numbers that do not divide exactly
        ("10 ÷ 4", ["2 r 2", "2 1/2", "5/2", "2.5"]),
        ("10 ÷ 3 =", ["3 r 1", "3 1/3", "10/3"]),
    ],
)
def test_calculates_ks2_arithmetic(text, expected):
    assert calculate_answer(text) == expected


@pytest.mark.parametrize(
    "text, reason",
    [
        ("6 [?] 832 =", r"Replace the \[\?\]"),
        ("Circle the largest number", "not part of a calculation"),
        ("456 − =", "incomplete"),
        ("(5 + 3 =", "bracket"),
        ("[ ] + [ ] = 10", "one missing number"),
        ("4 + 5 = 9 + 1 =", "ending with"),
        ("7 ÷ 0 =", "divides by 0"),
        ("[ ] × 0 = 0", "Any number"),
        ("2/0 + 1 =", "denominator"),
        ("", "no calculation"),
    ],
)
def test_refuses_what_it_cannot_read(text, reason):
    with pytest.raises(CannotCalculate, match=reason):
        calculate_answer(text)


def make_question(number: str, text: str, status: str = "pending_review", answers=None) -> Question:
    question = Question(
        id=uuid.uuid4(),
        question_number=number,
        question_text=text,
        marks=1,
        order_index=int(number),
        verification_status=status,
    )
    if answers is not None:
        question.mark_scheme = MarkScheme(
            accepted_answers=answers, marking_guidance=[], verification_status="pending_review"
        )
    return question


def test_suggestions_for_a_paper():
    paper = Paper(title="Test", subject="Maths", year=2025, paper_number=1, file_path="paper.pdf")
    paper.questions = [
        make_question("1", "456 − 385 ="),
        make_question("2", "6 [?] 832 ="),
        make_question("3", "Turn over", status="rejected"),
        make_question("4", "6 × 832 =", answers=["4,992"]),
        make_question("5", "807 × 8 =", answers=["6465"]),  # a typing mistake
    ]

    suggestions = {s["question_number"]: s for s in suggest_answer_keys(paper)}

    assert set(suggestions) == {"1", "2", "4", "5"}  # rejected questions are left out
    assert suggestions["1"]["accepted_answers"] == ["71"]
    assert suggestions["1"]["saved_key_accepts_calculated"] is None
    assert suggestions["2"]["accepted_answers"] == []
    assert "[?]" in suggestions["2"]["reason"]
    # The saved key is compared the same way marking compares answers.
    assert suggestions["4"]["saved_key_accepts_calculated"] is True
    assert suggestions["5"]["saved_key_accepts_calculated"] is False


def test_suggestions_change_nothing():
    question = make_question("1", "456 − 385 =")
    paper = Paper(title="Test", subject="Maths", year=2025, paper_number=1, file_path="paper.pdf")
    paper.questions = [question]

    suggest_answer_keys(paper)

    assert question.mark_scheme is None
    assert question.verification_status == "pending_review"
