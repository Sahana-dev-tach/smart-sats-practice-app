"""
Tests for the endpoints added for the frontend (Milestone 4):
GET/POST /students and GET /papers/published.
"""

import pytest

from backend.app.guardrails import access_control
from backend.app.guardrails.access_control import create_access_token
from backend.tests.practice_helpers import TEST_STUDENT_NAME, client, db, make_paper, make_student  # noqa: F401
from mcp_server.tools.paper_tools import list_published_papers as mcp_list_published_papers


# --- Students --------------------------------------------------------------------------------


def test_create_a_student_profile(db):
    response = client.post("/students", json={"name": f"  {TEST_STUDENT_NAME}  ", "year_group": 5})

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "name", "year_group"}
    assert body["name"] == TEST_STUDENT_NAME  # extra spaces removed
    assert body["year_group"] == 5


@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        "'-",
        "sam@example.com",
        "Sam 07700900123",
        "<script>alert(1)</script>",
        "x" * 51,
    ],
)
def test_names_must_be_a_simple_first_name(db, name):
    response = client.post("/students", json={"name": name, "year_group": 5})

    assert response.status_code == 422


@pytest.mark.parametrize("year_group", [3, 7, 0, None])
def test_year_group_must_be_4_5_or_6(db, year_group):
    response = client.post("/students", json={"name": TEST_STUDENT_NAME, "year_group": year_group})

    assert response.status_code == 422


@pytest.mark.parametrize("name", ["Zoë", "Mary-Jane", "O'Brien", "Ana Sofia"])
def test_names_with_accents_hyphens_and_apostrophes_are_fine(name):
    from backend.app.schemas.student import StudentCreate

    assert StudentCreate(name=name, year_group=4).name == name


def test_list_students(db):
    student = make_student(db)

    response = client.get("/students")

    assert response.status_code == 200
    ours = [s for s in response.json() if s["id"] == str(student.id)]
    assert ours == [{"id": str(student.id), "name": TEST_STUDENT_NAME, "year_group": 6}]


# --- Published papers -----------------------------------------------------------------------


def test_list_published_papers(db):
    published = make_paper(db, accepted_answers={"1": ["71"], "2": ["896"], "3": ["19648"]})
    unpublished = make_paper(db, published=False, question_status="verified")

    response = client.get("/papers/published")

    assert response.status_code == 200
    by_id = {paper["paper_id"]: paper for paper in response.json()}
    assert str(unpublished.id) not in by_id
    ours = by_id[str(published.id)]
    assert ours["question_count"] == 3  # the rejected question is not counted
    assert ours["total_marks"] == 4
    assert set(ours) == {
        "paper_id", "title", "subject", "year", "paper_number", "question_count", "total_marks",
    }
    assert "19648" not in response.text


def test_subject_is_matched_without_regard_to_capitals(db):
    """A paper uploaded with the subject "maths" is still listed for Maths."""
    paper = make_paper(db)
    paper.subject = " maths "
    db.commit()

    listed = [p["paper_id"] for p in client.get("/papers/published").json()]

    assert str(paper.id) in listed


def test_api_and_mcp_tool_list_the_same_papers(db, monkeypatch):
    monkeypatch.setenv(access_control.SECRET_ENV_VARIABLE, "test-secret-for-paper-listing-0123456789")
    make_paper(db)
    token = create_access_token(make_student(db).id)

    assert client.get("/papers/published").json() == mcp_list_published_papers(token)
