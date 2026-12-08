"""
Regression test against the real 2025 KS2 Mathematics Paper 1: Arithmetic.

The expected values below were checked by eye against the rendered PDF
pages. They record what the extractor produces, including the "[?]"
placeholders that an administrator must resolve: in the PDF, questions 7,
11 and 33 show "×" and question 21 shows "÷", but the text layer contains
"{" and "}" from a special font, so the extractor does not guess them.

The PDF is not stored in git (data/uploads is ignored), so this test is
skipped when the file is not present.
"""

from pathlib import Path

import pytest

from backend.app.services.question_extractor import extract_paper

REFERENCE_PDF = Path("data/uploads/2025_KS2_mathematics_Paper1_arithmetic.pdf")

pytestmark = pytest.mark.skipif(
    not REFERENCE_PDF.exists(), reason="Reference PDF not available"
)

# question number: (page, marks, extracted text)
EXPECTED = {
    1: (4, 1, "7,549 = 7,000 + [ ] + 40 + 9"),
    2: (4, 1, "456 − 385 ="),
    3: (4, 1, "[ ] × 233 = 0"),
    4: (5, 1, "47.65 + 51.783 ="),
    5: (5, 1, "904 − 8 ="),
    6: (5, 1, "84 ÷ 12 ="),
    7: (6, 1, "6 [?] 832 ="),
    8: (6, 1, "12 × 3 × 10 ="),
    9: (6, 1, "326 + [ ] = 380"),
    10: (7, 1, "72 ÷ [ ] = 9"),
    11: (7, 1, "2/5 [?] 5/6 ="),
    12: (7, 1, "540 ÷ 6 ="),
    13: (8, 1, "807 × 8 ="),
    14: (8, 2, "614 × 32"),
    15: (9, 1, "2,000 ÷ 4 ="),
    16: (9, 1, "3 × 8.9 ="),
    17: (9, 1, "326.8 ÷ 10 ="),
    18: (10, 1, "1/3 − 1/9 ="),
    19: (10, 1, "896 ÷ 7 ="),
    20: (10, 1, "1,004,235 − 52,346 ="),
    21: (11, 1, "4,104 [?] 9 ="),
    22: (11, 1, "1/6 + 2/3 + 3/12 ="),
    23: (11, 1, "17 − 3.6 ="),
    24: (12, 1, "2 3/5 + 1 3/5 ="),
    25: (12, 1, "5% of 860 ="),
    26: (12, 1, "5/8 ÷ 3 ="),
    27: (13, 1, "19% of 2,300 ="),
    28: (13, 2, "884 ÷ 17"),
    29: (14, 1, "2 1/6 + 2/5 ="),
    30: (14, 2, "6419 × 74"),
    31: (15, 1, "(5² + 3) − 12 ÷ 4 ="),
    32: (15, 1, "65% of 540 ="),
    33: (16, 1, "3 1/3 [?] 12 ="),
    34: (16, 2, "8190 ÷ 45"),
    35: (17, 1, "3/8 × 240 ="),
    36: (17, 1, "4 3/7 − 1 1/6 ="),
}


@pytest.fixture(scope="module")
def result() -> dict:
    return extract_paper(str(REFERENCE_PDF))


def test_page_types(result):
    page_types = {page["page_number"]: page["page_type"] for page in result["pages"]}

    assert result["page_count"] == 20
    assert page_types[1] == "non_question"  # cover
    assert page_types[2] == "blank"
    assert page_types[3] == "non_question"  # instructions
    assert all(page_types[number] == "questions" for number in range(4, 18))
    assert page_types[18] == "blank"  # [END OF TEST]
    assert page_types[19] == "blank"
    assert page_types[20] == "non_question"  # copyright page


def test_finds_all_36_questions(result):
    assert [q["question_number"] for q in result["questions"]] == list(range(1, 37))
    assert result["warnings"] == []


def test_total_marks_is_40(result):
    assert sum(q["marks"] for q in result["questions"]) == 40


def test_two_mark_questions(result):
    two_mark = [q["question_number"] for q in result["questions"] if q["marks"] == 2]

    assert two_mark == [14, 28, 30, 34]
    for question in result["questions"]:
        assert question["show_your_method"] == (question["marks"] == 2)


@pytest.mark.parametrize("number", sorted(EXPECTED))
def test_question_matches_checked_value(result, number):
    page, marks, text = EXPECTED[number]
    question = result["questions"][number - 1]

    assert question["page_number"] == page
    assert question["marks"] == marks
    assert question["question_text"] == text


def test_unreadable_symbols_are_low_confidence(result):
    low = [q["question_number"] for q in result["questions"] if q["confidence"] == "low"]

    assert low == [7, 11, 21, 33]


def test_licence_detected(result):
    assert result["licence"] == "Open Government Licence v3.0"
    assert result["metadata"]["author"] == "Standards and Testing Agency"
