"""
Tests for the practice session API (Milestone 2, step 1).

Papers, questions and students are created directly in PostgreSQL so these
tests do not depend on PDF upload. Everything is removed afterwards.
"""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.database.database import SessionLocal
from backend.app.database.models import PracticeSession
from backend.tests.practice_helpers import (  # noqa: F401  (db is a fixture)
    TEST_PAPER_TITLE,
    client,
    db,
    make_paper,
    make_student,
    start_session,
)

# --- Creating sessions ------------------------------------------------------


def test_create_untimed_session(db):
    student, paper = make_student(db), make_paper(db)

    response = start_session(student.id, paper.id)

    assert response.status_code == 201
    data = response.json()
    assert data["student_id"] == str(student.id)
    assert data["paper_id"] == str(paper.id)
    assert data["paper_title"] == TEST_PAPER_TITLE
    assert data["mode"] == "untimed"
    assert data["status"] == "in_progress"
    assert data["time_limit_minutes"] is None
    assert data["ends_at"] is None
    assert data["completed_at"] is None
    assert data["started_at"] is not None


def test_create_timed_session_has_end_time(db):
    student, paper = make_student(db), make_paper(db)

    response = start_session(student.id, paper.id, mode="timed", time_limit_minutes=30)

    assert response.status_code == 201
    data = response.json()
    assert data["mode"] == "timed"
    assert data["time_limit_minutes"] == 30

    # ends_at is exactly 30 minutes after started_at.
    started = datetime.fromisoformat(data["started_at"])
    ends = datetime.fromisoformat(data["ends_at"])
    assert ends - started == timedelta(minutes=30)


def test_session_is_saved_in_database(db):
    student, paper = make_student(db), make_paper(db)

    session_id = start_session(student.id, paper.id).json()["id"]

    with SessionLocal() as fresh_db:
        saved = fresh_db.get(PracticeSession, uuid.UUID(session_id))
        assert saved is not None
        assert saved.student_id == student.id
        assert saved.status == "in_progress"
        assert saved.mode == "untimed"


def test_session_shows_only_published_questions_in_order(db):
    student, paper = make_student(db), make_paper(db)

    data = start_session(student.id, paper.id).json()

    assert [q["question_number"] for q in data["questions"]] == ["1", "2", "3"]
    assert data["question_count"] == 3
    assert data["total_marks"] == 4
    assert data["questions"][2]["show_your_method"] is True


def test_session_does_not_reveal_answers(db):
    student, paper = make_student(db), make_paper(db)

    response = start_session(student.id, paper.id)

    assert "secret-answer" not in response.text
    assert "mark_scheme" not in response.text
    assert set(response.json()["questions"][0]) == {
        "id", "question_number", "question_text", "question_type", "marks", "show_your_method",
    }


# --- Invalid input ------------------------------------------------------------


@pytest.mark.parametrize(
    "mode, time_limit",
    [
        ("timed", None),       # timed needs a limit
        ("untimed", 30),       # untimed cannot have one
        ("timed", 0),          # limit must be positive
        ("timed", 500),        # unrealistically long
        ("practice", None),    # unknown mode
    ],
)
def test_invalid_mode_or_time_limit(db, mode, time_limit):
    student, paper = make_student(db), make_paper(db)

    response = start_session(student.id, paper.id, mode=mode, time_limit_minutes=time_limit)

    assert response.status_code == 422


def test_invalid_ids_are_rejected(db):
    response = client.post(
        "/practice-sessions",
        json={"student_id": "not-a-uuid", "paper_id": "x", "mode": "untimed"},
    )

    assert response.status_code == 422


def test_missing_fields_are_rejected(db):
    response = client.post("/practice-sessions", json={"mode": "untimed"})

    assert response.status_code == 422


# --- Missing records -------------------------------------------------------------


def test_unknown_student(db):
    paper = make_paper(db)

    response = start_session(uuid.uuid4(), paper.id)

    assert response.status_code == 404
    assert response.json()["detail"] == "Student not found."


def test_unknown_paper(db):
    student = make_student(db)

    response = start_session(student.id, uuid.uuid4())

    assert response.status_code == 404
    assert response.json()["detail"] == "Paper not found."


def test_get_unknown_session(db):
    response = client.get(f"/practice-sessions/{uuid.uuid4()}")

    assert response.status_code == 404


# --- Publishing rules --------------------------------------------------------------


def test_unpublished_paper_cannot_be_practised(db):
    student = make_student(db)
    paper = make_paper(db, published=False, question_status="verified")

    response = start_session(student.id, paper.id)

    assert response.status_code == 409
    assert "not been published" in response.json()["detail"]


def test_published_paper_without_published_questions(db):
    student = make_student(db)
    paper = make_paper(db, published=True, question_status="verified")

    response = start_session(student.id, paper.id)

    assert response.status_code == 409
    assert "no published questions" in response.json()["detail"]


def test_only_one_session_in_progress_per_paper(db):
    student, paper = make_student(db), make_paper(db)
    first = start_session(student.id, paper.id).json()

    response = start_session(student.id, paper.id, mode="timed", time_limit_minutes=30)

    assert response.status_code == 409
    assert first["id"] in response.json()["detail"]


def test_new_session_allowed_after_previous_one_is_completed(db):
    student, paper = make_student(db), make_paper(db)
    first_id = start_session(student.id, paper.id).json()["id"]

    first = db.get(PracticeSession, uuid.UUID(first_id))
    first.status = "completed"
    db.commit()

    response = start_session(student.id, paper.id)

    assert response.status_code == 201
    assert response.json()["id"] != first_id


# --- Retrieving sessions ----------------------------------------------------------


def test_get_session(db):
    student, paper = make_student(db), make_paper(db)
    created = start_session(student.id, paper.id, mode="timed", time_limit_minutes=30).json()

    response = client.get(f"/practice-sessions/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_list_student_sessions(db):
    student = make_student(db)
    first_paper, second_paper = make_paper(db), make_paper(db)
    first_id = start_session(student.id, first_paper.id).json()["id"]
    second_id = start_session(student.id, second_paper.id).json()["id"]

    response = client.get("/practice-sessions", params={"student_id": str(student.id)})

    assert response.status_code == 200
    sessions = response.json()
    assert {s["id"] for s in sessions} == {first_id, second_id}
    assert "questions" not in sessions[0]


def test_list_sessions_for_student_without_sessions(db):
    student = make_student(db)

    response = client.get("/practice-sessions", params={"student_id": str(student.id)})

    assert response.status_code == 200
    assert response.json() == []


def test_list_sessions_unknown_student(db):
    response = client.get("/practice-sessions", params={"student_id": str(uuid.uuid4())})

    assert response.status_code == 404


def test_list_sessions_requires_student_id(db):
    assert client.get("/practice-sessions").status_code == 422


# --- Database constraint --------------------------------------------------------------


def test_database_rejects_timed_session_without_limit(db):
    student, paper = make_student(db), make_paper(db)
    db.add(PracticeSession(student_id=student.id, paper_id=paper.id, mode="timed"))

    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
