"""
Integration tests for the complete Milestone 1 workflow:

upload PDF -> extract questions -> saved in PostgreSQL -> admin review and
corrections -> mark scheme import -> mark scheme verification -> publishing
blocked while anything is pending -> paper published.

These go through the real API and the PostgreSQL database. Database state
is checked with a separate session so we know the data was really saved.
"""

from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.api.routes import papers
from backend.app.database.database import SessionLocal, get_db
from backend.app.database.models import MarkScheme, Paper, Question
from backend.app.main import app
from backend.tests import synthetic_pdfs as sp

client = TestClient(app)

TEST_TITLE = "Milestone 1 Workflow Test Paper"
REFERENCE_PDF = Path("data/uploads/2025_KS2_mathematics_Paper1_arithmetic.pdf")


@pytest.fixture(autouse=True)
def use_temporary_upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(papers, "UPLOAD_DIR", tmp_path)


@pytest.fixture
def api_session():
    """Session used by the API; removes the test papers afterwards."""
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


def read_from_database(paper_id: str):
    """Load a paper and its questions with a fresh session."""
    with SessionLocal() as db:
        paper = db.get(Paper, paper_id)
        questions = db.scalars(
            select(Question).where(Question.paper_id == paper.id).order_by(Question.order_index)
        ).all()
        mark_schemes = db.scalars(
            select(MarkScheme).join(Question).where(Question.paper_id == paper.id)
        ).all()
        return (
            paper.verification_status,
            [(q.question_number, q.question_text, q.marks, q.verification_status) for q in questions],
            [m.verification_status for m in mark_schemes],
        )


def upload(content: bytes, filename: str = "paper.pdf") -> dict:
    response = client.post(
        "/papers/upload",
        data={"title": TEST_TITLE, "subject": "Maths", "year": "2025", "paper_number": "1"},
        files={"file": (filename, content, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def make_workflow_pdf() -> bytes:
    """
    Questions 1, 2, 3 and 5. Question 2 has an unreadable symbol, question 3
    has no marks label, question 4 is missing (the admin adds it) and
    question 5 is not a real question (the admin rejects it).
    """
    pdf = pymupdf.open()
    sp.add_cover_page(pdf)
    sp.add_instructions_page(pdf, 2)

    page = sp.new_page(pdf, 3)
    sp.add_simple_question(page, 1, 60, "456 - 385 =")
    sp.add_question_number(page, 2, 320)
    x = sp.add_text(page, sp.QUESTION_X, 317, "6 ")
    x = sp.add_text(page, x, 317, "{", font="symb")
    sp.add_text(page, x, 317, " 832 =")
    sp.add_marks(page, 500, 1)
    sp.add_question_number(page, 3, 560)
    sp.add_text(page, sp.QUESTION_X, 557, "84 ÷ 12 =")

    page = sp.new_page(pdf, 4)
    sp.add_simple_question(page, 5, 60, "Turn over")

    sp.add_licence_page(pdf, 5)
    content = pdf.tobytes()
    pdf.close()
    return content


def question_ids(paper_id: str) -> dict[str, str]:
    questions = client.get(f"/papers/{paper_id}/questions").json()
    return {q["question_number"]: q["id"] for q in questions}


def assert_publish_blocked(paper_id: str, expected_blocker: str) -> None:
    response = client.post(f"/papers/{paper_id}/publish")
    assert response.status_code == 409
    assert expected_blocker in response.json()["detail"]["blockers"]

    status = client.get(f"/papers/{paper_id}/review-status").json()
    assert status["can_publish"] is False
    assert status["verification_status"] == "pending_review"


def test_complete_upload_to_publish_workflow(api_session):
    # 1-3. Upload, extract and save.
    uploaded = upload(make_workflow_pdf())
    paper_id = uploaded["paper_id"]

    assert uploaded["questions_extracted"] == 4
    assert "Question numbers missing from the sequence: [4]." in uploaded["extraction_warnings"]

    paper_status, saved_questions, saved_mark_schemes = read_from_database(paper_id)
    assert paper_status == "pending_review"
    assert saved_questions == [
        ("1", "456 - 385 =", 1, "pending_review"),
        ("2", "6 [?] 832 =", 1, "pending_review"),
        ("3", "84 ÷ 12 =", None, "pending_review"),
        ("5", "Turn over", 1, "pending_review"),
    ]
    assert saved_mark_schemes == []

    # Nothing can be published straight after upload.
    assert_publish_blocked(paper_id, "Question 1 is not verified.")
    assert client.get(
        f"/papers/{paper_id}/questions", params={"status": "published"}
    ).json() == []

    # 4. Administrator reviews and edits the questions.
    ids = question_ids(paper_id)

    assert client.post(f"/questions/{ids['2']}/verify").status_code == 409  # still [?]
    assert client.post(f"/questions/{ids['3']}/verify").status_code == 409  # no marks

    assert client.patch(f"/questions/{ids['2']}", json={"question_text": "6 × 832 ="}).status_code == 200
    assert client.patch(f"/questions/{ids['3']}", json={"marks": 1}).status_code == 200
    assert client.post(f"/questions/{ids['5']}/reject").status_code == 200

    response = client.post(
        f"/papers/{paper_id}/questions",
        json={"question_number": "4", "question_text": "12 × 3 × 10 =", "marks": 1, "page_number": 3},
    )
    assert response.status_code == 201
    ids = question_ids(paper_id)

    for number in ("1", "2", "3", "4"):
        response = client.post(f"/questions/{ids[number]}/verify")
        assert response.status_code == 200, response.text

    # Questions verified, but there is no mark scheme yet.
    assert_publish_blocked(paper_id, "Question 1 has no mark scheme.")

    # 5. Import the mark scheme. An error in one entry imports nothing.
    response = client.put(
        f"/papers/{paper_id}/mark-schemes",
        json={"mark_schemes": [
            {"question_number": "1", "accepted_answers": ["71"]},
            {"question_number": "99", "accepted_answers": ["1"]},
        ]},
    )
    assert response.status_code == 409
    assert read_from_database(paper_id)[2] == []

    response = client.put(
        f"/papers/{paper_id}/mark-schemes",
        json={"mark_schemes": [
            {"question_number": "1", "accepted_answers": ["71"]},
            {"question_number": "2", "accepted_answers": ["4992", "4,992"]},
            {"question_number": "3", "accepted_answers": ["7"]},
        ]},
    )
    assert response.status_code == 200
    assert response.json()["mark_schemes_imported"] == 3

    # Question 4 is entered manually instead of imported.
    response = client.put(
        f"/questions/{ids['4']}/mark-scheme",
        json={"accepted_answers": ["360"], "marking_guidance": ["Do not accept 36"]},
    )
    assert response.status_code == 200

    # 7. Mark schemes are saved but not verified: still blocked.
    assert_publish_blocked(paper_id, "Question 1 mark scheme is not verified.")

    # 6. Verify accepted answers and marking guidance, one by one.
    for number in ("1", "2", "3"):
        assert client.post(f"/questions/{ids[number]}/mark-scheme/verify").status_code == 200

    status = client.get(f"/papers/{paper_id}/review-status").json()
    assert status["blockers"] == ["Question 4 mark scheme is not verified."]
    assert_publish_blocked(paper_id, "Question 4 mark scheme is not verified.")

    assert client.post(f"/questions/{ids['4']}/mark-scheme/verify").status_code == 200

    # 8. Everything is verified: the paper can be published.
    status = client.get(f"/papers/{paper_id}/review-status").json()
    assert status["can_publish"] is True
    assert status["blockers"] == []
    assert status["mark_schemes_verified"] == 4

    response = client.post(f"/papers/{paper_id}/publish")
    assert response.status_code == 200
    assert response.json() == {
        "paper_id": paper_id,
        "verification_status": "published",
        "questions_published": 4,
    }

    paper_status, saved_questions, saved_mark_schemes = read_from_database(paper_id)
    assert paper_status == "published"
    assert saved_questions == [
        ("1", "456 - 385 =", 1, "published"),
        ("2", "6 × 832 =", 1, "published"),
        ("3", "84 ÷ 12 =", 1, "published"),
        ("5", "Turn over", 1, "rejected"),
        ("4", "12 × 3 × 10 =", 1, "published"),
    ]
    assert saved_mark_schemes == ["verified"] * 4

    # Students see only the published questions; the rejected one is hidden.
    published = client.get(f"/papers/{paper_id}/questions", params={"status": "published"}).json()
    assert [q["question_number"] for q in published] == ["1", "2", "3", "4"]

    # Changing an answer key after publishing takes the paper out of practice.
    client.put(f"/questions/{ids['3']}/mark-scheme", json={"accepted_answers": ["7.0"]})
    assert read_from_database(paper_id)[0] == "pending_review"
    assert client.get(
        f"/papers/{paper_id}/questions", params={"status": "published"}
    ).json() == []
    assert_publish_blocked(paper_id, "Question 3 mark scheme is not verified.")


def test_publish_unknown_paper_returns_404(api_session):
    response = client.post("/papers/00000000-0000-0000-0000-000000000000/publish")

    assert response.status_code == 404


def test_adding_duplicate_question_number_is_refused(api_session):
    paper_id = upload(make_workflow_pdf())["paper_id"]

    response = client.post(
        f"/papers/{paper_id}/questions",
        json={"question_number": "1", "question_text": "1 + 1 =", "marks": 1},
    )

    assert response.status_code == 409


@pytest.mark.skipif(not REFERENCE_PDF.exists(), reason="Reference PDF not available")
def test_reference_paper_upload_to_publish(api_session):
    """
    The real 2025 arithmetic paper through the whole workflow.

    The administrator corrects the four "[?]" symbols by reading them from
    the original PDF. The answers below are TEST PLACEHOLDERS, not the
    official mark scheme: they only exercise the workflow.
    """
    uploaded = upload(REFERENCE_PDF.read_bytes(), REFERENCE_PDF.name)
    paper_id = uploaded["paper_id"]

    assert uploaded["questions_extracted"] == 36
    assert uploaded["licence"] == "Open Government Licence v3.0"
    assert len(read_from_database(paper_id)[1]) == 36

    ids = question_ids(paper_id)

    # Symbols as printed in the original PDF.
    corrections = {
        "7": "6 × 832 =",
        "11": "2/5 × 5/6 =",
        "21": "4,104 ÷ 9 =",
        "33": "3 1/3 × 12 =",
    }
    for number, text in corrections.items():
        assert client.patch(f"/questions/{ids[number]}", json={"question_text": text}).status_code == 200

    for number in ids:
        assert client.post(f"/questions/{ids[number]}/verify").status_code == 200

    assert_publish_blocked(paper_id, "Question 1 has no mark scheme.")

    response = client.put(
        f"/papers/{paper_id}/mark-schemes",
        json={"mark_schemes": [
            {"question_number": number, "accepted_answers": [f"test-placeholder-{number}"]}
            for number in ids
        ]},
    )
    assert response.json()["mark_schemes_imported"] == 36

    assert_publish_blocked(paper_id, "Question 36 mark scheme is not verified.")

    for number in ids:
        assert client.post(f"/questions/{ids[number]}/mark-scheme/verify").status_code == 200

    response = client.post(f"/papers/{paper_id}/publish")
    assert response.status_code == 200
    assert response.json()["questions_published"] == 36

    paper_status, saved_questions, saved_mark_schemes = read_from_database(paper_id)
    assert paper_status == "published"
    assert {status for *_, status in saved_questions} == {"published"}
    assert sum(marks for _, _, marks, _ in saved_questions) == 40
    assert saved_mark_schemes == ["verified"] * 36
