"""
Unit tests for the deterministic marking rules (Milestone 2, step 4).
These use unsaved model objects, so they do not need the database.
"""

import pytest

from backend.app.database.models import MarkScheme, Question
from backend.app.services.marking import (
    METHOD_MARK_NOTE,
    NO_MARK_SCHEME_NOTE,
    is_accepted,
    mark_answer,
    normalise_answer,
)


def make_question(accepted: list[str], marks: int = 1, scheme_status: str = "verified") -> Question:
    question = Question(question_number="1", question_text="?", marks=marks, order_index=1)
    question.mark_scheme = MarkScheme(
        accepted_answers=accepted,
        marking_guidance=[],
        verification_status=scheme_status,
    )
    return question


# --- Clean-up rules ------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("71", "71"),
        ("  71  ", "71"),
        ("4 992", "4992"),          # spaces
        ("4,992", "4992"),          # thousands comma
        ("1,004,235", "1004235"),
        ("951,889", "951889"),
        ("1,234.50", "1234.5"),     # thousands comma and trailing zero
        ("7.50", "7.5"),            # trailing decimal zero
        ("7.0", "7"),
        ("32.680", "32.68"),
        ("TEN", "ten"),             # capital letters
        ("−5", "-5"),               # typed minus sign
        ("1/2", "1/2"),             # fractions are not changed
        ("1,5", "1,5"),             # not a thousands group: left alone
        ("12,34", "12,34"),
        ("700", "700"),             # zeros in whole numbers are kept
    ],
)
def test_normalise_answer(raw, expected):
    assert normalise_answer(raw) == expected


# --- Matching -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "answer, accepted",
    [
        ("4992", ["4992"]),
        ("4,992", ["4992"]),
        ("4 992", ["4,992"]),
        ("326.8", ["326.80"]),
        ("7", ["7.0"]),
        ("Ten", ["ten"]),
        ("2 3/5", ["2 3/5"]),
        ("13/5", ["2 3/5", "13/5"]),  # any listed form is accepted
    ],
)
def test_equivalent_answers_are_accepted(answer, accepted):
    assert is_accepted(answer, accepted)


@pytest.mark.parametrize(
    "answer, accepted",
    [
        ("4993", ["4992"]),
        ("2/4", ["1/2"]),       # equivalent fraction not listed
        ("0.5", ["1/2"]),       # equivalent decimal not listed
        ("1,5", ["15"]),        # not a thousands comma
        ("1.5", ["15"]),
        ("70", ["7"]),
        ("71 marks", ["71"]),
        ("", ["71"]),
        ("   ", ["71"]),
        (None, ["71"]),
        ("71", []),             # nothing accepted
        ("", [""]),             # blank accepted entries are ignored
    ],
)
def test_other_answers_are_not_accepted(answer, accepted):
    assert not is_accepted(answer, accepted)


# --- Marks ---------------------------------------------------------------------------


def test_correct_one_mark_answer():
    assert mark_answer(make_question(["71"]), "71") == {
        "marks_awarded": 1,
        "is_correct": True,
        "notes": [],
    }


def test_correct_two_mark_answer_gets_both_marks():
    result = mark_answer(make_question(["19648"], marks=2), "19,648")

    assert result["marks_awarded"] == 2
    assert result["is_correct"] is True
    assert result["notes"] == []


def test_wrong_answer_scores_zero():
    result = mark_answer(make_question(["71"]), "72")

    assert result == {"marks_awarded": 0, "is_correct": False, "notes": []}


def test_wrong_two_mark_answer_reports_method_mark_not_assessed():
    result = mark_answer(make_question(["19648"], marks=2), "19548")

    assert result["marks_awarded"] == 0
    assert result["notes"] == [METHOD_MARK_NOTE]


def test_unanswered_scores_zero():
    assert mark_answer(make_question(["71"]), None)["marks_awarded"] == 0


def test_no_mark_scheme_is_not_marked():
    question = Question(question_number="1", question_text="?", marks=1, order_index=1)

    result = mark_answer(question, "71")

    assert result == {"marks_awarded": None, "is_correct": None, "notes": [NO_MARK_SCHEME_NOTE]}


def test_unverified_mark_scheme_is_not_used():
    question = make_question(["71"], scheme_status="pending_review")

    result = mark_answer(question, "71")

    assert result["marks_awarded"] is None
    assert result["notes"] == [NO_MARK_SCHEME_NOTE]


def test_marking_is_repeatable():
    question = make_question(["4,992"])

    results = {mark_answer(question, "4992")["marks_awarded"] for _ in range(5)}

    assert results == {1}
