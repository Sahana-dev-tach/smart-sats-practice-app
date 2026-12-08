"""
API tests for uploading a paper with questions and reviewing them.
These use the PostgreSQL database, like test_paper_upload.py.
"""

import uuid

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import papers
from backend.app.database.database import SessionLocal, get_db
from backend.app.database.models.paper import Paper
from backend.app.main import app
from backend.tests import synthetic_pdfs as sp

client = TestClient(app)

TEST_TITLE = "Question API Test Paper"


@pytest.fixture(autouse=True)
def use_temporary_upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(papers, "UPLOAD_DIR", tmp_path)


@pytest.fixture
def db_session():
    """Database session; removes the test papers (and their questions)."""
    db = SessionLocal()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    yield db

    db.rollback()
    db.query(Paper).filter(Paper.title == TEST_TITLE).delete(synchronize_session=False)
    db.commit()
    db.close()
    app.dependency_overrides.pop(get_db, None)


def make_paper_pdf() -> bytes:
    pdf = pymupdf.open()
    sp.add_instructions_page(pdf, 1)
    page = sp.new_page(pdf, 2)
    sp.add_simple_question(page, 1, 60, "456 - 385 =")
    # A question whose symbol cannot be read, like Q7 in the 2025 paper.
    sp.add_question_number(page, 2, 320)
    x = sp.add_text(page, sp.QUESTION_X, 317, "6 ")
    x = sp.add_text(page, x, 317, "{", font="symb")
    sp.add_text(page, x, 317, " 832 =")
    sp.add_marks(page, 500, 1)
    sp.add_licence_page(pdf, 3)
    content = pdf.tobytes()
    pdf.close()
    return content


def upload(content: bytes, filename: str = "paper.pdf"):
    return client.post(
        "/papers/upload",
        data={"title": TEST_TITLE, "subject": "Maths", "year": "2025", "paper_number": "1"},
        files={"file": (filename, content, "application/pdf")},
    )


@pytest.fixture
def uploaded(db_session) -> dict:
    response = upload(make_paper_pdf())
    assert response.status_code == 200
    return response.json()


def test_upload_saves_candidate_questions(uploaded):
    assert uploaded["questions_extracted"] == 2
    assert uploaded["questions_needing_attention"] == 1
    assert uploaded["licence"] == "Open Government Licence v3.0"
    assert "Open Government Licence" in uploaded["attribution"]
    assert uploaded["page_types"][0]["page_type"] == "non_question"

    first, second = uploaded["questions"]
    assert first["question_number"] == "1"
    assert first["question_text"] == "456 - 385 ="
    assert first["marks"] == 1
    assert first["verification_status"] == "pending_review"
    assert second["question_text"] == "6 [?] 832 ="
    assert second["extraction_confidence"] == "low"


def test_list_paper_questions(uploaded):
    response = client.get(f"/papers/{uploaded['paper_id']}/questions")

    assert response.status_code == 200
    questions = response.json()
    assert [q["question_number"] for q in questions] == ["1", "2"]
    assert questions[0]["bbox"] is not None
    assert questions[1]["extracted_text"] == "6 [?] 832 ="
    assert questions[1]["extraction_warnings"]


def test_no_questions_are_published_after_upload(uploaded):
    response = client.get(
        f"/papers/{uploaded['paper_id']}/questions", params={"status": "published"}
    )

    assert response.status_code == 200
    assert response.json() == []


def test_invalid_status_filter(uploaded):
    response = client.get(
        f"/papers/{uploaded['paper_id']}/questions", params={"status": "approved"}
    )

    assert response.status_code == 400


def test_page_and_question_images(uploaded):
    page_response = client.get(f"/papers/{uploaded['paper_id']}/pages/2/image")
    question_id = uploaded["questions"][0]["id"]
    question_response = client.get(f"/questions/{question_id}/image")

    assert page_response.status_code == 200
    assert page_response.headers["content-type"] == "image/png"
    assert page_response.content.startswith(b"\x89PNG")
    assert question_response.status_code == 200
    assert question_response.content.startswith(b"\x89PNG")


def test_page_image_out_of_range(uploaded):
    response = client.get(f"/papers/{uploaded['paper_id']}/pages/99/image")

    assert response.status_code == 404


def test_full_review_workflow(uploaded):
    question_id = uploaded["questions"][1]["id"]

    # 1. Cannot verify while the symbol is unknown.
    response = client.post(f"/questions/{question_id}/verify")
    assert response.status_code == 409

    # 2. Administrator corrects the text after looking at the PDF page.
    response = client.patch(
        f"/questions/{question_id}",
        json={"question_text": "6 × 832 =", "question_type": "multiplication"},
    )
    assert response.status_code == 200
    assert response.json()["question_text"] == "6 × 832 ="
    assert response.json()["extracted_text"] == "6 [?] 832 ="

    # 3. Verify the question.
    response = client.post(f"/questions/{question_id}/verify")
    assert response.status_code == 200
    assert response.json()["verification_status"] == "verified"

    # 4. Cannot publish before the answer key is entered and verified.
    response = client.post(f"/questions/{question_id}/publish")
    assert response.status_code == 409

    response = client.put(
        f"/questions/{question_id}/mark-scheme",
        json={"accepted_answers": ["4992"], "marking_guidance": []},
    )
    assert response.status_code == 200
    assert response.json()["mark_scheme"]["verification_status"] == "pending_review"

    response = client.post(f"/questions/{question_id}/publish")
    assert response.status_code == 409

    response = client.post(f"/questions/{question_id}/mark-scheme/verify")
    assert response.status_code == 200

    # 5. Publish.
    response = client.post(f"/questions/{question_id}/publish")
    assert response.status_code == 200
    assert response.json()["verification_status"] == "published"

    published = client.get(
        f"/papers/{uploaded['paper_id']}/questions", params={"status": "published"}
    ).json()
    assert [q["id"] for q in published] == [question_id]

    # 6. Editing a published question takes it out of practice.
    response = client.patch(f"/questions/{question_id}", json={"marks": 2})
    assert response.json()["verification_status"] == "pending_review"


def test_reject_question(uploaded):
    question_id = uploaded["questions"][0]["id"]

    response = client.post(f"/questions/{question_id}/reject")

    assert response.status_code == 200
    assert response.json()["verification_status"] == "rejected"


def test_invalid_marks_are_rejected(uploaded):
    question_id = uploaded["questions"][0]["id"]

    response = client.patch(f"/questions/{question_id}", json={"marks": 0})

    assert response.status_code == 422


def test_unknown_question_returns_404(db_session):
    response = client.get(f"/questions/{uuid.uuid4()}")

    assert response.status_code == 404


def test_corrupt_pdf_upload_returns_422(db_session, tmp_path):
    response = upload(b"%PDF-1.7\nthis is not really a pdf")

    assert response.status_code == 422
    # The unreadable file is not kept.
    assert list(tmp_path.glob("*.pdf")) == []


def test_upload_pdf_without_questions(db_session):
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Maths Paper - Question 1")
    content = pdf.tobytes()
    pdf.close()

    response = upload(content)

    assert response.status_code == 200
    assert response.json()["questions_extracted"] == 0
    assert "No questions were found in this PDF." in response.json()["extraction_warnings"]
