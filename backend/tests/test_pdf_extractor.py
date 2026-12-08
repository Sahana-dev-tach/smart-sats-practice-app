import pymupdf

from backend.app.services.pdf_extractor import extract_text_from_pdf


def test_extract_text_from_pdf(tmp_path):
    # Arrange: create a sample PDF with two pages
    pdf_path = tmp_path / "sample_paper.pdf"

    with pymupdf.open() as pdf:
        page1 = pdf.new_page()
        page1.insert_text((72, 72), "Mathematics Paper")

        page2 = pdf.new_page()
        page2.insert_text((72, 72), "Question 1: Calculate 10 + 20")

        pdf.save(pdf_path)

    # Act: extract text from the PDF
    result = extract_text_from_pdf(str(pdf_path))

    # Assert: check extracted pages
    assert len(result) == 2

    assert result[0]["page_number"] == 1
    assert "Mathematics Paper" in result[0]["text"]

    assert result[1]["page_number"] == 2
    assert "Question 1" in result[1]["text"]

    assert result[0]["status"] == "text_extracted"
    assert result[1]["status"] == "text_extracted"

    assert result[0]["image_count"] == 0
    assert result[0]["has_images"] is False


def test_extract_text_from_empty_page(tmp_path):
    # Arrange: create a PDF with an empty page
    pdf_path = tmp_path / "empty_page.pdf"

    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(pdf_path)

    # Act
    result = extract_text_from_pdf(str(pdf_path))

    # Assert
    assert len(result) == 1
    assert result[0]["page_number"] == 1
    assert result[0]["text"] == ""
    assert result[0]["status"] == "needs_ocr"
    assert result[0]["image_count"] == 0
    assert result[0]["has_images"] is False