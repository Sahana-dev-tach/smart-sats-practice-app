
import pymupdf

from backend.app.services.question_extractor import (
    extract_questions_from_pdf,
)


def create_sample_pdf(file_path):
    """Create a small PDF with two question regions for testing."""
    pdf = pymupdf.open()
    page = pdf.new_page(width=595, height=842)

    blue = (0, 94 / 255, 170 / 255)

    # Question 1
    page.insert_text((47, 100), "1", fontsize=18, color=blue)
    page.insert_text((94, 95), "25 + 15 =", fontsize=15)

    # Question 2
    page.insert_text((47, 338), "2", fontsize=18, color=blue)
    page.insert_text((94, 333), "100 - 45 =", fontsize=15)

    pdf.save(file_path)
    pdf.close()


def test_extracts_question_numbers_and_text(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path)

    questions = extract_questions_from_pdf(str(pdf_path))

    assert len(questions) == 2
    assert questions[0]["question_number"] == 1
    assert questions[1]["question_number"] == 2

    assert "25 + 15" in questions[0]["question_text"]
    assert "100 - 45" in questions[1]["question_text"]


def test_question_has_page_number_and_review_status(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path)

    questions = extract_questions_from_pdf(str(pdf_path))

    assert questions[0]["page_number"] == 1
    # Same status name as the database uses for unreviewed questions.
    assert questions[0]["verification_status"] == "pending_review"


def test_question_keeps_word_coordinates(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path)

    questions = extract_questions_from_pdf(str(pdf_path))

    assert len(questions[0]["text_items"]) > 0
    assert "bbox" in questions[0]["text_items"][0]
