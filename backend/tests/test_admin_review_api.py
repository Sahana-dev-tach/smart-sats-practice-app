"""
API tests for the admin review workflow: admin access, the paper list and
detail, bulk verification and the publishing safeguards. These use the
PostgreSQL database, like test_question_api.py.
"""

import uuid

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.api import dependencies
from backend.app.api.dependencies import require_admin
from backend.app.api.routes import papers
from backend.app.database.database import SessionLocal, get_db
from backend.app.database.models import Question
from backend.app.database.models.paper import Paper
from backend.app.main import app
from backend.tests import synthetic_pdfs as sp

client = TestClient(app)

TEST_TITLE = "Admin Review API Test Paper"
ADMIN_TOKEN = "a" * 40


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
    """Four pages: instructions, Q1 and Q2 (with an unreadable symbol), Q3, licence."""
    pdf = pymupdf.open()
    sp.add_instructions_page(pdf, 1)
    page = sp.new_page(pdf, 2)
    sp.add_simple_question(page, 1, 60, "456 - 385 =")
    sp.add_question_number(page, 2, 320)
    x = sp.add_text(page, sp.QUESTION_X, 317, "6 ")
    x = sp.add_text(page, x, 317, "{", font="symb")
    sp.add_text(page, x, 317, " 832 =")
    sp.add_marks(page, 500, 1)
    page = sp.new_page(pdf, 3)
    sp.add_simple_question(page, 3, 60, "904 - 8 =")
    sp.add_licence_page(pdf, 4)
    content = pdf.tobytes()
    pdf.close()
    return content


@pytest.fixture
def paper(db_session) -> dict:
    """An uploaded paper: {"id": paper id, "q": {question number: question id}}."""
    response = client.post(
        "/papers/upload",
        data={"title": TEST_TITLE, "subject": "Maths", "year": "2025", "paper_number": "1"},
        files={"file": ("paper.pdf", make_paper_pdf(), "application/pdf")},
    )
    assert response.status_code == 200
    body = response.json()
    assert [q["question_number"] for q in body["questions"]] == ["1", "2", "3"]
    return {
        "id": body["paper_id"],
        "q": {q["question_number"]: q["id"] for q in body["questions"]},
    }


def statuses(paper_id: str) -> dict[str, str]:
    questions = client.get(f"/papers/{paper_id}/questions").json()
    return {q["question_number"]: q["verification_status"] for q in questions}


def verify_questions(paper_id: str, *question_ids: str):
    return client.post(
        f"/papers/{paper_id}/questions/verify", json={"question_ids": list(question_ids)}
    )


def verify_mark_schemes(paper_id: str, *question_ids: str):
    return client.post(
        f"/papers/{paper_id}/mark-schemes/verify", json={"question_ids": list(question_ids)}
    )


def import_answers(paper_id: str, answers: dict[str, str]):
    response = client.put(
        f"/papers/{paper_id}/mark-schemes",
        json={"mark_schemes": [
            {"question_number": number, "accepted_answers": [answer]}
            for number, answer in answers.items()
        ]},
    )
    assert response.status_code == 200


# --- Admin access ----------------------------------------------------------

@pytest.fixture
def real_admin_check():
    """Switch the admin check back on (conftest.py switches it off)."""
    app.dependency_overrides.pop(require_admin, None)


ADMIN_REQUESTS = [
    ("get", "/papers", None),
    ("get", f"/papers/{uuid.uuid4()}", None),
    ("get", f"/papers/{uuid.uuid4()}/file", None),
    ("get", f"/papers/{uuid.uuid4()}/questions", None),
    ("get", f"/papers/{uuid.uuid4()}/review-status", None),
    ("get", f"/papers/{uuid.uuid4()}/pages/1/image", None),
    ("post", f"/papers/{uuid.uuid4()}/publish", None),
    ("post", f"/papers/{uuid.uuid4()}/questions/verify", {"question_ids": [str(uuid.uuid4())]}),
    ("post", f"/papers/{uuid.uuid4()}/mark-schemes/verify", {"question_ids": [str(uuid.uuid4())]}),
    ("put", f"/papers/{uuid.uuid4()}/mark-schemes", {"mark_schemes": []}),
    ("get", f"/questions/{uuid.uuid4()}", None),
    ("patch", f"/questions/{uuid.uuid4()}", {"marks": 1}),
    ("post", f"/questions/{uuid.uuid4()}/verify", None),
    ("post", f"/questions/{uuid.uuid4()}/restore", None),
    ("post", "/topics", {"name": "Fractions", "subject": "Maths"}),
]


@pytest.mark.parametrize("method,path,body", ADMIN_REQUESTS)
def test_admin_endpoints_need_the_admin_token(real_admin_check, monkeypatch, method, path, body):
    monkeypatch.setenv(dependencies.ADMIN_TOKEN_ENV_VARIABLE, ADMIN_TOKEN)

    no_token = client.request(method, path, json=body)
    wrong_token = client.request(method, path, json=body, headers={"X-Admin-Token": "b" * 40})

    assert no_token.status_code == 401
    assert wrong_token.status_code == 401


def test_admin_endpoints_are_closed_without_a_server_token(real_admin_check, monkeypatch):
    monkeypatch.delenv(dependencies.ADMIN_TOKEN_ENV_VARIABLE, raising=False)

    response = client.get("/papers", headers={"X-Admin-Token": ""})

    assert response.status_code == 503


def test_a_too_short_server_token_is_not_accepted(real_admin_check, monkeypatch):
    monkeypatch.setenv(dependencies.ADMIN_TOKEN_ENV_VARIABLE, "short")

    response = client.get("/papers", headers={"X-Admin-Token": "short"})

    assert response.status_code == 503


def test_the_right_token_opens_admin_endpoints(real_admin_check, monkeypatch, db_session):
    monkeypatch.setenv(dependencies.ADMIN_TOKEN_ENV_VARIABLE, ADMIN_TOKEN)

    response = client.get("/papers", headers={"X-Admin-Token": ADMIN_TOKEN})

    assert response.status_code == 200


def test_students_still_see_published_papers_without_a_token(real_admin_check, db_session):
    assert client.get("/papers/published").status_code == 200


# --- Paper list and detail -------------------------------------------------

def test_list_all_papers_includes_papers_under_review(paper):
    listed = next(p for p in client.get("/papers").json() if p["paper_id"] == paper["id"])

    assert listed["title"] == TEST_TITLE
    assert listed["year"] == 2025
    assert listed["paper_number"] == 1
    assert listed["verification_status"] == "pending_review"
    assert listed["created_at"]
    assert listed["question_count"] == 3
    assert listed["questions_by_status"]["pending_review"] == 3
    assert listed["mark_schemes_verified"] == 0
    assert listed["can_publish"] is False
    assert listed["blocker_count"] == 6


def test_paper_detail(paper):
    response = client.get(f"/papers/{paper['id']}")

    assert response.status_code == 200
    detail = response.json()
    assert detail["page_count"] == 4
    assert "Question 1 is not verified." in detail["blockers"]
    assert detail["licence"]


def test_paper_detail_for_unknown_paper(db_session):
    assert client.get(f"/papers/{uuid.uuid4()}").status_code == 404


def test_original_pdf_is_served_inline(paper):
    response = client.get(f"/papers/{paper['id']}/file")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert response.content.startswith(b"%PDF-")


# --- Bulk question verification --------------------------------------------

def test_bulk_verify_partial_success(paper):
    q = paper["q"]

    response = verify_questions(paper["id"], q["1"], q["2"])

    assert response.status_code == 200
    body = response.json()
    assert (body["verified"], body["already_verified"], body["skipped"]) == (1, 0, 1)
    results = {item["question_number"]: item for item in body["results"]}
    assert results["1"]["result"] == "verified"
    assert results["2"]["result"] == "skipped"
    assert "[?]" in results["2"]["reason"]
    # Question 3 was not selected, so it was not touched.
    assert statuses(paper["id"]) == {"1": "verified", "2": "pending_review", "3": "pending_review"}


def test_bulk_verify_skips_questions_of_other_papers(paper):
    response = verify_questions(paper["id"], str(uuid.uuid4()))

    assert response.json()["results"][0]["reason"] == "This question is not in this paper."


def test_bulk_verify_skips_rejected_questions_until_restored(paper):
    q = paper["q"]
    client.post(f"/questions/{q['3']}/reject")

    skipped = verify_questions(paper["id"], q["3"]).json()
    restored = client.post(f"/questions/{q['3']}/restore")
    verified = verify_questions(paper["id"], q["3"]).json()

    assert skipped["skipped"] == 1
    assert "rejected" in skipped["results"][0]["reason"]
    assert restored.json()["verification_status"] == "pending_review"
    assert verified["verified"] == 1


def test_single_verify_refuses_a_rejected_question(paper):
    question_id = paper["q"]["3"]
    client.post(f"/questions/{question_id}/reject")

    assert client.post(f"/questions/{question_id}/verify").status_code == 409


def test_restore_needs_a_rejected_question(paper):
    assert client.post(f"/questions/{paper['q']['1']}/restore").status_code == 409


def test_bulk_verify_needs_a_selection(paper):
    assert verify_questions(paper["id"]).status_code == 422


def test_bulk_verify_is_saved_in_one_transaction(paper, db_session, monkeypatch):
    """If saving fails, none of the selected questions is verified."""
    q = paper["q"]

    def failing_commit():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(db_session, "commit", failing_commit)
    with pytest.raises(RuntimeError):
        verify_questions(paper["id"], q["1"], q["3"])
    monkeypatch.undo()

    with SessionLocal() as other_session:
        saved = [
            other_session.get(Question, uuid.UUID(q[number])).verification_status
            for number in ("1", "3")
        ]
    assert saved == ["pending_review", "pending_review"]


# --- Bulk mark scheme verification -----------------------------------------

def test_bulk_verify_mark_schemes_skips_missing_answer_keys(paper):
    q = paper["q"]
    import_answers(paper["id"], {"1": "71"})

    body = verify_mark_schemes(paper["id"], q["1"], q["3"]).json()

    results = {item["question_number"]: item for item in body["results"]}
    assert results["1"]["result"] == "verified"
    assert results["3"]["result"] == "skipped"
    assert "no answer key" in results["3"]["reason"]


def test_editing_a_verified_answer_key_needs_review_again(paper):
    question_id = paper["q"]["1"]
    import_answers(paper["id"], {"1": "71"})
    verify_mark_schemes(paper["id"], question_id)

    response = client.put(
        f"/questions/{question_id}/mark-scheme",
        json={"accepted_answers": ["71", "seventy-one"], "marking_guidance": []},
    )

    assert response.json()["mark_scheme"]["verification_status"] == "pending_review"


# --- Calculated answer suggestions ---------------------------------------------

def test_answer_suggestions_are_calculated_but_not_saved(paper):
    import_answers(paper["id"], {"3": "869"})  # typed wrongly: 904 − 8 is 896

    response = client.get(f"/papers/{paper['id']}/answer-suggestions")

    assert response.status_code == 200
    suggestions = {s["question_number"]: s for s in response.json()}
    assert suggestions["1"]["accepted_answers"] == ["71"]
    assert suggestions["2"]["accepted_answers"] == []
    assert "[?]" in suggestions["2"]["reason"]
    assert suggestions["3"]["accepted_answers"] == ["896"]
    assert suggestions["3"]["saved_key_accepts_calculated"] is False

    # Nothing was saved or verified by asking for suggestions.
    questions = {x["question_number"]: x for x in client.get(f"/papers/{paper['id']}/questions").json()}
    assert questions["1"]["mark_scheme"] is None
    assert questions["3"]["mark_scheme"]["accepted_answers"] == ["869"]
    assert questions["3"]["mark_scheme"]["verification_status"] == "pending_review"


def test_answer_suggestions_need_the_admin_token(real_admin_check, monkeypatch):
    monkeypatch.setenv(dependencies.ADMIN_TOKEN_ENV_VARIABLE, ADMIN_TOKEN)

    assert client.get(f"/papers/{uuid.uuid4()}/answer-suggestions").status_code == 401


def test_answer_suggestions_for_unknown_paper(db_session):
    assert client.get(f"/papers/{uuid.uuid4()}/answer-suggestions").status_code == 404


# --- Renumbering -------------------------------------------------------------

def test_renumber_question(paper):
    q = paper["q"]
    verify_questions(paper["id"], q["1"])

    duplicate = client.patch(f"/questions/{q['1']}", json={"question_number": "3"})
    renumbered = client.patch(f"/questions/{q['1']}", json={"question_number": "1a"})

    assert duplicate.status_code == 409
    assert renumbered.json()["question_number"] == "1a"
    assert renumbered.json()["verification_status"] == "pending_review"


# --- Publishing ----------------------------------------------------------------

def test_publishing_after_bulk_review(paper):
    paper_id, q = paper["id"], paper["q"]

    # Bulk verifying never publishes, and publishing is refused while
    # anything is still blocking it.
    verify_questions(paper_id, q["1"], q["3"])
    import_answers(paper_id, {"1": "71", "3": "896"})
    verify_mark_schemes(paper_id, q["1"], q["3"])
    refused = client.post(f"/papers/{paper_id}/publish")

    assert client.get(f"/papers/{paper_id}").json()["verification_status"] == "pending_review"
    assert refused.status_code == 409
    assert refused.json()["detail"]["blockers"] == [
        "Question 2 is not verified.",
        "Question 2 has no mark scheme.",
    ]

    # Fix question 2 from the PDF, then everything can be published.
    client.patch(f"/questions/{q['2']}", json={"question_text": "6 × 832 ="})
    verify_questions(paper_id, q["2"])
    import_answers(paper_id, {"2": "4992"})
    verify_mark_schemes(paper_id, q["2"])
    published = client.post(f"/papers/{paper_id}/publish")

    assert published.status_code == 200
    assert published.json()["questions_published"] == 3
    assert statuses(paper_id) == {"1": "published", "2": "published", "3": "published"}
