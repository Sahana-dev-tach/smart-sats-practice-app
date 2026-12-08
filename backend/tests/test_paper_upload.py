
import pymupdf
import pytest
from fastapi.testclient import TestClient
import uuid

from backend.app.main import app
from backend.app.api.routes import papers
from backend.app.database.database import SessionLocal, get_db
from backend.app.database.models.paper import Paper

client = TestClient(app)


@pytest.fixture(autouse=True)
def use_temporary_upload_dir(tmp_path, monkeypatch):
    """Use a separate temporary upload directory for each test."""
    monkeypatch.setattr(papers, "UPLOAD_DIR", tmp_path)


@pytest.fixture
def db_session():
    """Provide a database session and clean up the test record."""
    db = SessionLocal()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    yield db

    # Remove records created by the upload tests
    db.query(Paper).filter(
        Paper.title == "Upload Test Paper"
    ).delete(synchronize_session=False)

    db.commit()
    db.close()

    app.dependency_overrides.pop(get_db, None)


def create_test_pdf():
    """Create a small PDF for upload testing."""
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 72), "Maths Paper - Question 1")
        return pdf.tobytes()


def test_upload_valid_pdf(db_session):
    pdf_content = create_test_pdf()

    response = client.post(
        "/papers/upload",
        data={
            "title": "Upload Test Paper",
            "subject": "Maths",
            "year": "2025",
            "paper_number": "1",
        },
        files={
            "file": (
                "maths_paper.pdf",
                pdf_content,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "PDF uploaded successfully."
    assert data["title"] == "Upload Test Paper"
    assert data["subject"] == "Maths"
    assert data["year"] == 2025
    assert data["paper_number"] == 1
    assert data["verification_status"] == "pending_review"
    assert data["filename"] == "maths_paper.pdf"
    assert data["total_pages"] == 1
    assert data["pages"][0]["page_number"] == 1
    assert "Maths Paper" in data["pages"][0]["text"]

    # Verify the Paper record exists in PostgreSQL
    saved_paper = db_session.get(Paper, data["paper_id"])

    assert saved_paper is not None
    assert saved_paper.title == "Upload Test Paper"
    assert saved_paper.subject == "Maths"


def test_upload_non_pdf_file():
    response = client.post(
        "/papers/upload",
        data={
            "title": "Upload Test Paper",
            "subject": "Maths",
            "year": "2025",
            "paper_number": "1",
        },
        files={
            "file": (
                "notes.txt",
                b"This is a text file",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400


def test_upload_invalid_pdf_content():
    response = client.post(
        "/papers/upload",
        data={
            "title": "Upload Test Paper",
            "subject": "Maths",
            "year": "2025",
            "paper_number": "1",
        },
        files={
            "file": (
                "fake.pdf",
                b"This is not a PDF",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400


def test_upload_empty_pdf():
    response = client.post(
        "/papers/upload",
        data={
            "title": "Upload Test Paper",
            "subject": "Maths",
            "year": "2025",
            "paper_number": "1",
        },
        files={
            "file": (
                "empty.pdf",
                b"",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400


def test_upload_pdf_exceeding_size_limit():
    large_content = b"%PDF-" + (b"A" * (10 * 1024 * 1024))

    response = client.post(
        "/papers/upload",
        data={
            "title": "Upload Test Paper",
            "subject": "Maths",
            "year": "2025",
            "paper_number": "1",
        },
        files={
            "file": (
                "large.pdf",
                large_content,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 413
    assert response.json()["detail"] == (
        "PDF file size must not exceed 10 MB."
    )
