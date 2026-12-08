"""
Unit tests for PDF question extraction, using synthetic PDFs built with
PyMuPDF (see synthetic_pdfs.py), so the results are repeatable.
"""

import pymupdf
import pytest

from backend.app.services.question_extractor import (
    PdfExtractionError,
    extract_paper,
    extract_questions_from_pdf,
    inspect_pdf,
)
from backend.tests import synthetic_pdfs as sp


def question_by_number(questions: list[dict], number: int) -> dict:
    return next(q for q in questions if q["question_number"] == number)


@pytest.fixture
def full_paper(tmp_path) -> str:
    """Cover, blank page, instructions, two question pages, licence page."""
    pdf = pymupdf.open()
    sp.add_cover_page(pdf)
    sp.add_blank_page(pdf, 2)
    sp.add_instructions_page(pdf, 3)

    page = sp.new_page(pdf, 4)
    sp.add_simple_question(page, 1, 60, "456 - 385 =")
    sp.add_simple_question(page, 2, 300, "904 - 8 =")
    sp.add_simple_question(page, 3, 540, "84 ÷ 12 =")

    page = sp.new_page(pdf, 5)
    sp.add_simple_question(page, 4, 60, "12 × 3 × 10 =")
    sp.add_simple_question(page, 5, 300, "5% of 860 =")

    sp.add_licence_page(pdf, 6)
    return sp.save(pdf, tmp_path / "paper.pdf")


# --- Page inspection ---------------------------------------------------------


def test_inspect_pdf_reports_page_details(full_paper):
    pages = inspect_pdf(full_paper)

    assert len(pages) == 6
    first = pages[0]
    assert first["page_number"] == 1
    assert first["width"] == 595
    assert first["height"] == 842
    assert first["word_count"] > 0
    assert first["text_block_count"] > 0
    assert "Helvetica-Bold" in first["fonts"]

    question_page = pages[3]
    assert question_page["drawing_count"] > 0
    assert question_page["rectangle_count"] >= 3
    assert question_page["image_count"] == 0


def test_inspect_pdf_classifies_pages(full_paper):
    page_types = [page["page_type"] for page in inspect_pdf(full_paper)]

    assert page_types == [
        "non_question",  # cover
        "blank",
        "non_question",  # instructions
        "questions",
        "questions",
        "non_question",  # licence / back page
    ]


def test_blank_and_instruction_pages_produce_no_questions(full_paper):
    pages = inspect_pdf(full_paper)

    for page in pages[:3]:
        assert page["question_numbers"] == []


def test_page_with_no_text_is_blank(tmp_path):
    pdf = pymupdf.open()
    pdf.new_page()
    path = sp.save(pdf, tmp_path / "empty.pdf")

    result = extract_paper(path)

    assert result["pages"][0]["page_type"] == "blank"
    assert result["questions"] == []
    assert "No questions were found in this PDF." in result["warnings"]


def test_detects_open_government_licence(full_paper):
    assert extract_paper(full_paper)["licence"] == "Open Government Licence v3.0"


# --- Question numbers, text and marks ---------------------------------------


def test_identifies_question_numbers(full_paper):
    questions = extract_questions_from_pdf(full_paper)

    assert [q["question_number"] for q in questions] == [1, 2, 3, 4, 5]
    assert [q["page_number"] for q in questions] == [4, 4, 4, 5, 5]


def test_extracts_question_text(full_paper):
    questions = extract_questions_from_pdf(full_paper)

    assert question_by_number(questions, 1)["question_text"] == "456 - 385 ="
    assert question_by_number(questions, 3)["question_text"] == "84 ÷ 12 ="
    assert question_by_number(questions, 4)["question_text"] == "12 × 3 × 10 ="
    assert question_by_number(questions, 5)["question_text"] == "5% of 860 ="


def test_header_footer_and_marks_are_not_in_question_text(full_paper):
    for question in extract_questions_from_pdf(full_paper):
        text = question["question_text"]
        assert "Downloaded" not in text
        assert "Page" not in text
        assert "mark" not in text


def test_simple_questions_have_high_confidence(full_paper):
    question = question_by_number(extract_questions_from_pdf(full_paper), 1)

    assert question["confidence"] == "high"
    assert question["warnings"] == []


def test_identifies_one_mark_questions(full_paper):
    for question in extract_questions_from_pdf(full_paper):
        assert question["marks"] == 1


def test_identifies_question_types(full_paper):
    questions = extract_questions_from_pdf(full_paper)

    assert question_by_number(questions, 1)["question_type"] == "subtraction"
    assert question_by_number(questions, 3)["question_type"] == "division"
    assert question_by_number(questions, 4)["question_type"] == "multiplication"
    assert question_by_number(questions, 5)["question_type"] == "percentages"


def test_marks_label_goes_to_the_question_above_it(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_simple_question(page, 1, 60, "1 + 1 =", marks=1)
    sp.add_simple_question(page, 2, 300, "2 + 2 =", marks=2)
    sp.add_simple_question(page, 3, 540, "3 + 3 =", marks=1)
    path = sp.save(pdf, tmp_path / "marks.pdf")

    questions = extract_questions_from_pdf(path)

    assert [q["marks"] for q in questions] == [1, 2, 1]


def test_question_without_marks_label_is_flagged(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_question_number(page, 1, 80)
    sp.add_text(page, sp.QUESTION_X, 77, "25 + 15 =")
    path = sp.save(pdf, tmp_path / "no_marks.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["marks"] is None
    assert question["confidence"] == "low"
    assert "No marks label was found for this question." in question["warnings"]


def test_two_marks_labels_for_one_question_are_not_guessed(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_question_number(page, 1, 80)
    sp.add_text(page, sp.QUESTION_X, 77, "25 + 15 =")
    sp.add_marks(page, 150, 1)
    sp.add_marks(page, 250, 2)
    path = sp.save(pdf, tmp_path / "two_marks.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["marks"] is None
    assert question["confidence"] == "low"


# --- Layout: pages with two or three questions, ordering ---------------------


def test_pages_with_two_and_three_questions(full_paper):
    pages = inspect_pdf(full_paper)

    assert pages[3]["question_numbers"] == [1, 2, 3]
    assert pages[4]["question_numbers"] == [4, 5]


def test_questions_written_out_of_order_in_the_pdf(tmp_path):
    """Text order in the file is 4, 6, 5 but the page shows 4, 5, 6."""
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 5)
    sp.add_simple_question(page, 4, 60, "47 + 51 =")
    sp.add_simple_question(page, 6, 540, "84 ÷ 12 =")
    sp.add_simple_question(page, 5, 300, "904 - 8 =", marks=2)
    path = sp.save(pdf, tmp_path / "out_of_order.pdf")

    questions = extract_questions_from_pdf(path)

    assert [q["question_number"] for q in questions] == [4, 5, 6]
    assert question_by_number(questions, 5)["question_text"] == "904 - 8 ="
    assert question_by_number(questions, 5)["marks"] == 2
    assert question_by_number(questions, 6)["question_text"] == "84 ÷ 12 ="


def test_higher_number_printed_above_lower_number(tmp_path):
    """Numbers are not assumed to increase down the page."""
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_simple_question(page, 2, 60, "2 + 2 =", marks=2)
    sp.add_simple_question(page, 1, 300, "1 + 1 =", marks=1)
    path = sp.save(pdf, tmp_path / "reversed.pdf")

    questions = extract_questions_from_pdf(path)

    assert [q["question_number"] for q in questions] == [1, 2]
    assert questions[0]["question_text"] == "1 + 1 ="
    assert questions[0]["marks"] == 1
    assert questions[1]["question_text"] == "2 + 2 ="
    assert questions[1]["marks"] == 2


def test_questions_in_different_vertical_positions(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_simple_question(page, 1, 120, "10 + 10 =")
    sp.add_simple_question(page, 2, 470, "20 + 20 =")
    path = sp.save(pdf, tmp_path / "positions.pdf")

    questions = extract_questions_from_pdf(path)

    assert [q["question_text"] for q in questions] == ["10 + 10 =", "20 + 20 ="]
    assert [q["marks"] for q in questions] == [1, 1]


def test_plain_digits_in_the_margin_are_not_question_numbers(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_simple_question(page, 1, 60, "1 + 1 =")
    # A non-bold body-coloured digit near the left edge (e.g. part of a
    # column calculation) must not start a new question.
    sp.add_text(page, 60, 400, "4")
    path = sp.save(pdf, tmp_path / "margin_digit.pdf")

    assert [q["question_number"] for q in extract_questions_from_pdf(path)] == [1]


def test_bounding_box_contains_the_question(full_paper):
    question = question_by_number(extract_questions_from_pdf(full_paper), 2)
    x0, y0, x1, y1 = question["bbox"]

    # Question 2's slot starts at y=300 on an A4 page.
    assert 0 <= x0 < 47
    assert 280 < y0 < 310
    assert x1 > sp.MARKS_X
    assert y1 < 540
    assert question["text_items"]
    assert "bbox" in question["text_items"][0]


# --- Missing-number boxes ------------------------------------------------------


def test_missing_number_box_in_the_middle(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_question_number(page, 1, 80)
    x = sp.add_text(page, sp.QUESTION_X, 77, "7,549 = 7,000 + ")
    x = sp.add_box(page, x + 2, 77)
    sp.add_text(page, x + 2, 77, " + 40 + 9")
    sp.add_grid(page, 120, 260)
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "missing.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == "7,549 = 7,000 + [ ] + 40 + 9"
    assert question["question_type"] == "missing_number"
    assert question["confidence"] == "medium"
    assert question["answer_box_count"] == 0


def test_missing_number_box_at_the_start(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_question_number(page, 3, 80)
    x = sp.add_box(page, sp.QUESTION_X, 77)
    sp.add_text(page, x + 2, 77, " × 233 = 0")
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "missing_start.pdf")

    assert extract_questions_from_pdf(path)[0]["question_text"] == "[ ] × 233 = 0"


def test_answer_box_below_the_question_is_not_in_the_text(full_paper):
    question = question_by_number(extract_questions_from_pdf(full_paper), 1)

    assert "[ ]" not in question["question_text"]
    # The marker's box in the marks column is not counted either.
    assert question["answer_box_count"] == 1


# --- Fractions, powers and vertical layouts -----------------------------------


def test_fractions_are_rebuilt_from_stacked_numbers(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 10)
    sp.add_question_number(page, 18, 88)
    x = sp.add_fraction(page, sp.QUESTION_X, 82, "1", "3")
    x = sp.add_text(page, x, 88, " - ")
    x = sp.add_fraction(page, x, 82, "1", "9")
    sp.add_text(page, x, 88, " = ")
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "fractions.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == "1/3 - 1/9 ="
    assert question["question_type"] == "fractions"
    assert question["confidence"] == "medium"


def test_mixed_numbers(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 12)
    sp.add_question_number(page, 24, 88)
    x = sp.add_text(page, sp.QUESTION_X, 88, "2")
    x = sp.add_fraction(page, x + 2, 82, "3", "5")
    x = sp.add_text(page, x, 88, " + 1")
    x = sp.add_fraction(page, x + 2, 82, "3", "5")
    sp.add_text(page, x, 88, " = ")
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "mixed.pdf")

    assert extract_questions_from_pdf(path)[0]["question_text"] == "2 3/5 + 1 3/5 ="


def test_fraction_with_two_digit_denominator(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 11)
    sp.add_question_number(page, 22, 88)
    x = sp.add_fraction(page, sp.QUESTION_X, 82, "3", "12")
    sp.add_text(page, x, 88, " = ")
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "denominator.pdf")

    assert extract_questions_from_pdf(path)[0]["question_text"] == "3/12 ="


def test_stacked_numbers_without_bar_are_flagged(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 10)
    sp.add_question_number(page, 18, 88)
    x = sp.add_fraction(page, sp.QUESTION_X, 82, "1", "3", with_bar=False)
    sp.add_text(page, x, 88, " + 2 = ")
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "no_bar.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == "1/3 + 2 ="
    assert question["confidence"] == "low"
    assert any("fraction bar" in warning for warning in question["warnings"])


def test_superscript_is_read_as_a_power(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 15)
    sp.add_question_number(page, 31, 88)
    x = sp.add_text(page, sp.QUESTION_X, 88, "(5")
    x = sp.add_text(page, x, 78, "2", size=10)
    sp.add_text(page, x, 88, " + 3) - 12 ÷ 4 = ")
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "power.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == "(5² + 3) - 12 ÷ 4 ="
    assert question["question_type"] == "order_of_operations"
    assert question["confidence"] == "medium"


def test_long_multiplication_vertical_layout(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 8)
    sp.add_question_number(page, 14, 88)
    sp.add_grid(page, 60, 260)
    sp.add_column_digits(page, 90, {160: "6", 180: "1", 200: "4"})
    sp.add_column_digits(page, 110, {100: "×", 180: "3", 200: "2"})
    page.draw_line((117, 115), (215, 115), color=sp.DARK, width=2)
    sp.add_show_your_method(page, 180)
    sp.add_answer_box(page, 270)
    sp.add_marks(page, 280, 2)
    path = sp.save(pdf, tmp_path / "long_mult.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == "614 × 32"
    assert question["question_type"] == "long_multiplication"
    assert question["marks"] == 2
    assert question["show_your_method"] is True
    assert question["confidence"] == "medium"


def test_long_division_bracket_drawn_with_lines(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 13)
    sp.add_question_number(page, 28, 88)
    sp.add_grid(page, 60, 260)
    sp.add_column_digits(page, 90, {120: "1", 140: "7", 160: "8", 180: "8", 200: "4"})
    # The bracket: a dark vertical line with a line over the dividend.
    page.draw_line((155, 74), (155, 94), color=sp.DARK, width=2)
    page.draw_line((155, 73), (215, 73), color=sp.DARK, width=2)
    sp.add_show_your_method(page, 180)
    sp.add_marks(page, 280, 2)
    path = sp.save(pdf, tmp_path / "long_div.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == "884 ÷ 17"
    assert question["question_type"] == "long_division"
    assert question["marks"] == 2
    assert question["show_your_method"] is True


def test_column_digits_without_bracket_are_not_called_division(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 13)
    sp.add_question_number(page, 28, 88)
    sp.add_grid(page, 60, 260)  # light grid lines between digits only
    sp.add_column_digits(page, 90, {120: "1", 140: "7", 160: "8"})
    sp.add_marks(page, 280, 2)
    path = sp.save(pdf, tmp_path / "no_bracket.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == "178"
    assert question["question_type"] != "long_division"


# --- Symbols that cannot be read ---------------------------------------------


def test_symbol_from_special_font_is_marked_for_review(tmp_path):
    """Like '6 { 832 =' in the real paper, where '{' is drawn as '×'."""
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 6)
    sp.add_question_number(page, 7, 88)
    x = sp.add_text(page, sp.QUESTION_X, 85, "6 ")
    x = sp.add_text(page, x, 85, "{", font="symb")
    sp.add_text(page, x, 85, " 832 =")
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "symbol.pdf")

    question = extract_questions_from_pdf(path)[0]

    # The extractor must not guess that "{" means "×".
    assert question["question_text"] == "6 [?] 832 ="
    assert question["confidence"] == "low"
    assert any("Symbol" in warning for warning in question["warnings"])


# --- Review status and document checks ---------------------------------------


def test_every_question_starts_pending_review(full_paper):
    for question in extract_questions_from_pdf(full_paper):
        assert question["verification_status"] == "pending_review"


def test_missing_question_numbers_are_reported(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_simple_question(page, 1, 60, "1 + 1 =")
    sp.add_simple_question(page, 3, 300, "3 + 3 =")
    path = sp.save(pdf, tmp_path / "gap.pdf")

    warnings = extract_paper(path)["warnings"]

    assert "Question numbers missing from the sequence: [2]." in warnings


def test_duplicate_question_numbers_are_reported(tmp_path):
    pdf = pymupdf.open()
    sp.add_simple_question(sp.new_page(pdf, 4), 1, 60, "1 + 1 =")
    sp.add_simple_question(sp.new_page(pdf, 5), 1, 60, "2 + 2 =")
    path = sp.save(pdf, tmp_path / "duplicate.pdf")

    warnings = extract_paper(path)["warnings"]

    assert "Duplicate question numbers found: [1]." in warnings


def test_question_number_without_text_is_flagged(tmp_path):
    pdf = pymupdf.open()
    page = sp.new_page(pdf, 4)
    sp.add_question_number(page, 1, 80)
    sp.add_marks(page, 260, 1)
    path = sp.save(pdf, tmp_path / "no_text.pdf")

    question = extract_questions_from_pdf(path)[0]

    assert question["question_text"] == ""
    assert question["confidence"] == "low"
    assert "No question text was found." in question["warnings"]


# --- Invalid PDFs ---------------------------------------------------------------


def test_missing_file_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract_paper(str(tmp_path / "missing.pdf"))


def test_non_pdf_file_raises_extraction_error(tmp_path):
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"This is not a PDF")

    with pytest.raises(PdfExtractionError):
        extract_paper(str(path))


def test_corrupt_pdf_raises_extraction_error(tmp_path):
    path = tmp_path / "corrupt.pdf"
    path.write_bytes(b"%PDF-1.7\nthis is not really a pdf")

    with pytest.raises(PdfExtractionError):
        extract_paper(str(path))


def test_password_protected_pdf_raises_extraction_error(tmp_path):
    path = tmp_path / "locked.pdf"
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Secret")
    pdf.save(
        path,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="secret",
    )
    pdf.close()

    with pytest.raises(PdfExtractionError, match="password"):
        extract_paper(str(path))
